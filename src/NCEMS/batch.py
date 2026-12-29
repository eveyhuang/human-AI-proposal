"""Three-provider independent Batch transport with durable keyed reconciliation."""
from __future__ import annotations
import json
import re
from pathlib import Path
import uuid
from collections import Counter
from NOVO.artifacts import atomic_json, read_json, canonical_json
from NOVO.ai_models_interface import MODEL_REGISTRY, validate_request
from NOVO.gemini_batch import payload as google_payload, normalize as google_normalize
from NOVO.runner import reservation_tokens, validate_transport
from .generation import build_request, validate_response
from .runtime import _bounds

PROVIDERS={'openai','anthropic','google'}

def uses_batch(config,job):
    return job.get('task') in {'component_extraction','review_extraction'} or (job.get('task') in {'proposal','review'} and job.get('condition') in {'G-independent','G-persona','R-independent','R-persona'})

def sdk_compatibility(provider,mode='batch'):
    """Inspect installed SDK features without credentials, clients or requests."""
    from importlib.metadata import version,PackageNotFoundError
    packages={'openai':'openai','anthropic':'anthropic','google':'google-genai'}
    if provider not in packages:raise ValueError('Unknown provider')
    report={'provider':provider,'mode':mode,'compatible':False,'version':None,'reason':None}
    try:
        report['version']=version(packages[provider])
        if provider=='google':
            from google.genai import types
            from google import genai
            if 'thinking_level' not in types.ThinkingConfig.model_fields:
                raise ValueError('Installed Google SDK does not support thinking_level; use the tested Python 3.13 provider environment')
            if mode=='standard' and not hasattr(genai.Client,'interactions'):
                raise ValueError('Installed Google SDK has no Interactions API')
        elif provider=='openai':
            from openai import OpenAI
            if not hasattr(OpenAI,'batches') or not hasattr(OpenAI,'responses'):raise ValueError('OpenAI SDK requires Responses and Batch resources')
        else:
            from anthropic.resources.messages.batches import Batches
            if not hasattr(Batches,'create'):raise ValueError('Anthropic Message Batches unavailable')
        report['compatible']=True
    except (ImportError,PackageNotFoundError,AttributeError,ValueError) as exc:report['reason']=str(exc)
    return report


def validate_wire_contract(provider,payloads):
    """Fail on a locally unsupported SDK before reserving or dispatching work."""
    report=sdk_compatibility(provider)
    if not report['compatible']:raise ValueError(report['reason'])
    if provider=='google':
        from google.genai import types
        for payload in payloads:types.InlinedRequest.model_validate(payload)
    return report


def asdict(value):
    if isinstance(value,dict):return value
    return value.model_dump(mode='json',exclude_none=True)

def build_payload(request,attempt_key):
    validate_request(request)
    if len(attempt_key)>64 or not all(c.isalnum() or c in '_-' for c in attempt_key):raise ValueError('Unsafe custom request ID')
    provider=MODEL_REGISTRY[request['model']]['provider'];s=request['settings']
    if provider=='google':return google_payload(request,attempt_key)
    if provider=='openai':
        body={'model':request['model'],'input':request['prompt'],'max_output_tokens':s['max_output_tokens'],'store':False,'truncation':'disabled'}
        if s.get('reasoning_effort'):body['reasoning']={'effort':s['reasoning_effort']}
        return {'custom_id':attempt_key,'method':'POST','url':'/v1/responses','body':body}
    body={'model':request['model'],'messages':[{'role':'user','content':request['prompt']}],'max_tokens':s['max_output_tokens']}
    if s.get('effort'):body['output_config']={'effort':s['effort']}
    return {'custom_id':attempt_key,'params':body}


