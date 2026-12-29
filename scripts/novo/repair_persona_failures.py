"""Audited local repair and explicitly authorized replacement of persona failures.

Original request/response bytes and the original frozen experiment remain intact.
Replacement draws live in separate runs and carry original-job lineage.
"""
import argparse
import copy
import json
import re
import sqlite3
import time
from pathlib import Path
import run_persona_batches as cohort
from NOVO.artifacts import read_json, atomic_json, digest, file_digest
from NOVO.cli import open_run, preflight, measure, _implementation_hashes, _environment, _prompt_hashes
from NOVO.job_store import JobStore
from NOVO.generation_json import repair_proposal_json
from NOVO.ai_models_interface import validate_response
from NOVO.proposal_generation import _job, build_request

ROOT = cohort.ROOT
DEST = cohort.DEST / 'generation_repair_20261124_v1'
VERSION = 'persona_recovery_20261124_v1'


def repair(request, response):
    if response.get('finish_reason') != 'completed':
        raise ValueError('Non-completed transport is not locally recoverable')
    raw = response['raw_response']; edits = []
    # Only these two observed non-scientific prefixes are admitted. No general
    # search for an arbitrary JSON fragment or silent removal of trailing text.
    prefixes = ["Greenspace? No, JSON only! Let's output strictly valid JSON.",
                '``` Wait—no markdown code fences! "Only generate a valid, parseable JSON... Do not include any extra text outside of the JSON string." So start directly with `{` and end with `}`.']
    for prefix in prefixes:
        if raw.startswith(prefix):
            raw = raw[len(prefix):]; edits.append({'operation':'remove_known_preamble','text':prefix})
    if not raw.lstrip().startswith(('{', '```json\n')):
        raise ValueError('Unrecognized text outside the JSON object')
    obj, audit = repair_proposal_json(raw)
    before = [(s.get('section_id'), s.get('heading'), s.get('text')) for s in obj.get('sections',[]) if s.get('text')]
    kept = []
    for s in obj.get('sections',[]):
        if s.get('text') == '' and set(s) <= {'section_id','heading','text'}:
            edits.append({'operation':'remove_empty_placeholder','value':s})
        elif set(s) == {'completion_flags','resource_assumptions'} and all(v == [] or obj.get(k) == v for k,v in s.items()):
            edits.append({'operation':'remove_duplicate_metadata_section','value':s})
        else: kept.append(s)
    obj['sections'] = kept
    sections = {s.get('section_id'):s.get('text') for s in kept}
    for quote in (obj.get('memory_summary') or {}).get('source_quotes',[]):
        source = sections.get(quote.get('section_id')); value = quote.get('quote')
        if isinstance(source,str) and isinstance(value,str) and value not in source:
            pattern = r'\s+'.join(re.escape(t) for t in value.split())
            matches = list(re.finditer(pattern, source)) if pattern else []
            if len(matches) == 1:
                exact = matches[0].group()
                edits.append({'operation':'restore_exact_quote_whitespace','before':value,'after':exact})
                quote['quote'] = exact
    after = [(s.get('section_id'), s.get('heading'), s.get('text')) for s in obj['sections'] if s.get('text')]
    if before != after: raise ValueError('Scientific text changed')
    checked = validate_response(request, {**response,'raw_response':json.dumps(obj,ensure_ascii=False)})
    return checked, {'version':VERSION,'edits':edits,'json_repair':audit,'scientific_text_preserved':True}


