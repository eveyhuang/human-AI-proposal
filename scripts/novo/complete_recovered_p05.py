"""User-authorized Flash P05 for the 327 previously unextracted recovered P01s."""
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
import run_persona_batches as shared
from NOVO.artifacts import atomic_json, read_json, file_digest, digest
from NOVO.cli import open_run, measure, preflight
from NOVO.measurement_jobs import planning_report
from NOVO.measurement_acceptance import POLICY, VERSION
from NOVO.measurement_validation import VERSION as VALIDATION_VERSION
from NOVO.job_store import TERMINAL

ROOT=shared.ROOT
BASE=ROOT/'data/NOVO-data/prepared/gemini_all_calls_20261120_v1'
OUT=BASE/'recovered_p01_p05_20261124_v1'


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
    original=read_json(BASE/'proposal_json_recovery_20261123_v1/status.json')
    wanted=original['pending_measurements'];ids={r['record_id'] for r in wanted}
    if len(ids)!=len(wanted) or len(ids)!=327:raise ValueError('Authorized source count changed')
    # This check runs before any new ledger is created.
    audit_path=OUT/'duplicate_check.json'
    if not audit_path.exists():atomic_json(audit_path,assert_unassigned(ids))
    calls={e['call_id']:e for e in read_json(BASE/'launch_manifest_q3.json')['calls']}
    runs=[]
    for cid in sorted({r['call_id'] for r in wanted}):
        entry=calls[cid];subset={r['record_id'] for r in wanted if r['call_id']==cid}
        source_path=Path(next(r['input_path'] for r in wanted if r['call_id']==cid))
        sources=[r for r in read_json(source_path) if r['record_id'] in subset]
        if {r['record_id'] for r in sources}!=subset:raise ValueError('Missing sources')
        old=open_run(entry['generation']['run_dir'])
        try:
            outputs=old.selected_outputs()
            for r in sources:
                if r['sections']!=outputs[r['record_id']]['sections']:raise ValueError('Scientific sections changed')
        finally:old.close()
        folder=OUT/cid;source=folder/'p05_inputs.json';atomic_json(source,sources)
        cfg=read_json(Path(entry['source_folder'])/'human_p05_config.json')
        cfg.update(run_id=f'novo_{cid}_recovered_p01_p05_20261124_v1',source_manifest=str(source),
                   prompt_root=str(ROOT/'prompts/novo/v10_measurement_parts'),
                   measurement_acceptance_policy=POLICY,measurement_validation_version=VALIDATION_VERSION,
                   recovery_authorization='User requested the 327 Flash P05 extractions on 2026-11-24. No proposal generation or P03 continuation.')
        cfg['runtime']['max_attempts_per_job']=1
        report=planning_report(cfg,'extract-components',sources)
        if report['blocked']:raise ValueError(report['blocked'])
        if {j['model'] for j in report['jobs']}!={'gemini-3.8-flash'}:raise ValueError('Wrong model')
        shared.budget(cfg,report['jobs']);atomic_json(folder/'config.json',cfg)
        receipt=measure(cfg,'extract-components',source,dry_run=False)
        store=open_run(receipt['run_dir'])
        try:
            checked=preflight(store,require_context=True)
            if not checked['valid']:raise ValueError(checked['errors'])
        finally:store.close()
        runs.append({'call_id':cid,'trial':str(Path(entry['generation']['run_dir']).parent),'source_count':len(sources),'source_sha256':file_digest(source),**receipt})
    result={'authorization':'User: lets do the 327 Flash P05 extractions','requests':327,'model':'gemini-3.8-flash','runs':runs,'generation_requests':0}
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
            'terminal':sum(counts.values())==327 and all(k in TERMINAL for k in counts),'calls':rows,'updated_unix':time.time()}
    atomic_json(OUT/'status.json',result,overwrite=True);return result


def publish():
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
                          'provenance':{'request_path':str(req),'response_path':str(resp),'request_sha256':a['request_file_hash'],'response_sha256':a['response_file_hash'],'operation':'previously_unattempted_recovered_proposal_p05','paid_retry':False},'record':result}
                repair_path=OUT/'local_json_repairs'/(job['job_id']+'.json')
                if repair_path.exists():artifact['provenance']['local_json_repair_path']=str(repair_path)
                suffix='_repaired' if repair_path.exists() else ''
                path=trial/'measurements/recovered_p01_p05_20261124_v1'/(job['job_id']+suffix+'.json');atomic_json(path,artifact)
                row={'stage':'ai_p05','record_id':job['target_id'],'job_id':job['job_id'],'call_id':job['call_id'],'source_run':str(store.run_dir),'original_status':'succeeded','status':'accepted_unverified','accepted_for_analysis':True,'artifact_path':str(path),'artifact_sha256':file_digest(path),'representation_availability':result['representation_availability']}
                key=('ai_p05',job['target_id'])
                if key in by_key and by_key[key]!=row:
                    if by_key[key].get('job_id')!=job['job_id'] or not repair_path.exists():raise ValueError('Conflicting existing extraction')
                by_key[key]=row;published.append(row)
            store.export()
        finally:store.close()
        index['records']=list(by_key.values());atomic_json(index_path,index,overwrite=True)
        # Include newly recovered P03 proposals in the current gap inventory.
        # They are not part of this explicitly bounded 327-request batch.
        remaining=[r for r in read_json(trial/'tables/proposals.json') if ('ai_p05',r['record_id']) not in by_key]
        atomic_json(trial/'tables/ai_p05_pending_current.json',remaining,overwrite=True)
    atomic_json(OUT/'published_registry_rows.json',published,overwrite=True)
    return {'published':len(published),**current}


def watch():
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types
    load_dotenv(ROOT/'.env',override=False)
    lock=(OUT/'coordinator.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    client=genai.Client(http_options=types.HttpOptions(timeout=120000,retry_options=types.HttpRetryOptions(attempts=1)))
    try:
        while True:
            for entry in read_json(OUT/'launch_manifest.json')['runs']:
                result,done=shared.tick(entry['run_dir'],client)
                if result.get('hold'):raise ValueError(result)
            current=status();print(json.dumps({k:v for k,v in current.items() if k!='calls'}),flush=True)
            if current['terminal']:
                result=publish();print(json.dumps({'published':result['published']}),flush=True);break
            time.sleep(30)
    finally:client.close();lock.close()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','watch','status','publish']);a=p.parse_args()
    if a.action=='prepare':
        r=prepare();print(json.dumps({'runs':len(r['runs']),'requests':r['requests']}))
    elif a.action=='watch':watch()
    elif a.action=='publish':print(json.dumps(publish()))
    else:print(json.dumps(status()))