def normalize_result(provider,row):
    """Normalize downloaded JSON, not SDK convenience output_text accessors."""
    if provider=='google':
        key=(row.get('metadata') or {}).get('key',row.get('key'))
        if row.get('error'):return key,{'error':row['error'],'provider':'google','execution_mode':'batch','provider_envelope':row}
        raw=row.get('response') or {}
        aliases={'finishReason':'finish_reason','usageMetadata':'usage_metadata','modelVersion':'model_version','responseId':'response_id',
                 'promptFeedback':'prompt_feedback','blockReason':'block_reason','promptTokenCount':'prompt_token_count',
                 'candidatesTokenCount':'candidates_token_count','thoughtsTokenCount':'thoughts_token_count',
                 'totalTokenCount':'total_token_count','cachedContentTokenCount':'cached_content_token_count'}
        def snake(value):
            if isinstance(value,dict):return {aliases.get(k,k):snake(v) for k,v in value.items()}
            if isinstance(value,list):return [snake(v) for v in value]
            return value
        return key,google_normalize(snake(raw))
    key=row.get('custom_id')
    if provider=='anthropic':
        result=row.get('result') or {}
        if result.get('type')!='succeeded':return key,{'error':result,'provider':provider,'execution_mode':'batch','provider_envelope':row}
        body=result.get('message') or {};text='\n'.join(x.get('text','') for x in body.get('content',[]) if x.get('type')=='text')
        finish=body.get('stop_reason','unknown');usage=body.get('usage') or {}
    else:
        response=row.get('response') or {}
        if row.get('error') or response.get('status_code',500)>=400:return key,{'error':row.get('error') or response,'provider':provider,'execution_mode':'batch','provider_envelope':row}
        body=response.get('body') or {};blocks=[c for x in body.get('output',[]) if x.get('type')=='message' for c in x.get('content',[])]
        text='\n'.join(c.get('text','') for c in blocks if c.get('type')=='output_text')
        finish=body.get('status','unknown')
        if any(c.get('type')=='refusal' for c in blocks):finish='refusal'
        if finish=='incomplete':finish=(body.get('incomplete_details') or {}).get('reason','incomplete')
        usage=body.get('usage') or {}
    return key,{'raw_response':text,'returned_model':body.get('model'),'request_id':body.get('id'),
                'finish_reason':finish,'usage':usage,'provider':provider,'execution_mode':'batch','provider_envelope':row}


class ProviderBatchAdapter:
    """Lazy SDK boundary; construction/import is offline."""
    def __init__(self,provider,client=None,*,timeout=120,completion_window='24h'):
        if provider not in PROVIDERS:raise ValueError('Unknown provider')
        self.provider,self.client,self.timeout,self.completion_window=provider,client,timeout,completion_window
    def _client(self):
        if self.client is None:
            if self.provider=='openai':
                from openai import OpenAI
                self.client=OpenAI(max_retries=0,timeout=self.timeout)
            elif self.provider=='anthropic':
                from anthropic import Anthropic
                self.client=Anthropic(max_retries=0,timeout=self.timeout)
            else:
                import os
                from google import genai
                from google.genai import types
                self.client=genai.Client(api_key=os.environ.get('GEMINI_API_KEY'),http_options=types.HttpOptions(timeout=int(self.timeout*1000),retry_options=types.HttpRetryOptions(attempts=1)))
        return self.client
    def submit_batch(self,payloads,identity):
        client=self._client()
        if self.provider=='openai':
            data=('\n'.join(canonical_json(x) for x in payloads)+'\n').encode()
            uploaded=client.files.create(file=('ncems-batch.jsonl',data),purpose='batch')
            input_id=asdict(uploaded)['id']
            created=asdict(client.batches.create(input_file_id=input_id,endpoint='/v1/responses',completion_window=self.completion_window,metadata={'local_batch_id':identity['batch_id'],'run_id':identity['run_id']}))
            return {**created,'input_file_id':input_id}
        if self.provider=='anthropic':return asdict(client.messages.batches.create(requests=payloads))
        return asdict(client.batches.create(model=identity['model'],src=payloads,config={'display_name':identity['run_id']+'-'+identity['batch_id']}))
    def retrieve_batch(self,handle):
        client=self._client()
        if self.provider=='google':return asdict(client.batches.get(name=handle['name']))
        if self.provider=='anthropic':return asdict(client.messages.batches.retrieve(handle['id']))
        return asdict(client.batches.retrieve(handle['id']))
    def read_results(self,handle,status):
        client=self._client()
        if self.provider=='google':
            dest=status.get('dest') or {}
            rows=dest.get('inlined_responses')
            if rows is not None:return rows
            if dest.get('file_name'):
                data=client.files.download(file=dest['file_name'])
                if isinstance(data,bytes):data=data.decode()
                return [json.loads(x) for x in data.splitlines() if x.strip()]
            return []
        if self.provider=='anthropic':return [asdict(x) for x in client.messages.batches.results(handle['id'])]
        rows=[]
        for field in ('output_file_id','error_file_id'):
            if status.get(field):
                response=client.files.content(status[field]);data=response.text
                rows.extend(json.loads(x) for x in data.splitlines() if x.strip())
        return rows


