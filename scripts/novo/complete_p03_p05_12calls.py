"""User-authorized Batch Flash P05 for 319 P03 proposals in 12 complete calls."""
import argparse
from collections import Counter
import copy
import fcntl
import json
import os
from pathlib import Path
import shutil
import sqlite3
import time
import subprocess
import sys
import run_persona_batches as shared
from NOVO.artifacts import atomic_json, read_json, file_digest, digest
from NOVO.cli import open_run, measure, preflight
from NOVO.measurement_jobs import planning_report
from NOVO.measurement_acceptance import POLICY, VERSION
from NOVO.measurement_validation import VERSION as VALIDATION_VERSION
from NOVO.job_store import TERMINAL

ROOT=shared.ROOT
BASE=ROOT/'data/NOVO-data/prepared/gemini_all_calls_20261120_v1'
OUT=BASE/'complete_p03_p05_20261125_v1'
EXPECTED=319


def assert_unassigned(ids):
    found=[];ledgers=0
    for folder,dirs,files in os.walk(ROOT/'data/NOVO-data/generated'):
        dirs[:]=[d for d in dirs if d not in {'jobs','batches','tables','cache','exports','__pycache__'}]
        if 'runtime.sqlite' not in files:continue
        ledgers+=1;db=sqlite3.connect('file:'+str(Path(folder)/'runtime.sqlite')+'?mode=ro',uri=True)
        try:
            for jid,task,target,status in db.execute("SELECT job_id,json_extract(spec_json,'$.task'),json_extract(spec_json,'$.target_id'),status FROM jobs WHERE json_extract(spec_json,'$.task')='component_extraction'"):
                if target in ids:found.append({'run':folder,'job_id':jid,'target':target,'status':status})
        finally:db.close()
    if found:raise ValueError('Existing P05 assignments: '+str(found[:5]))
    return {'ledgers_checked':ledgers,'existing_assignments':0,'unique_sources':len(ids)}


def prepare():
    path=OUT/'launch_manifest.json'
    if path.exists():return read_json(path)
    coverage=read_json(BASE/'p03_paused_snapshot_20261125_v1/call_coverage.json')
    selected={r['call_id']:r for r in coverage if r['p03_chain_complete']}
    if len(selected)!=12 or sum(r['p03_accepted'] for r in selected.values())!=355:
        raise ValueError('Complete-chain cohort changed')
    calls={e['call_id']:e for e in read_json(BASE/'launch_manifest_q3.json')['calls']}
    continuation={e['call_id']:e for e in read_json(BASE/'p03_continuation_20261124_v1/launch_manifest.json')['runs']}
    wanted=[];cohort=[]
    for cid in sorted(selected):
        entry=calls[cid];tables=Path(entry['generation']['run_dir']).parent/'tables'
        proposals=[r for r in read_json(tables/'proposals.json') if r['condition']=='G-sequential-different']
        if len(proposals)!=selected[cid]['p03_accepted']:raise ValueError('P03 cohort changed')
        measured={r['record_id'] for r in read_json(tables/'measurement_index_v3.json')['records'] if r['stage']=='ai_p05'}
        missing=[r for r in proposals if r['record_id'] not in measured]
        cohort.append({'call_id':cid,'p03_proposals':len(proposals),'existing_p05':len(proposals)-len(missing),'new_p05':len(missing)})
        if not missing:continue
        source_store=open_run(continuation[cid]['run_dir'])
        try:
            accepted=source_store.selected_outputs([r['record_id'] for r in missing])
            for proposal in missing:
                if proposal['sections']!=accepted[proposal['record_id']]['sections']:
                    raise ValueError('Export differs from immutable selected output')
        finally:source_store.close()
        wanted.extend(missing)
    ids={r['record_id'] for r in wanted}
    if len(ids)!=len(wanted) or len(ids)!=EXPECTED:raise ValueError('Expected exactly 319 missing extractions')
    # Scan all ledgers before creating any new P05 assignment.
    audit_path=OUT/'duplicate_check.json'
    if not audit_path.exists():atomic_json(audit_path,assert_unassigned(ids))
    atomic_json(OUT/'cohort_coverage_before.json',cohort)
    runs=[]
    for cid in sorted({r['call_id'] for r in wanted}):
        entry=calls[cid];sources=[r for r in wanted if r['call_id']==cid]
        folder=OUT/cid;source=folder/'p05_inputs.json';atomic_json(source,sources)
        cfg=read_json(Path(entry['source_folder'])/'human_p05_config.json')
        cfg.update(run_id=f'novo_{cid}_complete_p03_p05_20261125_v1',source_manifest=str(source),
                   prompt_root=str(ROOT/'prompts/novo/v10_measurement_parts'),
                   measurement_acceptance_policy=POLICY,measurement_validation_version=VALIDATION_VERSION,
                   recovery_authorization='User: do the 319 additional Flash P05 extractions for the 12 complete P03 calls in batch mode. Proposal generation remains paused.')
        cfg['runtime']['max_attempts_per_job']=1
        report=planning_report(cfg,'extract-components',sources)
        if report['blocked']:raise ValueError(report['blocked'])
        if cfg.get('measurement_execution',{}).get('mode')!='google_batch':raise ValueError('Batch mode required')
        for j in report['jobs']:
            if j['model']!='gemini-3.8-flash' or j['task']!='component_extraction':raise ValueError('Wrong model/task')
            if j['request']['settings']['thinking_level']!='medium':raise ValueError('Thinking setting changed')
        shared.budget(cfg,report['jobs']);atomic_json(folder/'config.json',cfg)
        receipt=measure(cfg,'extract-components',source,dry_run=False)
        store=open_run(receipt['run_dir'])
        try:
            checked=preflight(store,require_context=True)
            if not checked['valid']:raise ValueError(checked['errors'])
            if {j['target_id'] for j in store.jobs()}!={r['record_id'] for r in sources}:raise ValueError('Target mismatch')
        finally:store.close()
        runs.append({'call_id':cid,'trial':str(Path(entry['generation']['run_dir']).parent),'source_count':len(sources),'source_sha256':file_digest(source),**receipt})
    result={'authorization':'User requested 319 additional Flash P05 extractions in batch mode for the 12 complete P03 calls',
            'requests':EXPECTED,'model':'gemini-3.8-flash','thinking_level':'medium','execution_mode':'google_batch',
            'runs':runs,'cohort':cohort,'reused_p05':36,'generation_requests':0,'max_attempts_per_job':1}
    atomic_json(path,result);return result