def recover(row, apply=False):
    store = open_run(row['run_dir'])
    try:
        with store.coordinator_lock():
            attempt = store.get_attempt(row['attempt_id'])
            req = read_json(store.run_dir/attempt['request_path'],attempt['request_file_hash'])
            resp = read_json(store.run_dir/attempt['response_path'],attempt['response_file_hash'])
            receipt = DEST/'local_receipts'/f"{row['job_id']}.json"
            if receipt.exists() and store.get_job(row['job_id'])['selected_attempt'] == row['attempt_id']: return read_json(receipt)
            try: checked, audit = repair(req,resp)
            except ValueError as exc:
                return {**row,'recovery_status':'refusal_retained' if resp.get('finish_reason') in {'refusal','safety'} else 'replacement_needed','remaining_error':str(exc)}
            result = {**row,'recovery_status':'locally_recovered','audit':audit,
                      'request_sha256':attempt['request_file_hash'],'response_sha256':attempt['response_file_hash']}
            if apply:
                job = store.get_job(row['job_id'])
                if job['status'] != 'failed_terminal' or job['selected_attempt']: raise ValueError('Unexpected source state')
                backup = DEST/'ledger_backups'/f"{store.run_id}.sqlite"
                backup.parent.mkdir(parents=True,exist_ok=True)
                if not backup.exists():
                    conn=sqlite3.connect(backup);store.connection.backup(conn);conn.close()
                # Receipt first: if interrupted, operator can reconcile before any API dispatch.
                checked['persona_local_repair'] = audit
                atomic_json(receipt,result)
                store.succeed(attempt['attempt_id'],checked,resp)
                with store.connection:
                    store.event('persona_local_repair',row['job_id'],attempt['attempt_id'],receipt=str(receipt),new_api_requests=0)
                store.export()
            return result
    finally: store.close()


def freeze_replacements(rows):
    runs = []
    for cid in sorted({r['call_id'] for r in rows}):
        subset = [r for r in rows if r['call_id']==cid]
        source = open_run(subset[0]['run_dir'])
        try:
            cfg = copy.deepcopy(source.manifest['config'])
            cfg['run_id'] = f'novo_{cid}_persona_replacement_20261124_v2'
            cfg['persona_recovery_policy'] = {'version':VERSION,'authorization':'User requested fixing the 22 failed generations on 2026-11-24. One replacement per non-refusal failure not locally recoverable.','original_run':str(source.run_dir),'replacement_draw':True}
            jobs=[]
            for row in subset:
                original=source.get_job(row['job_id']);req=copy.deepcopy(original['request'])
                req['prompt'] += ('\n\nSerialization reminder: return one complete JSON object only. No preamble, self-commentary, placeholder sections or placeholder citation IDs. '
                    'Include the complete proposal and nonempty memory_summary. Copy the supporting quote with its exact original whitespace. '
                    'Follow every hard section character limit; aim below the limit to allow a margin. Finish all required fields within the output budget.\n')
                req['input_token_bound']=len(req['prompt'].encode())
                req['input_hash']=digest({k:v for k,v in req.items() if not k.startswith('_') and k!='input_hash'})
                job=_job(cfg,'proposal',cid,'G-persona',original['model'],None,original['slot_index'],1,req)
                for key in ('native_size','persona_id','matched_human_proposal_uid','persona_coverage_status','identity_collision_flag','evidence_fingerprint'):job[key]=original[key]
                job.update(scheduled_set_size=len(subset),replacement_for_job_id=row['job_id'],original_attempt_id=row['attempt_id'])
                jobs.append(job)
            cohort.budget(cfg,jobs)
            manifest={'schema_version':'novo_run_v1','run_id':cfg['run_id'],'config':cfg,'source_hashes':{str(DEST/'initial_inventory.json'):file_digest(DEST/'initial_inventory.json')},'schedule_hash':digest(jobs),'implementation_hashes':_implementation_hashes(ROOT),'prompt_hashes':_prompt_hashes(cfg),'environment':_environment(),'blocked':[],'scientific_status':'development_replacement_draws'}
            run=ROOT/'data/NOVO-data/generated'/cid/cfg['run_id']/'runtime'
            store=JobStore(run,manifest=manifest)
            try:
                with store.coordinator_lock():store.add_jobs(jobs)
                check=preflight(store,require_context=True)
                if not check['valid']:raise ValueError(check['errors'])
            finally:store.close()
            runs.append({'call_id':cid,'run_dir':str(run),'jobs':len(jobs)})
        finally:source.close()
    return runs


def records_for(run, job_ids=None):
    store=open_run(run)
    try:
        outputs=store.selected_outputs();records=[]
        for j in store.jobs():
            if j['job_id'] not in outputs or (job_ids is not None and j['job_id'] not in job_ids):continue
            o=outputs[j['job_id']]
            records.append({'record_id':j['job_id'],'call_id':j['call_id'],'title':o['title'],'sections':o['sections'],'origin':'ai','condition':'G-persona','model':j['model'],'slot_index':j['slot_index'],'persona_id':j['persona_id'],'matched_human_proposal_uid':j['matched_human_proposal_uid'],'replacement_for_job_id':j.get('replacement_for_job_id'),'generation_run':str(run)})
        return records
    finally:store.close()