def _terminal(provider,status):
    if provider=='google':return status.get('state') in {'JOB_STATE_SUCCEEDED','JOB_STATE_FAILED','JOB_STATE_CANCELLED','JOB_STATE_EXPIRED'}
    if provider=='anthropic':return status.get('processing_status')=='ended'
    return status.get('status') in {'completed','failed','expired','cancelled'}


def submit(store,provider,*,max_jobs,live=False,adapter=None,max_inflight_batches=1):
    if provider not in PROVIDERS:raise ValueError('Choose one provider for submission')
    if type(max_inflight_batches) is not int or max_inflight_batches<1:raise ValueError('Positive max_inflight_batches required')
    runtime,policy,remaining=_bounds(store,max_jobs,live=live,adapter=adapter)
    cfg=store.manifest['config']
    with store.coordinator_lock():
        inflight=0
        for path in (store.run_dir/'batches').glob('*/reservation_intent.json'):
            intent=read_json(path)
            if intent['provider']==provider and not (path.parent/'completed.json').exists():
                if not (path.parent/'created.json').exists():raise ValueError('Unfinished batch with uncertain creation: reconcile before submitting more work')
                inflight+=1
        if inflight>=max_inflight_batches:raise ValueError('Unfinished batch: configured in-flight limit reached; poll/reconcile before submitting more work for this provider')
        store.refresh_ready()
        jobs=[j for j in store.jobs('ready') if uses_batch(cfg,j) and MODEL_REGISTRY[j['model']]['provider']==provider]
        if not jobs:return {'submitted':0,'remaining_ready':0,'remaining_ready_for_model':0,'remaining_ready_by_model':{}}
        model=jobs[0]['model'];jobs=[j for j in jobs if j['model']==model][:min(max_jobs,remaining)]
        byte_limit=runtime.get('batch_max_bytes',18_000_000)
        if type(byte_limit) is not int or byte_limit<1:raise ValueError('runtime.batch_max_bytes must be a positive integer')
        requests=[];preview_wire=[];wire_bytes=2

        for job in jobs:
            if job.get('dependencies') or job.get('condition') in {'G-sequential-different','R-focus-diverse'}:raise ValueError('Sequential requests cannot enter Batch')
            if store.connection.execute("SELECT COUNT(*) FROM attempts WHERE job_id=? AND status!='cancelled_before_dispatch'",(job['job_id'],)).fetchone()[0]:raise ValueError('Attempt already exists')
            request=build_request(job,{})
            build_payload(request,'preflight')
            readiness=cfg.get('provider_readiness',{}).get(model,{})
            if live:
                capacity=readiness.get('context_window_tokens')
                if readiness.get('account_access_verified') is not True or readiness.get('batch_compatible') is not True:raise ValueError('Verified account access and Batch compatibility required')
                if type(capacity) is not int or capacity<reservation_tokens(request):raise ValueError('Verified context capacity is missing or exceeded')
            preview=build_payload(request,'k'*32)
            row_bytes=len(canonical_json(preview).encode('utf-8'))
            candidate_bytes=wire_bytes+row_bytes+(1 if preview_wire else 0)
            if candidate_bytes>byte_limit:
                if not requests:raise ValueError('First ready request exceeds runtime.batch_max_bytes; source text was not truncated and no request was reserved')
                break
            requests.append(request);preview_wire.append(preview);wire_bytes=candidate_bytes
        jobs=jobs[:len(requests)]
        if sum(reservation_tokens(x) for x in requests)+store.status()['charged_or_reserved_tokens']>policy['token_budget']:raise ValueError('Token budget would be exceeded')
        if adapter is None:validate_wire_contract(provider,preview_wire)
        batch_id=uuid.uuid4().hex;directory=store.run_dir/'batches'/batch_id
        # Persist schedule BEFORE claiming attempts: a crash cannot orphan claims without a registry.
        intent={'batch_id':batch_id,'run_id':store.run_id,'provider':provider,'model':model,'job_ids':[j['job_id'] for j in jobs],'entries':[],'wire_bytes':wire_bytes,'batch_max_bytes':byte_limit}
        atomic_json(directory/'reservation_intent.json',intent)
        entries=[];wire=[]
        for job,request in zip(jobs,requests):
            attempt=store.claim(job['job_id'],request,owner='ncems-batch:'+batch_id,reserve_tokens=reservation_tokens(request),token_budget=policy['token_budget'],lease_seconds=172800)
            entries.append({'job_id':job['job_id'],'attempt_id':attempt['attempt_id'],'request_path':attempt['request_path'],'request_hash':attempt['request_file_hash']})
            wire.append(build_payload(request,attempt['attempt_id']))
        intent['entries']=entries
        atomic_json(directory/'intent.json',intent);atomic_json(directory/'wire_requests.json',wire)
        for entry in entries:store.mark_dispatched(entry['attempt_id'])
        transport=adapter or ProviderBatchAdapter(provider,timeout=runtime.get('batch_request_timeout_seconds',120),completion_window=runtime.get('batch_completion_window','24h'))
        try:
            handle=transport.submit_batch(wire,intent)
            atomic_json(directory/'creation_response.json',handle)
            if not handle.get('id',handle.get('name')):raise ValueError('Provider returned no batch ID')
            atomic_json(directory/'created.json',handle)
        except Exception as exc:
            atomic_json(directory/'creation_uncertain.json',{'error_class':type(exc).__name__,'message':str(exc)})
            for entry in entries:store.fail(entry['attempt_id'],'BatchCreationUncertain',str(exc),ambiguous=True)
            raise
        remaining_counts=dict(Counter(j['model'] for j in store.jobs('ready') if uses_batch(cfg,j) and MODEL_REGISTRY[j['model']]['provider']==provider))
        return {'submitted':len(entries),'batch_id':batch_id,'provider':provider,'model':model,
                'handle':handle.get('id',handle.get('name')),'wire_bytes':wire_bytes,'batch_max_bytes':byte_limit,
                'remaining_ready':sum(remaining_counts.values()),'remaining_ready_for_model':remaining_counts.get(model,0),
                'remaining_ready_by_model':remaining_counts}


