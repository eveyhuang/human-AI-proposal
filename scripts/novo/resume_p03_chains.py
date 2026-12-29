"""Resume only unattempted P03 descendants whose complete prefixes are accepted.

New continuation ledgers preserve original job IDs (and therefore history-sampling
seeds). Imported predecessors are references to immutable accepted artifacts,
not API attempts charged to the continuation. Original ledgers are unchanged.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import copy
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
import run_persona_batches as shared
from NOVO.artifacts import atomic_json,read_json,file_digest,digest,canonical_json
from NOVO.cli import open_run,preflight,_implementation_hashes,_environment,_prompt_hashes
from NOVO.job_store import JobStore,utc_now
from NOVO.proposal_generation import build_request
from NOVO.proposal_memory import history_count,validate_memory
from NOVO.runner import Runner,validate_transport
from NOVO.ai_models_interface import AIModelsInterface
from repair_p03_json import repair_saved
from repair_persona_failures import repair as repair_format

ROOT=shared.ROOT;BASE=shared.BULK;OUT=BASE/'p03_continuation_20261124_v1'
ACTIVE={};ACTIVE_LOCK=threading.Lock();STOP=threading.Event()


def import_seed(destination,target_job_id,source,source_job_id):
    job=source.get_job(source_job_id)
    if job['status']!='succeeded' or not job['selected_attempt']:raise ValueError('Seed is not accepted')
    output=source.selected_outputs([source_job_id])[source_job_id]
    source_attempt=source.get_attempt(job['selected_attempt']);a=dict(source_attempt)
    a.update(attempt_id='import-'+digest([str(source.run_dir),job['selected_attempt'],target_job_id])[:32],
             job_id=target_job_id,number=1,status='succeeded',owner='imported_selected_output',
             dispatched_at=None,received_at=None,lease_until=None,created_at=utc_now())
    for field in ('request_path','response_path','parsed_path'):a[field]=str((source.run_dir/source_attempt[field]).resolve())
    current=destination.get_job(target_job_id)
    if current['selected_attempt']:
        if current['selected_attempt']!=a['attempt_id']:raise ValueError('Different seed already selected')
        return output
    # A replacement may follow a retained failed attempt in this ledger.
    # Its imported reference needs a distinct local attempt number.
    a['number']=destination.connection.execute('SELECT COALESCE(MAX(number),0)+1 FROM attempts WHERE job_id=?',(target_job_id,)).fetchone()[0]
    with destination.connection:
        cols=list(a)
        destination.connection.execute('INSERT INTO attempts ('+','.join(cols)+') VALUES ('+','.join('?' for _ in cols)+')',[a[k] for k in cols])
        destination.connection.execute("UPDATE jobs SET status='succeeded',selected_attempt=?,last_error=NULL WHERE job_id=?",(a['attempt_id'],target_job_id))
        destination.event('imported_selected_predecessor',target_job_id,a['attempt_id'],source_run=str(source.run_dir),source_job_id=source_job_id,source_attempt_id=job['selected_attempt'],new_api_requests=0)
    destination._selected_pointer(target_job_id)
    return output


def prepare():
    launch=OUT/'launch_manifest.json'
    if launch.exists():return read_json(launch)
    replacement=read_json(BASE/'p03_json_recovery_20261124_v1/empty_response_replacement/run.json')
    inventory=read_json('/private/tmp/novo_p03_restart_inventory.json');by_call={r['call_id']:r for r in inventory}
    source_calls=read_json(BASE/'launch_manifest_q3.json')['calls'];runs=[]
    for entry in source_calls:
        cid=entry['call_id'];item=by_call[cid]
        if not item['eligible']:continue
        old=open_run(entry['generation']['run_dir']);alternate=None
        try:
            if old.manifest['prompt_hashes']!=_prompt_hashes(old.manifest['config']):raise ValueError('Original prompt files changed')
            jobs=[json.loads(row[0]) for row in old.connection.execute("SELECT spec_json FROM jobs WHERE json_extract(spec_json,'$.condition')='G-sequential-different' ORDER BY json_extract(spec_json,'$.slot_index')")]
            prefix=item['prefix'];seeds=[];sources={}
            for j in jobs[:prefix]:
                seed_store=old;source_id=j['job_id']
                if j['job_id']==replacement['original_job_id']:
                    alternate=open_run(replacement['run_dir']);seed_store=alternate;source_id=replacement['job_id']
                sj=seed_store.get_job(source_id)
                if sj['status']!='succeeded':raise ValueError('Prefix is not complete')
                a=seed_store.get_attempt(sj['selected_attempt']);o=seed_store.selected_outputs([source_id])[source_id]
                validate_memory(o,j['request']['memory_policy'])
                for key in ('request','response','parsed'):
                    sources[str((seed_store.run_dir/a[key+'_path']).resolve())]=a[key+'_file_hash']
                seeds.append({'target_job_id':j['job_id'],'source_run':str(seed_store.run_dir),'source_job_id':source_id,'source_attempt_id':sj['selected_attempt']})
            pending=jobs[prefix:]
            for j in pending:
                current=old.get_job(j['job_id'])
                attempts=old.connection.execute('SELECT COUNT(*) FROM attempts WHERE job_id=?',(j['job_id'],)).fetchone()[0]
                if attempts or current['status'] not in {'blocked_dependency','planned','ready'}:raise ValueError('Cannot resume an already attempted slot')
                j['request']['response_mime_type']='application/json'
                j['request']['input_hash']=digest({k:v for k,v in j['request'].items() if not k.startswith('_') and k!='input_hash'})
            cfg=copy.deepcopy(old.manifest['config']);cfg['run_id']=f'novo_{cid}_p03_continuation_20261124_v1'
            total=0
            for j in pending:
                r=j['request'];total+=r['input_token_bound']+r['max_output_tokens']+history_count(r['memory_policy'],len(j['dependencies']))*(3*r['memory_policy']['max_serialized_bytes']+32)
            cfg['runtime'].update(max_attempts_per_job=1,per_attempt_timeout_seconds=900,
                budget_policy={'max_jobs':len(pending),'max_submissions':len(pending),'token_budget':total,'timeout_seconds':604800})
            cfg['continuation_policy']={'authorization':'User: restart the blocked chains if it can run now','original_run':str(old.run_dir),
                'preserve_original_job_ids_and_sampling_seeds':True,'imported_predecessors':len(seeds),'unattempted_slots':len(pending),
                'response_mime_type':'application/json','concurrent_chains':4,'failure_policy':'One attempt; deterministic local JSON/format repair before validation; no automatic replacement; uncertain outcomes held.'}
            manifest={'schema_version':'novo_run_v1','run_id':cfg['run_id'],'config':cfg,'source_hashes':sources,'schedule_hash':digest(jobs),
                'implementation_hashes':_implementation_hashes(ROOT),'prompt_hashes':_prompt_hashes(cfg),'environment':_environment(),
                'blocked':[],'scientific_status':'development_continuation','imported_seeds':seeds,
                'new_request_job_ids':[j['job_id'] for j in pending]}
            run=ROOT/'data/NOVO-data/generated'/cid/cfg['run_id']/'runtime';store=JobStore(run,manifest=manifest)
            try:
                with store.coordinator_lock():
                    store.add_jobs(jobs)
                    for seed in seeds:
                        source=alternate if seed['source_run']!=str(old.run_dir) else old
                        import_seed(store,seed['target_job_id'],source,seed['source_job_id'])
                    store.refresh_ready()
                check=preflight(store,require_context=True)
                if not check['valid']:raise ValueError(check['errors'])
                first=store.get_job(pending[0]['job_id']);assert first['status']=='ready'
                prepared=bounded_request(first,store.selected_outputs(first['dependencies']),cfg)
                # Same original scientific prompt/history, with explicit JSON transport.
                expected=build_request(old.get_job(first['job_id']),store.selected_outputs(first['dependencies']))
                assert prepared['prompt']==expected['prompt'] and prepared['history_selection']==expected['history_selection']
            finally:store.close()
            runs.append({'call_id':cid,'run_dir':str(run),'original_run':str(old.run_dir),'seed_count':prefix,'new_request_count':len(pending)})
        finally:
            if alternate:alternate.close()
            old.close()
    result={'authorization':'Restart blocked chains where accepted predecessors permit continuation','runs':runs,
            'new_request_limit':sum(r['new_request_count'] for r in runs),'imported_predecessors':sum(r['seed_count'] for r in runs),
            'held_or_complete':[r for r in inventory if not r['eligible']],'concurrent_chains':4,'new_p05_requests':0}
    if len(runs)!=47 or result['new_request_limit']!=1754:raise ValueError('Unexpected restart scope')
    atomic_json(launch,result);return result


def bounded_request(job,selected,cfg):
    req=build_request(job,selected)
    if req['input_token_bound']+req['max_output_tokens']>cfg['provider_readiness'][job['model']]['context_window_tokens']:
        raise ValueError('Context capacity exceeded; history must not be trimmed')
    for item in req['_payload'].get('ORDERED_PREVIOUS_PROPOSALS',[]):
        if len(json.dumps(item,ensure_ascii=False,sort_keys=True,indent=2).encode())>req['memory_policy']['max_serialized_bytes']:
            raise ValueError('Memory exceeds frozen bound')
    return req


def validator(request,response):
    validate_transport(request,response)
    try:checked,audit=repair_saved(request,response)
    except ValueError:
        # Exact whitespace restoration and empty-placeholder removal only;
        # all scientific text and original hard validation limits are retained.
        checked,audit=repair_format(request,response)
    checked['continuation_local_format_audit']=audit
    return checked


def publish_call(entry,store):
    tables=Path(entry['original_run']).parent/'tables';path=tables/'proposals.json'
    records=read_json(path);by_id={r['record_id']:r for r in records}
    wanted=set(store.manifest['new_request_job_ids']);outputs=store.selected_outputs()
    for job in store.jobs('succeeded'):
        if job['job_id'] not in wanted:continue
        o=outputs[job['job_id']]
        row={k:job.get(k) for k in ('call_id','model','condition','slot_index','replicate_id')}
        row.update(record_id=job['job_id'],proposal_uid=job['job_id'],origin='ai',entity_kind='proposal',
                   source_run_id=store.run_id,sections=o['sections'],title=o['title'],memory_summary=o.get('memory_summary'),
                   continuation_of_run=entry['original_run'])
        if job['job_id'] in by_id and by_id[job['job_id']]!=row:raise ValueError('Conflicting selected proposal export')
        by_id[job['job_id']]=row
    if len({(r['condition'],r['model'],r['slot_index'],r['replicate_id']) for r in by_id.values()})!=len(by_id):raise ValueError('Duplicate logical proposal slot')
    backup=OUT/'table_backups'/entry['call_id']/'proposals.json'
    if not backup.exists():atomic_json(backup,records)
    atomic_json(path,list(by_id.values()),overwrite=True)
    index=read_json(tables/'measurement_index_v3.json');measured={r['record_id'] for r in index['records'] if r['stage']=='ai_p05'}
    atomic_json(tables/'ai_p05_pending_current.json',[r for rid,r in by_id.items() if rid not in measured],overwrite=True)
    publish_chain_status(entry,store)


def publish_chain_status(entry,store):
    jobs=store.jobs();counts=Counter(j['status'] for j in jobs)
    result={'call_id':entry['call_id'],'run_dir':str(store.run_dir),
            'scheduled_slots':len(jobs),'accepted_slots':counts['succeeded'],
            'complete':counts['succeeded']==len(jobs),'counts':dict(counts),
            'unresolved_slots':[{'slot':j['slot_index'],'job_id':j['job_id'],'status':j['status']} for j in jobs if j['status']!='succeeded'],
            'updated_unix':time.time()}
    atomic_json(Path(entry['original_run']).parent/'tables/p03_chain_status_current.json',result,overwrite=True)
    return result


def run_call(entry):
    if STOP.is_set():return {'status':'not_started_stop_requested'}
    store=open_run(entry['run_dir'])
    try:
        check=preflight(store,require_context=True)
        if not check['valid']:raise ValueError(check['errors'])
        cfg=store.manifest['config'];policy=cfg['runtime']['budget_policy']
        runner=Runner(store,AIModelsInterface(live=True),request_builder=lambda j,o:bounded_request(j,o,cfg),validator=validator,
                      provider_concurrency={'google':1},max_attempts=1,per_attempt_timeout_seconds=900)
        with ACTIVE_LOCK:ACTIVE[entry['call_id']]=runner
        if STOP.is_set():runner.request_stop()
        try:
            result=runner.run(max_jobs=policy['max_jobs'],max_submissions=policy['max_submissions'],token_budget=policy['token_budget'],
                              timeout_seconds=policy['timeout_seconds'],job_ids=store.manifest['new_request_job_ids'])
        finally:
            with ACTIVE_LOCK:ACTIVE.pop(entry['call_id'],None)
        store.export();publish_call(entry,store);atomic_json(Path(entry['run_dir'])/'continuation_result.json',result,overwrite=True)
        return result
    finally:store.close()


def status():
    launch=read_json(OUT/'launch_manifest.json');counts=Counter();rows=[];attempts=0
    for entry in launch['runs']:
        store=open_run(entry['run_dir'])
        try:
            ids=set(store.manifest['new_request_job_ids']);c=Counter(j['status'] for j in store.jobs() if j['job_id'] in ids);counts.update(c)
            n=store.connection.execute("SELECT COUNT(*) FROM attempts WHERE owner!='imported_selected_output'").fetchone()[0];attempts+=n
            rows.append({'call_id':entry['call_id'],'new_jobs':dict(c),'new_attempts':n})
        finally:store.close()
    result={'new_jobs':dict(counts),'new_attempts':attempts,'previously_accepted_imported':launch['imported_predecessors'],
            'new_request_limit':launch['new_request_limit'],'calls':rows,'updated_unix':time.time()}
    atomic_json(OUT/'status.json',result,overwrite=True);return result


def watch():
    from dotenv import load_dotenv
    load_dotenv(ROOT/'.env',override=False)
    lock=(OUT/'coordinator.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    def stop(*_):
        STOP.set()
        with ACTIVE_LOCK:
            for runner in ACTIVE.values():runner.request_stop()
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    launch=read_json(OUT/'launch_manifest.json')
    atomic_json(OUT/'coordinator_state.json',{'pid':os.getpid(),'status':'running','started_unix':time.time()},overwrite=True)
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures={pool.submit(run_call,e):e for e in launch['runs']};errors=[]
            while futures:
                if (OUT/'stop').exists():stop()
                finished,_=wait(futures,timeout=30,return_when=FIRST_COMPLETED)
                for future in finished:
                    entry=futures.pop(future)
                    try:future.result()
                    except Exception as exc:errors.append({'call_id':entry['call_id'],'error':str(exc)});stop()
                current=status();print(json.dumps({k:v for k,v in current.items() if k!='calls'}),flush=True)
            atomic_json(OUT/'coordinator_state.json',{'pid':os.getpid(),'status':'stopped' if STOP.is_set() else 'terminal','errors':errors,'updated_unix':time.time()},overwrite=True)
    finally:lock.close()


def start():
    pause=OUT/'generation_pause.json'
    if (OUT/'stop').exists() or (pause.exists() and read_json(pause).get('paused')):
        raise ValueError('P03 generation is paused/stopped. An explicit user resume instruction is required before clearing the pause and stop markers.')
    # Hold the launch lock until the child acknowledges its own coordinator lock.
    lock=(OUT/'launch.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    try:
        probe=(OUT/'coordinator.lock').open('a')
        fcntl.flock(probe,fcntl.LOCK_EX|fcntl.LOCK_NB);probe.close()
        prior=OUT/'process.json'
        if prior.exists():
            pid=read_json(prior)['pid']
            try:os.kill(pid,0)
            except ProcessLookupError:pass
            else:raise ValueError('Existing coordinator process; do not duplicate')
        log=(OUT/'coordinator.log').open('ab')
        proc=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'watch'],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
        log.close();atomic_json(prior,{'pid':proc.pid,'started_unix':time.time(),'log':str(OUT/'coordinator.log')},overwrite=True)
        return read_json(prior)
    finally:lock.close()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','status','start','watch']);args=p.parse_args()
    if args.action=='prepare':
        r=prepare();print(json.dumps({'calls':len(r['runs']),'new_request_limit':r['new_request_limit'],'imported_predecessors':r['imported_predecessors']}))
    elif args.action=='start':print(json.dumps(start()))
    elif args.action=='watch':watch()
    else:print(json.dumps(status()))