def prepare_measurements(plan):
    receipt=DEST/'p05_runs.json'
    if receipt.exists():return read_json(receipt)
    records=[]
    for row in plan['local']:
        records+=records_for(row['run_dir'],{row['job_id']})
    for entry in plan['replacement_runs']:records+=records_for(entry['run_dir'])
    atomic_json(DEST/'recovered_proposals.json',records)
    runs=[]
    for cid in sorted({r['call_id'] for r in records}):
        source=DEST/cid/'p05_inputs.json';subset=[r for r in records if r['call_id']==cid];atomic_json(source,subset)
        cfg=read_json(cohort.DEST/cid/'p05_config_template.json')
        cfg.update(run_id=f'novo_{cid}_persona_recovery_p05_20261124_v1',source_manifest=str(source))
        report=cohort.measurement_plan(cfg,'extract-components',subset)
        if report['blocked']:raise ValueError(report['blocked'])
        cohort.budget(cfg,report['jobs'])
        result=measure(cfg,'extract-components',source,dry_run=False)
        runs.append({'call_id':cid,**result})
    atomic_json(receipt,runs);return runs


def prepare():
    path=DEST/'repair_plan.json'
    if path.exists():return read_json(path)
    rows=[recover(r,True) for r in read_json(DEST/'initial_inventory.json')]
    plan={'version':VERSION,'local':[r for r in rows if r['recovery_status']=='locally_recovered'],
          'unresolved':[r for r in rows if r['recovery_status']=='refusal_retained'],
          'replacement_runs':freeze_replacements([r for r in rows if r['recovery_status']=='replacement_needed'])}
    atomic_json(path,plan)
    return plan


def watch():
    import fcntl
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types
    lock=(DEST/'coordinator.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    plan=read_json(DEST/'repair_plan.json');load_dotenv(ROOT/'.env',override=False)
    client=genai.Client(http_options=types.HttpOptions(timeout=120000,retry_options=types.HttpRetryOptions(attempts=1)))
    try:
        for stage in ('generation','p05'):
            runs=plan['replacement_runs'] if stage=='generation' else prepare_measurements(plan)
            while True:
                done=True;states=[]
                for entry in runs:
                    state,terminal=cohort.tick(entry['run_dir'],client);done &= terminal
                    if state.get('hold'):raise ValueError(state)
                    states.append({'call_id':entry['call_id'],**state})
                    if terminal:
                        store=open_run(entry['run_dir'])
                        try:
                            if stage=='generation':
                                for j in store.jobs('failed_terminal'):
                                    a=store.connection.execute('SELECT * FROM attempts WHERE job_id=? ORDER BY number DESC LIMIT 1',(j['job_id'],)).fetchone()
                                    recover({'call_id':j['call_id'],'run_dir':entry['run_dir'],'job_id':j['job_id'],'attempt_id':a['attempt_id']},True)
                            store.export()
                        finally:store.close()
                atomic_json(DEST/'state.json',{'stage':stage,'done':done,'updated_unix':time.time(),'calls':states},overwrite=True)
                print(json.dumps({'stage':stage,'done':done,'calls':states}),flush=True)
                if done:break
                time.sleep(30)
        outputs={}
        for entry in read_json(DEST/'p05_runs.json'):
            store=open_run(entry['run_dir'])
            try:outputs.update(store.selected_outputs())
            finally:store.close()
        atomic_json(DEST/'p05_records.json',outputs,overwrite=True)
    finally:client.close();lock.close()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['dry-run','prepare','watch']);args=p.parse_args()
    if args.action=='dry-run':
        for row in read_json(DEST/'initial_inventory.json'):
            r=recover(row);print(json.dumps({k:r.get(k) for k in ('job_id','recovery_status','remaining_error')}))
    elif args.action=='prepare':
        plan=prepare();print(json.dumps({'local':len(plan['local']),'refusals':len(plan['unresolved']),'replacements':sum(r['jobs'] for r in plan['replacement_runs'])}))
    else:watch()
