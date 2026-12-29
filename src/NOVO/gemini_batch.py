"""Durable Gemini Batch transport for independent generation and measurement.

Creation is never retried after an uncertain result. Provider batch IDs and
attempt keys survive notebook/process exit; polling never submits generation.
"""
from pathlib import Path
import uuid
from .artifacts import atomic_json, read_json, canonical_json
from .ai_models_interface import validate_response, validate_request
from .proposal_generation import build_request
from .runner import reservation_tokens, validate_transport, PermanentRequestError

TERMINAL = {'JOB_STATE_SUCCEEDED','JOB_STATE_FAILED','JOB_STATE_CANCELLED','JOB_STATE_EXPIRED'}
TASKS = {'component_extraction','review_extraction','proposal','review'}
GENERATION_CONDITIONS = {'G-independent','G-persona','R-independent','R-persona','R-focus-diverse'}

def uses_batch(config, job):
    """Frozen routing; never reinterpret a sequential seed as independent P01."""
    if not job['model'].startswith('gemini-'):
        return False
    if job['task'] in {'component_extraction','review_extraction'}:
        return config.get('measurement_execution',{}).get('mode') == 'google_batch'
    policy = config.get('generation_execution',{}).get(job['model'],{})
    return (job['task'] in {'proposal','review'} and policy.get('mode') == 'google_batch'
            and job['condition'] in GENERATION_CONDITIONS
            and job['condition'] in policy.get('conditions',[]))

def payload(request, key):
    validate_request(request)
    if request['task'] not in TASKS or not request['model'].startswith('gemini-'):
        raise ValueError('Batch transport supports only Gemini generation and P05/P10')
    settings=request['settings']
    return {'contents':[{'role':'user','parts':[{'text':request['prompt']}]}],
            'metadata':{'key':key},'config':{'max_output_tokens':settings['max_output_tokens'],
            'thinking_config':{'thinking_level':settings['thinking_level']},
            'response_mime_type':'application/json'}}

def normalize(raw):
    candidates=raw.get('candidates') or []
    candidate=candidates[0] if len(candidates)==1 else {}
    finish=str(candidate.get('finish_reason','')).upper()
    reason={'STOP':'completed','MAX_TOKENS':'incomplete','SAFETY':'safety',
            'RECITATION':'refusal','PROHIBITED_CONTENT':'refusal','BLOCKLIST':'refusal'}.get(finish,'error')
    feedback=raw.get('prompt_feedback') or {}
    if feedback.get('block_reason'):reason='refusal'
    text=''.join(p.get('text','') for p in (candidate.get('content') or {}).get('parts',[]) if not p.get('thought'))
    u=raw.get('usage_metadata') or {}
    visible=u.get('candidates_token_count');thought=u.get('thoughts_token_count',0)
    usage={'input_tokens':u.get('prompt_token_count'),'output_tokens':None if visible is None else visible+thought,
           'reasoning_tokens':thought,'total_tokens':u.get('total_token_count')}
    pu={'total_input_tokens':u.get('prompt_token_count'),'total_output_tokens':visible,
        'total_thought_tokens':thought,'total_cached_tokens':u.get('cached_content_token_count',0),
        'total_tokens':u.get('total_token_count')}
    return {'raw_response':text,'finish_reason':reason,'returned_model':raw.get('model_version'),
            'request_id':raw.get('response_id'),'usage':{k:v for k,v in usage.items() if v is not None},
            'provider_usage':pu,'provider_envelope':raw,'provider':'google','execution_mode':'batch'}

def asdict(obj):
    return obj if isinstance(obj,dict) else obj.model_dump(mode='json',exclude_none=True)