def poll(store,provider='all',*,live=False,adapter=None):
    if not live and adapter is None:raise ValueError('Provider polling requires explicit --live')
    if provider not in PROVIDERS|{'all'}:raise ValueError('Unknown provider')
    reports=[]
    with store.coordinator_lock():
        for path in sorted((store.run_dir/'batches').glob('*/intent.json')):
            intent=read_json(path);directory=path.parent;which=intent['provider']
            if provider!='all' and provider!=which:continue
            if (directory/'completed.json').exists():reports.append(read_json(directory/'completed.json'));continue
            if not (directory/'created.json').exists():raise ValueError('Unknown batch creation outcome: reconcile the provider ID before polling')
            handle=read_json(directory/'created.json')
            transport=(adapter.get(which) if isinstance(adapter,dict) else adapter) or ProviderBatchAdapter(which)
            final=directory/'terminal_status.json'
            status=read_json(final) if final.exists() else transport.retrieve_batch(handle)
            atomic_json(directory/'status.json',status,overwrite=True)
            if not _terminal(which,status):reports.append({'batch_id':intent['batch_id'],'status':status.get('status',status.get('state',status.get('processing_status')))});continue
            atomic_json(final,status)
            result_path=directory/'terminal_results.json'
            rows=read_json(result_path) if result_path.exists() else list(transport.read_results(handle,status))
            atomic_json(result_path,rows)
            mapped={};expected={x['attempt_id'] for x in intent['entries']}
            for row in rows:
                key,response=normalize_result(which,row)
                if not key or key in mapped or key not in expected:raise ValueError('Missing/duplicate/unexpected result key: reconciliation required')
                mapped[key]=response
            # Import known successes even for partial/expired batches; missing keys become explicit failures.
            for entry in intent['entries']:
                key=entry['attempt_id'];attempt=store.get_attempt(key)
                if attempt['status'] in {'succeeded','failed_terminal'}:continue
                response=mapped.get(key)
                if response is None:
                    store.fail(key,'BatchMissingResult','No returned item in terminal provider batch',max_attempts=1);continue
                store.record_response(key,response)
                request=read_json(store.run_dir/entry['request_path'],entry['request_hash'])
                try:
                    validate_transport(request,response)
                    if not response.get('returned_model'):raise ValueError('Returned model identity missing')
                    parsed=validate_response(request,response)
                except Exception as exc:store.fail(key,type(exc).__name__,str(exc),max_attempts=1)
                else:store.succeed(key,parsed,response)
            done={'batch_id':intent['batch_id'],'provider':which,'imported':True,'returned_count':len(mapped),'missing_count':len(expected-set(mapped))}
            atomic_json(directory/'completed.json',done);reports.append(done)
        store.refresh_ready()
    return {'batches':reports,'counts':store.status()['counts']}