def accepted_output(store,jid,result):
    path=OUT/'local_json_repairs'/(jid+'.json')
    if not path.exists():return result
    artifact=read_json(path);j=store.get_job(jid);a=store.get_attempt(j['selected_attempt'])
    if artifact['response_sha256']!=a['response_file_hash']:raise ValueError('Repair source hash differs')
    return artifact['record']


def status():
    counts=Counter();availability=Counter();submitted=0;rows=[]
    for entry in read_json(OUT/'launch_manifest.json')['runs']:
        store=open_run(entry['run_dir'])
        try:
            c=store.status()['counts'];counts.update(c);rows.append({'call_id':entry['call_id'],'counts':c})
            for jid,result in store.selected_outputs().items():
                result=accepted_output(store,jid,result)
                a=result.get('representation_availability',{});availability['abstracts']+=bool(a.get('abstract'));availability['component_text']+=bool(a.get('component_texts'))
            for created in store.run_dir.glob('batches/*/created.json'):
                if read_json(created).get('name'):submitted+=len(read_json(created.parent/'intent.json')['entries'])
        finally:store.close()
    result={'counts':dict(counts),'availability':dict(availability),'provider_confirmed_requests':submitted,
            'terminal':sum(counts.values())==EXPECTED and all(k in TERMINAL for k in counts),'calls':rows,'updated_unix':time.time()}
    atomic_json(OUT/'status.json',result,overwrite=True);return result


def publish(*, operation='previously_unattempted_complete_chain_p03_p05'):
    current=status()
    if not current['terminal']:raise ValueError('P05 still running')
    published=[]
    for entry in read_json(OUT/'launch_manifest.json')['runs']:
        trial=Path(entry['trial']);index_path=trial/'tables/measurement_index_v3.json'
        backup=OUT/'index_backups'/entry['call_id']/'measurement_index_v3.json';backup.parent.mkdir(parents=True,exist_ok=True)
        if not backup.exists():shutil.copy2(index_path,backup)
        index=read_json(index_path);by_key={(r['stage'],r['record_id']):r for r in index['records']}
        store=open_run(entry['run_dir'])
        try:
            outputs=store.selected_outputs()
            for job in store.jobs('succeeded'):
                result=accepted_output(store,job['job_id'],outputs[job['job_id']]);a=store.get_attempt(job['selected_attempt'])
                req=store.run_dir/a['request_path'];resp=store.run_dir/a['response_path']
                read_json(req,a['request_file_hash']);read_json(resp,a['response_file_hash'])
                artifact={'acceptance_policy':POLICY,'acceptance_version':VERSION,'record_id':job['target_id'],'stage':'ai_p05',
                          'provenance':{'request_path':str(req),'response_path':str(resp),'request_sha256':a['request_file_hash'],'response_sha256':a['response_file_hash'],'operation':operation,'paid_retry':False},'record':result}
                repair_path=OUT/'local_json_repairs'/(job['job_id']+'.json')
                if repair_path.exists():artifact['provenance']['local_json_repair_path']=str(repair_path)
                suffix='_repaired' if repair_path.exists() else ''
                path=trial/'measurements'/OUT.name/(job['job_id']+suffix+'.json');atomic_json(path,artifact)
                row={'stage':'ai_p05','record_id':job['target_id'],'job_id':job['job_id'],'call_id':job['call_id'],'source_run':str(store.run_dir),'original_status':'succeeded','status':'accepted_unverified','accepted_for_analysis':True,'artifact_path':str(path),'artifact_sha256':file_digest(path),'representation_availability':result['representation_availability']}
                key=('ai_p05',job['target_id'])
                if key in by_key and by_key[key]!=row:
                    if by_key[key].get('job_id')!=job['job_id'] or not repair_path.exists():raise ValueError('Conflicting existing extraction')
                by_key[key]=row;published.append(row)
            store.export()
        finally:store.close()
        index['records']=list(by_key.values());atomic_json(index_path,index,overwrite=True)
        # Preserve all other proposals in the remaining P05 inventory.
        remaining=[r for r in read_json(trial/'tables/proposals.json') if ('ai_p05',r['record_id']) not in by_key]
        atomic_json(trial/'tables/ai_p05_pending_current.json',remaining,overwrite=True)
    atomic_json(OUT/'published_registry_rows.json',published,overwrite=True)
    return {'published':len(published),**current}


