"""Resume one frozen NCEMS generation run: Batch plus standard sequential chains.

Requires explicit --live. Loads provider credentials locally without printing them.
No extraction or scientific analysis is dispatched by this generation-only driver.
"""
from pathlib import Path
import argparse
import json
import os
import shlex
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))
from NCEMS.runtime import open_run,run_standard,verify_frozen_artifacts
from NCEMS.batch import submit,poll,uses_batch
from NCEMS.exports import export_run
from NOVO.artifacts import atomic_json,read_json


def load_credentials():
    path=ROOT/'.env'
    if path.exists():
        for line in path.read_text().splitlines():
            if '=' not in line or line.lstrip().startswith('#'):continue
            key,value=line.split('=',1)
            parts=shlex.split(value,comments=True)
            if parts:os.environ.setdefault(key.strip().removeprefix('export '),parts[0])
    if not os.environ.get('GEMINI_API_KEY') and os.environ.get('GOOGLE_API_KEY'):
        os.environ['GEMINI_API_KEY']=os.environ['GOOGLE_API_KEY']
    missing=[k for k in ('OPENAI_API_KEY','ANTHROPIC_API_KEY','GEMINI_API_KEY') if not os.environ.get(k)]
    if missing:raise ValueError('Missing credentials: '+', '.join(missing))


def snapshot(store,event,**details):
    status=store.status()
    report={'event':event,'run_id':store.run_id,'counts':status['counts'],'attempts':status['attempts'],
            'panel_summary':status['panel_summary'],'usage':status['usage'],**details}
    atomic_json(store.run_dir/'generation_progress.json',report,overwrite=True)
    print(json.dumps(report),flush=True)
    return status


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',required=True)
    parser.add_argument('--live',action='store_true')
    parser.add_argument('--standard-chunk',type=int,default=6)
    args=parser.parse_args(argv)
    if not args.live:parser.error('Explicit --live is required')
    if args.standard_chunk<1:parser.error('standard-chunk must be positive')
    from NCEMS.paths import version_path
    run_path=version_path(ROOT/'data/NCEMS-data/generated',args.run)
    load_credentials()
    store=open_run(run_path)
    try:
        verify_frozen_artifacts(store)
        cfg=store.manifest['config']
        if any(j['task'] not in {'proposal','review'} for j in store.jobs()):
            raise ValueError('This driver accepts generation-only runs')
        deadline=time.monotonic()+cfg['runtime']['budget_policy']['wall_time_seconds']
        while time.monotonic()<deadline:
            status=store.status()
            if status['counts'].get('needs_reconciliation'):
                snapshot(store,'held_for_reconciliation');return 2
            poll(store,live=True)
            status=store.status()
            if status['counts'].get('needs_reconciliation'):
                snapshot(store,'held_for_reconciliation');return 2
            for provider in ('openai','anthropic','google'):
                pending=any(read_json(p)['provider']==provider and not (p.parent/'completed.json').exists()
                            for p in (store.run_dir/'batches').glob('*/reservation_intent.json'))
                if not pending and any(j['provider']==provider and uses_batch(cfg,j) for j in store.jobs('ready')):
                    receipt=submit(store,provider,max_jobs=cfg['runtime']['budget_policy']['max_jobs'],live=True)
                    snapshot(store,'batch_submitted',submission=receipt)
            for condition in ('G-sequential-different','R-focus-diverse'):
                if any(j['condition']==condition and j['status'] in {'ready','pending'} for j in store.jobs()):
                    run_standard(store,max_jobs=args.standard_chunk,live=True,condition=condition)
                    snapshot(store,'standard_chunk_finished',condition=condition)
            export_run(store)
            status=snapshot(store,'cycle_finished')
            if status['all_jobs_resolved']:return 0
            if status['counts'].get('needs_reconciliation'):return 2
            if not status['counts'].get('ready'):time.sleep(30)
        snapshot(store,'wall_time_bound_reached');return 3
    finally:store.close()


if __name__=='__main__':raise SystemExit(main())
