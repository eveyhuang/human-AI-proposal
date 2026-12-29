"""Recover saved measurements; submit only previously unattempted sources.

Offline: recover / prepare / status. Paid Gemini Batch: tick --live / watch --live.
Original ledgers are immutable inputs. New runs have one attempt per source.
"""
from pathlib import Path
import argparse
import collections
import datetime
import fcntl
import json
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'src'))
from NOVO.artifacts import atomic_json, read_json
from NOVO.cli import measure, open_run, preflight
from NOVO.measurement_jobs import planning_report
from NOVO.measurement_recovery import recover_run
from NOVO.measurement_validation import VERSION
from prepare_gemini_all_calls import freeze_budget
from run_gemini_all_calls import batch_tick, generation_sources, completed

BASE = ROOT/'data/NOVO-data/prepared/gemini_all_calls_20261120_v1'
OUT = BASE/'recovery_20261122_v2'
STAGES = ('human_p05','human_p10','ai_p05','ai_p10')


def write(path, value): atomic_json(path, value, overwrite=True)
def timestamp(): return datetime.datetime.now().astimezone().isoformat(timespec='seconds')


def inventory():
    return read_json(BASE/'launch_manifest_q3.json')['calls']


def runs(entry):
    values = [('human_p05', entry['human_p05']['run_dir'])]
    for stage in STAGES[1:]:
        p = Path(entry['source_folder'])/(stage+'_run.json')
        if p.exists() and not read_json(p).get('empty'): values.append((stage, read_json(p)['run_dir']))
    receipt = OUT/entry['call_id']/'additional_runs.json'
    if receipt.exists(): values += [(r['stage'], r['run_dir']) for r in read_json(receipt)]
    return values


def recover():
    totals = collections.defaultdict(collections.Counter)
    regression = []
    for entry in inventory():
        trial = Path(entry['generation']['run_dir']).parent
        rows = []; seen = set()
        for stage, run in runs(entry):
            for row in recover_run(run, trial/'measurements/recovery_v2', stage):
                key = (stage, row['record_id'])
                if key in seen: raise ValueError('Duplicate source extraction: '+str(key))
                seen.add(key); rows.append(row)
                d = totals[stage]; d['scheduled'] += 1; d[row['status']] += 1
                if row.get('artifact_path'): d['returned'] += 1
                for field in ('components_valid','abstract_valid','basic_valid','mapping_available','mapping_valid'):
                    if row.get(field): d[field] += 1
                if row.get('locator_repairs'): d['records_with_offset_repairs'] += 1
                if row['original_status'] == 'failed_terminal' and row['status'] in ('fully_valid','partially_valid'):
                    d['recovered_original_failure'] += 1
                if row['original_status'] == 'succeeded' and row['status'] == 'unusable': regression.append(row)
        write(trial/'tables/measurement_index_v2.json', {'validation_version':VERSION, 'records':rows})
        print(json.dumps({'recovered_call':entry['call_id']}), flush=True)
    result = {'updated_at':timestamp(),'validation_version':VERSION,'stages':totals,
              'accepted_to_unusable_regressions':regression,'original_ledgers_modified':False}
    write(OUT/'recovery_status.json', result)
    if regression: raise ValueError('Previously accepted records became unusable; inspect regression report')
    return result