def submit(store, client, *, max_jobs):
    if type(max_jobs) is not int or max_jobs<1:raise ValueError('Positive max_jobs required')
    cfg=store.manifest['config'];runtime=cfg['runtime'];policy=runtime['budget_policy']
    if not any(uses_batch(cfg,j) for j in store.jobs()):raise ValueError('Batch mode must be frozen for eligible jobs in config')
    if max_jobs>policy['max_jobs']:raise ValueError('Job bound exceeds frozen policy')
    with store.coordinator_lock():
        directory=store.run_dir/'batches';directory.mkdir(exist_ok=True)
        for path in directory.glob('*/intent.json'):
            if not (path.parent/'completed.json').exists():
                raise ValueError('Existing unfinished/uncertain batch: poll or reconcile it; never submit a duplicate')
        store.refresh_ready()
        if any(j['status'] in ('running','needs_reconciliation') for j in store.jobs()):
            raise ValueError('Unresolved provider outcome; do not submit more work')
        jobs=[j for j in store.jobs('ready') if uses_batch(cfg,j)]
        selection=cfg.get('pilot_dispatch')
        if selection is not None:
            if cfg.get('phase')!='development':raise ValueError('Pilot dispatch filters are development-only')
            limit=selection.get('proposal_slot_cap')
            if type(limit) is not int or limit<1:raise ValueError('Positive pilot proposal slot cap required')
            targets=selection.get('review_target_ids',[])
            allowed=selection.get('allowed_model_tasks')
            allowed={tuple(x) for x in allowed} if allowed is not None else None
            excluded=set(selection.get('excluded_logical_slots',[]))
            jobs=[j for j in jobs if ((j['task']=='proposal' and j['slot_index']<=limit)
                  or (j['task']=='review' and j['target_id'] in targets))
                  and (allowed is None or (j['model'],j['task']) in allowed)
                  and '|'.join(str(j[k]) for k in ('model','condition','target_id','slot_index','replicate_id')) not in excluded]
        if jobs:
            model=jobs[0]['model']
            jobs=[j for j in jobs if j['model']==model][:max_jobs]
        if not jobs:return {'submitted':0}
        total_attempts=store.connection.execute("SELECT COUNT(*) FROM attempts WHERE status!='cancelled_before_dispatch'").fetchone()[0]
        if total_attempts+len(jobs)>policy['max_submissions']:raise ValueError('Submission budget exhausted')
        requests=[]
        for job in jobs:
            if job.get('dependencies'):raise ValueError('Batch must not contain sequential dependencies')
            count=store.connection.execute("SELECT COUNT(*) FROM attempts WHERE job_id=? AND status!='cancelled_before_dispatch'",(job['job_id'],)).fetchone()[0]
            if count>=runtime['max_attempts_per_job']:raise ValueError('Attempt bound exhausted')
            req=build_request(job,{})
            payload(req,'offline-validation')
            entry=cfg.get('provider_readiness',{}).get(job['model'],{})
            if cfg.get('phase')=='confirmation' and entry.get('account_access_verified') is not True:
                raise ValueError('Confirmation Batch requires prior bounded provider-access evidence')
            limit=entry.get('context_window_tokens')
            if type(limit) is not int or limit<=0:
                raise ValueError('Batch requires a verified context capacity for generation AND extraction')
            actual_bound=len(req['prompt'].encode('utf-8'))
            if req.get('input_token_bound')!=actual_bound:
                raise ValueError('Request byte reservation differs from actual prompt')
            if actual_bound+req['max_output_tokens']>limit:
                raise ValueError('Batch request exceeds conservative context capacity')
            requests.append(req)
        models={r['model'] for r in requests}
        if len(models)!=1:raise ValueError('Batch must use one exact model')
        reserved=sum(reservation_tokens(r) for r in requests)
        charged=store.connection.execute('SELECT COALESCE(SUM(charged_tokens),0) FROM budget_reservations').fetchone()[0]
        if charged+reserved>policy['token_budget']:raise ValueError('Token budget would be exceeded')
        # Conservative inline-size bound; partition larger inventories, never silently trim.
        if len(canonical_json([payload(r,'k'*64) for r in requests]).encode())>18_000_000:
            raise ValueError('Inline batch too large; submit a smaller max_jobs partition')
        batch_id=uuid.uuid4().hex;path=directory/batch_id;entries=[];wire=[]
        for job,req in zip(jobs,requests):
            attempt=store.claim(job['job_id'],req,owner='google-batch:'+batch_id,
                reserve_tokens=reservation_tokens(req),token_budget=policy['token_budget'],lease_seconds=172800)
            key=attempt['attempt_id'];entries.append({'job_id':job['job_id'],'attempt_id':key,'request_path':attempt['request_path'],'request_hash':attempt['request_file_hash']})
            wire.append(payload(req,key))
        intent={'batch_id':batch_id,'model':next(iter(models)),'entries':entries,'execution_mode':'google_batch',
                'protocol':'generateContent; JSON MIME; frozen prompt/settings; one independent source per request'}
        atomic_json(path/'intent.json',intent);atomic_json(path/'wire_requests.json',wire)
        for e in entries:store.mark_dispatched(e['attempt_id'])
        try:
            created=asdict(client.batches.create(model=intent['model'],src=wire,config={'display_name':store.run_id+'-'+batch_id}))
            atomic_json(path/'created.json',created)
            if not created.get('name'):raise ValueError('Creation returned no provider batch name')
        except Exception as exc:
            atomic_json(path/'creation_uncertain.json',{'error_class':type(exc).__name__,'message':str(exc)})
            for e in entries:store.fail(e['attempt_id'],'BatchCreationUncertain',str(exc),ambiguous=True)
            raise
        return {'submitted':len(entries),'batch_id':batch_id,'provider_name':created['name']}

