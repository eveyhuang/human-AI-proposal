"""Recover saved P03 JSON without dispatching requests or unblocking descendants."""
from collections import Counter
import fcntl
import json
import re
import sqlite3
from pathlib import Path
import sys
import run_persona_batches as shared
from NOVO.artifacts import atomic_json, read_json, file_digest, digest
from NOVO.cli import open_run
from NOVO.generation_json import repair_proposal_json
from NOVO.ai_models_interface import validate_response
from run_gemini_all_calls import generation_sources

BASE=shared.BULK
OUT=BASE/'p03_json_recovery_20261124_v1'


def repair_saved(request,response):
    raw=response.get('raw_response','')
    if not raw.strip():raise ValueError('Provider returned no text; there is no JSON to repair')
    if response.get('finish_reason')!='completed':raise ValueError('Provider response was not complete')
    wrapper=None
    try:obj,audit=repair_proposal_json(raw)
    except ValueError:
        starts=list(re.finditer(r'\{\s*"title"\s*:',raw))
        if len(starts)!=1:raise ValueError('No unique proposal object boundary')
        start=starts[0].start();end=raw.rfind('}')+1
        if raw[end:].strip() not in ('','```','完善'):raise ValueError('Unrecognized trailing content')
        wrapper={'prefix':raw[:start],'suffix':raw[end:],'operation':'remove_non_scientific_wrapper'}
        obj,audit=repair_proposal_json(raw[start:end])
    if not audit.get('protected_text_preserved'):raise ValueError('Scientific text preservation unverified')
    checked=validate_response(request,{**response,'raw_response':json.dumps(obj,ensure_ascii=False)})
    return checked,{'json_repair':audit,'wrapper':wrapper,'scientific_text_preserved':True}


def run(apply=False):
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(BASE/'coordinator.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    inventory=OUT/'initial_failures.json'
    if not inventory.exists():
        rows=read_json('/private/tmp/novo_p03_failure_inventory_20261124.json')
        atomic_json(inventory,[r for r in rows if r['error']=='Response is not one valid JSON object'])
    rows=read_json(inventory);results=[]
    if len(rows)!=47:raise ValueError('Expected exactly 47 failed P03 JSON responses')
    try:
        for row in rows:
            store=open_run(row['run_dir'])
            try:
                with store.coordinator_lock():
                    a=dict(store.connection.execute('SELECT * FROM attempts WHERE job_id=? ORDER BY number DESC LIMIT 1',(row['job_id'],)).fetchone())
                    req=read_json(store.run_dir/a['request_path'],a['request_file_hash']);resp=read_json(store.run_dir/a['response_path'],a['response_file_hash'])
                    record={**row,'attempt_id':a['attempt_id'],'request_sha256':a['request_file_hash'],'response_sha256':a['response_file_hash']}
                    try:
                        checked,audit=repair_saved(req,resp);record.update(recovery_status='recovered',audit=audit)
                    except ValueError as exc:
                        record.update(recovery_status='not_locally_recoverable',remaining_error=str(exc));results.append(record);continue
                    if apply:
                        backup=OUT/'ledger_backups'/f"{row['call_id']}.sqlite";backup.parent.mkdir(parents=True,exist_ok=True)
                        if not backup.exists():
                            db=sqlite3.connect(backup);store.connection.backup(db);db.close()
                        receipt=OUT/'receipts'/f"{row['job_id']}.json";atomic_json(receipt,record)
                        checked['p03_local_json_repair']=audit
                        store.succeed(a['attempt_id'],checked,resp)
                        store.export()
                    results.append(record)
            finally:store.close()
        if apply:
            calls={e['call_id']:e for e in read_json(BASE/'launch_manifest_q3.json')['calls']}
            pending=[]
            for cid in sorted({r['call_id'] for r in results if r['recovery_status']=='recovered'}):
                proposals,_=generation_sources(calls[cid])
                recovered_ids={r['job_id'] for r in results if r['call_id']==cid and r['recovery_status']=='recovered'}
                pending.extend(r for r in proposals if r['record_id'] in recovered_ids)
            atomic_json(OUT/'p05_inputs_not_scheduled.json',pending)
        result={'applied':apply,'counts':dict(Counter(r['recovery_status'] for r in results)),
                'new_api_requests':0,'descendants_unblocked':0,'new_p05_requests_scheduled':0,'records':results}
        atomic_json(OUT/('status.json' if apply else 'dry_run.json'),result,overwrite=True)
        print(json.dumps({k:v for k,v in result.items() if k!='records'}))
        return result
    finally:lock.close()


if __name__=='__main__':run('--apply' in sys.argv)
