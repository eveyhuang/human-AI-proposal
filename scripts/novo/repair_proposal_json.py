"""Repair the 333 archived G-independent JSON failures locally, without API calls.

Default is a dry run. --apply selects schema-valid repaired attempts, refreshes
normal proposal tables, and writes inputs for P05 that have not been extracted.
"""
from pathlib import Path
import argparse
import collections
import datetime
import fcntl
import json
import sqlite3
import sys
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from NOVO.artifacts import read_json,atomic_json
from NOVO.job_store import JobStore
from NOVO.generation_recovery import recover_proposal
from run_gemini_all_calls import generation_sources
BASE=ROOT/'data/NOVO-data/prepared/gemini_all_calls_20261120_v1'
OUT=BASE/'proposal_json_recovery_20261123_v1'


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    OUT.mkdir(exist_ok=True)
    lock=(BASE/'coordinator.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    targets=collections.defaultdict(list)
    for row in read_json(BASE/'audits/20261123/independent_generation_failures.json')['records']:
        if row['error']=='Response is not one valid JSON object':targets[row['call_id']].append(row)
    rows=[];pending=[];accepted=collections.Counter();attempts_before=0;attempts_after=0
    for entry in read_json(BASE/'launch_manifest_q3.json')['calls']:
        cid=entry['call_id'];run=Path(entry['generation']['run_dir']);trial=run.parent
        if cid in targets:
            store=JobStore(run)
            try:
                with store.coordinator_lock():
                    before=store.connection.execute('SELECT COUNT(*) FROM attempts').fetchone()[0];attempts_before+=before
                    if args.apply:
                        backup=OUT/'ledger_backups'/cid/'runtime.sqlite';backup.parent.mkdir(parents=True,exist_ok=True)
                        if not backup.exists():
                            dest=sqlite3.connect(backup)
                            try:store.connection.backup(dest)
                            finally:dest.close()
                    for target in targets[cid]:
                        if not Path(target['response_path']).is_relative_to(run):raise ValueError('Unexpected archived run target')
                        rows.append(recover_proposal(store,target['job_id'],apply=args.apply))
                    if args.apply:store.export()
                    after=store.connection.execute('SELECT COUNT(*) FROM attempts').fetchone()[0];attempts_after+=after
                    if before!=after:raise ValueError('Local repair created an unexpected attempt')
            finally:store.close()
        if args.apply:
            proposals,reviews=generation_sources(entry)
            accepted.update({ 'proposals':len(proposals),'reviews':len(reviews) })
            accepted.update(p['condition'] for p in proposals)
            existing={r['record_id'] for r in read_json(trial/'tables/measurement_index_v3.json')['records'] if r['stage']=='ai_p05'}
            additional=[p for p in proposals if p['record_id'] not in existing]
            dest=trial/'tables/ai_p05_pending_after_json_recovery.json'
            atomic_json(dest,additional,overwrite=True)
            pending.extend({'call_id':cid,'record_id':p['record_id'],'input_path':str(dest)} for p in additional)
        if cid in targets:print(json.dumps({'call_id':cid,'checked':len(targets[cid])}),flush=True)
    summary={'updated_at':datetime.datetime.now(ZoneInfo('America/Chicago')).isoformat(timespec='seconds'),
             'applied':args.apply,'scope':'333 G-independent invalid-JSON outputs in the 56-call bulk run',
             'json_repaired':sum(r['json_repaired'] for r in rows),'protected_text_preserved':all(r['protected_text_preserved'] for r in rows),
             'counts':dict(collections.Counter(r['status'] for r in rows)),
             'remaining_validation_errors':dict(collections.Counter(r['remaining_error'] for r in rows if r['remaining_error'])),
             'new_api_requests':0,'attempts_before':attempts_before,'attempts_after':attempts_after,
             'accepted_generation_counts':dict(accepted),'ai_p05_pending':len(pending),
             'original_requests_responses_modified':False,'rows':rows,'pending_measurements':pending}
    atomic_json(OUT/('status.json' if args.apply else 'dry_run.json'),summary,overwrite=True)
    print(json.dumps({k:v for k,v in summary.items() if k not in ('rows','pending_measurements')},indent=2))

if __name__=='__main__':main()