def repair_local_json():
    from repair_p05_literal_escapes import escape_invalid_backslashes
    from NOVO.measurement_acceptance import accept_response
    repaired=[];unresolved=[]
    for entry in read_json(OUT/'launch_manifest.json')['runs']:
        store=open_run(entry['run_dir'])
        try:
            for jid,result in store.selected_outputs().items():
                if not result.get('json_repair',{}).get('unresolved_parse_error'):continue
                j=store.get_job(jid);a=store.get_attempt(j['selected_attempt'])
                req=read_json(store.run_dir/a['request_path'],a['request_file_hash'])
                response=read_json(store.run_dir/a['response_path'],a['response_file_hash'])
                normalized,changes=escape_invalid_backslashes(response['raw_response'])
                if not changes:unresolved.append(jid);continue
                fixed=accept_response(req,{**response,'raw_response':normalized})
                if fixed.get('json_repair',{}).get('unresolved_parse_error'):
                    unresolved.append(jid);continue
                atomic_json(OUT/'local_json_repairs'/(jid+'.json'),
                    {'job_id':jid,'record_id':j['target_id'],'response_sha256':a['response_file_hash'],
                     'repair':'escape_invalid_literal_backslashes','changes':changes,'new_api_requests':0,'record':fixed})
                repaired.append(jid)
        finally:store.close()
    result={'repaired':repaired,'unresolved':unresolved,'new_api_requests':0}
    atomic_json(OUT/'local_json_repair_status.json',result,overwrite=True)
    return result


def watch():
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types
    load_dotenv(ROOT/'.env',override=False)
    lock=(OUT/'coordinator.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    client=genai.Client(http_options=types.HttpOptions(timeout=120000,retry_options=types.HttpRetryOptions(attempts=1)))
    state={'pid':os.getpid(),'status':'running','started_unix':time.time()}
    atomic_json(OUT/'coordinator_state.json',state,overwrite=True)
    try:
        while True:
            for entry in read_json(OUT/'launch_manifest.json')['runs']:
                result,done=shared.tick(entry['run_dir'],client)
                if result.get('hold'):raise ValueError(result)
                if result.get('submitted'):print(json.dumps({'call_id':entry['call_id'],**result['submitted']}),flush=True)
            current=status();print(json.dumps({k:v for k,v in current.items() if k!='calls'}),flush=True)
            state['updated_unix']=time.time();atomic_json(OUT/'coordinator_state.json',state,overwrite=True)
            if current['terminal']:
                repair_local_json()
                result=publish();print(json.dumps({'published':result['published']}),flush=True)
                state['status']='terminal';state['published']=result['published'];break
            time.sleep(30)
    except BaseException as exc:
        state.update(status='stopped_requires_inspection',error_class=type(exc).__name__,error=str(exc)[:1500])
        raise
    finally:
        state['updated_unix']=time.time();atomic_json(OUT/'coordinator_state.json',state,overwrite=True)
        client.close();lock.close()


def start():
    lock=(OUT/'launch.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    try:
        probe=(OUT/'coordinator.lock').open('a');fcntl.flock(probe,fcntl.LOCK_EX|fcntl.LOCK_NB);probe.close()
        prior=OUT/'process.json'
        if prior.exists():
            pid=read_json(prior)['pid']
            try:os.kill(pid,0)
            except ProcessLookupError:pass
            else:raise ValueError('Coordinator already exists')
        logfile=(OUT/'coordinator.log').open('ab')
        proc=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'watch'],cwd=ROOT,
            stdout=logfile,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,start_new_session=True)
        logfile.close();atomic_json(prior,{'pid':proc.pid,'started_unix':time.time(),'log':str(OUT/'coordinator.log')},overwrite=True)
        return read_json(prior)
    finally:lock.close()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','start','watch','status','publish']);a=p.parse_args()
    if a.action=='prepare':
        r=prepare();print(json.dumps({'runs':len(r['runs']),'requests':r['requests'],'cohort':r['cohort']}))
    elif a.action=='start':print(json.dumps(start()))
    elif a.action=='watch':watch()
    elif a.action=='publish':print(json.dumps(publish()))
    else:print(json.dumps(status()))