def prepare():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = []; excluded = collections.Counter()
    for entry in inventory():
        cid = entry['call_id']; trial = Path(entry['generation']['run_dir']).parent
        existing = read_json(trial/'tables/measurement_index_v2.json')['records']
        attempted = {stage:{r['record_id'] for r in existing if r['stage']==stage} for stage in STAGES}
        humans = read_json(Path(entry['source_folder'])/'human_sources.json')
        ps, rs = generation_sources(entry)  # includes available outputs despite sequential hold
        groups = {'human_p05':[r for r in humans if r['entity_kind']=='proposal'],
                  'human_p10':[r for r in humans if r['entity_kind']=='review'], 'ai_p05':ps,'ai_p10':rs}
        receipt_path = OUT/cid/'additional_runs.json'
        receipts = read_json(receipt_path) if receipt_path.exists() else []
        already = {r['stage'] for r in receipts}
        for stage, sources in groups.items():
            if stage in already: continue
            inputs = []
            for r in sources:
                if r['record_id'] in attempted[stage]: excluded[stage] += 1; continue
                if stage.endswith('p10'):
                    inputs.append({'record_id':r['record_id'],'call_id':cid,'proposal_uid':r['proposal_uid'],
                                   'review_sections':r['sections']})
                else: inputs.append({'record_id':r['record_id'],'call_id':cid,'sections':r['sections']})
            if not inputs: continue
            task = 'extract-components' if stage.endswith('p05') else 'extract-review-claims'
            cfg = read_json(Path(entry['source_folder'])/'human_p05_config.json')
            cfg.update(run_id=f'novo_{cid}_{stage}_completion_20261122_v2',prompt_root=str(ROOT/'prompts/novo/v10_measurement_parts'),
                       measurement_validation_version=VERSION,review_mapping_mode='basic')
            source = OUT/cid/(stage+'_inputs.json')
            cfg['source_manifest'] = str(source)
            report = planning_report(cfg, task, inputs)
            if report['blocked']: raise ValueError(report['blocked'])
            freeze_budget(cfg, report['jobs'])
            atomic_json(source, inputs)
            atomic_json(OUT/cid/(stage+'_config.json'), cfg)
            result = measure(cfg, task, source, dry_run=False)
            result.update(stage=stage, call_id=cid, source_count=len(inputs), previously_attempted=False)
            receipts.append(result)
            atomic_json(receipt_path, receipts, overwrite=True)
        manifest.extend(receipts)
    result = {'created_at':timestamp(),'runs':manifest,'excluded_existing_sources':excluded,
              'authorization':'User requested all described recovery fixes and missing extractions, 2026-11-22',
              'routing':'Gemini Flash Batch only; no generation reruns; no retries of previously attempted extraction sources'}
    write(OUT/'additional_manifest.json', result)
    return {'runs':len(manifest),'requests':sum(r['source_count'] for r in manifest),
            'by_stage':dict(sum((collections.Counter({r['stage']:r['source_count']}) for r in manifest),collections.Counter()))}


def status():
    rows = []; total = collections.Counter(); pending = []
    for r in read_json(OUT/'additional_manifest.json')['runs']:
        s = open_run(r['run_dir'])
        try:
            counts = s.status()['counts']; total.update(counts)
            rows.append({'call_id':r['call_id'],'stage':r['stage'],'counts':counts,'terminal':completed(s)})
            for p in (s.run_dir/'batches').glob('*/intent.json'):
                if not (p.parent/'completed.json').exists(): pending.append(str(p.parent))
        finally: s.close()
    result = {'updated_at':timestamp(),'counts':total,'runs':rows,'pending_batches':pending,
              'terminal':all(r['terminal'] for r in rows)}
    write(OUT/'completion_status.json', result)
    return result


def tick(client, *, submit_new=True):
    for r in read_json(OUT/'additional_manifest.json')['runs']:
        result, done = batch_tick(r['run_dir'], client, allow_submit=submit_new)
        print(json.dumps({'call_id':r['call_id'],'stage':r['stage'],'status':result}),flush=True)
    return status()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['recover','prepare','status','preflight','tick','watch'])
    parser.add_argument('--live',action='store_true');parser.add_argument('--hours',type=float,default=48)
    args=parser.parse_args();OUT.mkdir(parents=True,exist_ok=True)
    if args.action=='status': print(json.dumps(status(),indent=2));return
    lock=(OUT/'coordinator.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if args.action=='recover': print(json.dumps(recover(),indent=2));return
    if args.action=='prepare': print(json.dumps(prepare(),indent=2));return
    if args.action=='preflight':
        checks=[]
        for r in read_json(OUT/'additional_manifest.json')['runs']:
            s=open_run(r['run_dir'])
            try: checks.append({'run_dir':r['run_dir'],**preflight(s,require_context=True)})
            finally:s.close()
        write(OUT/'preflight.json',checks)
        if not all(c['valid'] for c in checks): raise ValueError('Preflight failed')
        print(json.dumps({'runs_checked':len(checks),'valid':True}));return
    if not args.live: raise ValueError('Network actions require --live')
    if not (OUT/'pilot_gate.json').exists() or not read_json(OUT/'pilot_gate.json').get('passed'):
        raise ValueError('Inspect bounded human/AI scheduled P10 outputs before bulk completion submission')
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types
    load_dotenv(ROOT/'.env',override=False)
    client=genai.Client(http_options=types.HttpOptions(timeout=120000,retry_options=types.HttpRetryOptions(attempts=1)))
    try:
        end=time.monotonic()+args.hours*3600
        while True:
            result=tick(client)
            if result['terminal']:
                print(json.dumps(recover(),indent=2));break
            if args.action=='tick' or time.monotonic()>=end:break
            time.sleep(30)
    finally:client.close();lock.close()


if __name__=='__main__':main()
