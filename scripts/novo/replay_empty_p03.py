"""One explicitly bounded replacement for a terminal, empty P03 provider error.
Uses the exact saved prompt/history, without restarting a sequential chain.
"""
import copy,json,sys
from pathlib import Path
import repair_p03_json as recovery
from NOVO.artifacts import atomic_json,read_json,file_digest,digest
from NOVO.cli import open_run,preflight,_implementation_hashes,_environment,_prompt_hashes
from NOVO.job_store import JobStore
from NOVO.proposal_generation import _job
from NOVO.runner import validate_transport,reservation_tokens
from NOVO.provider_adapters.google import generate

OUT=recovery.OUT/'empty_response_replacement'
ORIGINAL='novo-edec2496ca23e4faa193929e4efe6cf0'


def prepare():
    receipt=OUT/'run.json'
    if receipt.exists():return read_json(receipt)
    row=next(r for r in read_json(recovery.OUT/'initial_failures.json') if r['job_id']==ORIGINAL)
    old=open_run(row['run_dir'])
    try:
        j=old.get_job(ORIGINAL);a=dict(old.connection.execute('SELECT * FROM attempts WHERE job_id=?',(ORIGINAL,)).fetchone())
        response_path=old.run_dir/a['response_path'];response=read_json(response_path,a['response_file_hash'])
        if response['raw_response'] or response['finish_reason']!='failed':raise ValueError('Not the known terminal empty response')
        request_path=old.run_dir/a['request_path'];request=read_json(request_path,a['request_file_hash'])
        if request.get('history_pending') or len(request.get('history_hashes',[]))!=1:raise ValueError('Unresolved history')
        cfg=copy.deepcopy(old.manifest['config']);cfg['run_id']='novo_5947494_p03_empty_replacement_20261124_v1'
        bound=reservation_tokens(request);cfg['runtime']['max_attempts_per_job']=1
        cfg['runtime']['budget_policy']={'max_jobs':1,'max_submissions':1,'token_budget':bound,'timeout_seconds':3600}
        cfg['recovery_authorization']='User requested fixing all 47 invalid-JSON P03 responses. This one returned no text; replay only its saved request/history once.'
        # JSON response format is a transport-only constraint, not a prompt edit.
        request['response_mime_type']='application/json'
        request['input_hash']=digest({k:v for k,v in request.items() if not k.startswith('_') and k!='input_hash'})
        job=_job(cfg,'proposal',j['call_id'],j['condition'],j['model'],j['target_id'],j['slot_index'],j['replicate_id'],request)
        job.update(native_size=j['native_size'],scheduled_set_size=1,replacement_for_job_id=ORIGINAL,
                   original_attempt_id=a['attempt_id'],frozen_history_dependencies=j['dependencies'],execution_mode='saved_materialized_request_replay')
        manifest={'schema_version':'novo_run_v1','run_id':cfg['run_id'],'config':cfg,'schedule_hash':digest([job]),
                  'source_hashes':{str(request_path):a['request_file_hash'],str(response_path):a['response_file_hash']},
                  'implementation_hashes':_implementation_hashes(recovery.shared.ROOT),'prompt_hashes':_prompt_hashes(cfg),
                  'environment':_environment(),'blocked':[],'scientific_status':'development_replacement_draw'}
        run=recovery.shared.ROOT/'data/NOVO-data/generated/5947494'/cfg['run_id']/'runtime';store=JobStore(run,manifest=manifest)
        try:
            with store.coordinator_lock():store.add_jobs([job])
            check=preflight(store,require_context=True)
            if not check['valid']:raise ValueError(check['errors'])
        finally:store.close()
        result={'run_dir':str(run),'job_id':job['job_id'],'original_run':str(old.run_dir),'original_job_id':ORIGINAL,'request_count':1,'chain_continuation':False}
        atomic_json(receipt,result);return result
    finally:old.close()


def live():
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types
    load_dotenv(recovery.shared.ROOT/'.env',override=False)
    r=read_json(OUT/'run.json');store=open_run(r['run_dir'])
    try:
        with store.coordinator_lock():
            j=store.get_job(r['job_id'])
            if j['selected_attempt']:return {'status':'already_succeeded'}
            if store.connection.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]:raise ValueError('Existing attempt: inspect before any additional dispatch')
            check=preflight(store,require_context=True)
            if not check['valid']:raise ValueError(check['errors'])
            req=j['request'];bound=reservation_tokens(req)
            a=store.claim(j['job_id'],req,owner='bounded-empty-p03-replay',reserve_tokens=bound,token_budget=bound,lease_seconds=1800)
            store.mark_dispatched(a['attempt_id'])
            client=genai.Client(http_options=types.HttpOptions(timeout=900000,retry_options=types.HttpRetryOptions(attempts=1)))
            try:response=generate(req,client=client,timeout_seconds=900)
            except Exception as exc:
                store.fail(a['attempt_id'],type(exc).__name__,str(exc),ambiguous=True);raise
            finally:client.close()
            store.record_response(a['attempt_id'],response)
            try:
                validate_transport(req,response);checked,audit=recovery.repair_saved(req,response)
                checked['p03_replacement']={'original_job_id':ORIGINAL,'local_json_repair':audit}
                store.succeed(a['attempt_id'],checked,response)
            except ValueError as exc:
                store.fail(a['attempt_id'],type(exc).__name__,str(exc));raise
            store.export();atomic_json(OUT/'status.json',{'status':'succeeded','new_api_requests':1,'chain_continuation':False})
            return {'status':'succeeded','new_api_requests':1}
    finally:store.close()


if __name__=='__main__':print(json.dumps(live() if '--live' in sys.argv else prepare()))