def poll(store, client):
    results=[]
    with store.coordinator_lock():
        for path in sorted((store.run_dir/'batches').glob('*/intent.json')):
            directory=path.parent;intent=read_json(path)
            if (directory/'completed.json').exists():results.append(read_json(directory/'completed.json'));continue
            if not (directory/'created.json').exists():raise ValueError('Unknown creation outcome; locate provider job before any resubmission')
            created=read_json(directory/'created.json')
            if not created.get('name'):raise ValueError('Missing provider name; manual reconciliation required')
            # Cache final provider reply before committing individual responses so restart is idempotent.
            final=directory/'terminal_response.json'
            data=read_json(final) if final.exists() else asdict(client.batches.get(name=created['name']))
            state=data.get('state');atomic_json(directory/'status.json',{'name':created['name'],'state':state},overwrite=True)
            if state not in TERMINAL:results.append({'batch_id':intent['batch_id'],'state':state});continue
            atomic_json(final,data)
            if state!='JOB_STATE_SUCCEEDED':
                for e in intent['entries']:
                    a=store.get_attempt(e['attempt_id'])
                    if a['status'] not in ('failed_terminal','succeeded'):
                        store.fail(e['attempt_id'],'BatchTerminalFailure',str(data.get('error') or state),retryable=False)
            else:
                rows=(data.get('dest') or {}).get('inlined_responses')
                if rows is None:raise ValueError('Inline results unavailable; retain batch for reconciliation, never resubmit')
                mapped={}
                for row in rows:
                    key=(row.get('metadata') or {}).get('key')
                    if not key or key in mapped:raise ValueError('Missing/duplicate batch response key')
                    mapped[key]=row
                expected={e['attempt_id'] for e in intent['entries']}
                if set(mapped)!=expected:raise ValueError('Batch response keys differ from frozen requests; do not infer order')
                for e in intent['entries']:
                    attempt=store.get_attempt(e['attempt_id'])
                    if attempt['status'] in ('succeeded','failed_terminal','retry_wait'):continue
                    row=mapped[e['attempt_id']]
                    request=read_json(store.run_dir/e['request_path'],e['request_hash'])
                    if row.get('error'):
                        response={'error':row['error'],'provider':'google','execution_mode':'batch','provider_envelope':row}
                        store.record_response(e['attempt_id'],response)
                        store.fail(e['attempt_id'],'BatchItemError',str(row['error']),retryable=False)
                        continue
                    response=normalize(row.get('response') or {});response['batch_name']=created['name']
                    store.record_response(e['attempt_id'],response)
                    try:
                        validate_transport(request,response)
                        if not response.get('returned_model'):raise PermanentRequestError('No returned model identity')
                        if response['finish_reason']!='completed' and request.get('measurement_acceptance_policy')!='accept_all_returned_v1':raise ValueError('Incomplete provider response')
                        parsed=validate_response(request,response)
                    except Exception as exc:
                        store.fail(e['attempt_id'],type(exc).__name__,str(exc),
                            retryable=not isinstance(exc,PermanentRequestError),max_attempts=store.manifest['config']['runtime']['max_attempts_per_job'])
                    else:store.succeed(e['attempt_id'],parsed,response)
            done={'batch_id':intent['batch_id'],'provider_name':created['name'],'state':state,'imported':True}
            atomic_json(directory/'completed.json',done);results.append(done)
        store.refresh_ready()
    return {'batches':results,'counts':store.status()['counts']}