def reconcile(store,batch_id,*,handle=None,confirmed_not_submitted=False,reason):
    """Explicit local recovery: attach a known provider handle or release undispatched claims."""
    if not reason.strip():raise ValueError('Reconciliation reason is required')
    if not re.fullmatch(r'[0-9a-f]{32}',batch_id):raise ValueError('Unsafe batch ID')
    directory=store.run_dir/'batches'/batch_id
    if not (directory/'reservation_intent.json').exists():raise ValueError('Unknown local batch ID')
    with store.coordinator_lock():
        if handle:
            if not handle.get('id',handle.get('name')):raise ValueError('Known provider batch ID required')
            atomic_json(directory/'created.json',handle)
            store.event('batch_handle_reconciled',batch_id=batch_id,reason=reason);store.connection.commit()
            return {'batch_id':batch_id,'ready_to_poll':True}
        if not confirmed_not_submitted:raise ValueError('Provide known handle or explicit non-submission evidence')
        rows=store.connection.execute("SELECT * FROM attempts WHERE owner=?",('ncems-batch:'+batch_id,)).fetchall()
        if any(r['dispatched_at'] for r in rows):raise ValueError('Dispatched outcomes cannot be released or resubmitted')
        with store.connection:
            for row in rows:
                store.connection.execute("UPDATE attempts SET status='cancelled_before_dispatch' WHERE attempt_id=?",(row['attempt_id'],))
                store.connection.execute("UPDATE budget_reservations SET charged_tokens=0,status='released' WHERE attempt_id=?",(row['attempt_id'],))
                store.connection.execute("UPDATE jobs SET status='ready' WHERE job_id=?",(row['job_id'],))
            store.event('batch_reservations_released',batch_id=batch_id,reason=reason)
        atomic_json(directory/'completed.json',{'batch_id':batch_id,'not_submitted':True,'reason':reason})
        return {'released':len(rows)}
