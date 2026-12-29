"""Freeze and submit Flash P05 for the accepted P03 outputs outside the 12-call run."""

import argparse
import fcntl
import json
from pathlib import Path

import complete_p03_p05_12calls as previous
import run_persona_batches as shared
from NOVO.artifacts import atomic_json, file_digest, read_json
from NOVO.cli import measure, open_run, preflight
from NOVO.gemini_batch import submit
from NOVO.measurement_acceptance import POLICY
from NOVO.measurement_jobs import planning_report
from NOVO.measurement_validation import VERSION


ROOT, BASE = previous.ROOT, previous.BASE
RUN_TAG = 'remaining_cohort_p03_p05_20261130_v1'
OUT = BASE / RUN_TAG
EXPECTED = 278


def prepare():
    manifest_path = OUT / 'launch_manifest.json'
    if manifest_path.exists():
        return read_json(manifest_path)
    continuation_root = BASE / 'p03_continuation_20261124_v1'
    if not read_json(continuation_root / 'generation_pause.json')['paused']:
        raise ValueError('P03 generation pause is required')
    analyzed = set(read_json(ROOT / 'configs/novo/novo_12calls_20261128_v1.json')['calls'])
    calls = read_json(BASE / 'launch_manifest_q3.json')['calls']
    continuation = {entry['call_id']: entry for entry in read_json(continuation_root / 'launch_manifest.json')['runs']}
    pending = []
    for call in calls:
        cid = call['call_id']
        if cid in analyzed:
            continue
        trial = Path(call['generation']['run_dir']).parent
        tables = trial / 'tables'
        measured = {row['record_id'] for row in read_json(tables / 'measurement_index_v3.json')['records']
                    if row['stage'] == 'ai_p05' and row.get('accepted_for_analysis')}
        records = [row for row in read_json(tables / 'proposals.json')
                   if row['condition'] == 'G-sequential-different' and row['record_id'] not in measured]
        if not records:
            continue
        unchecked = {row['record_id']: row for row in records}
        source_runs = [call['generation']['run_dir'], *call.get('prior_generation_runs', [])]
        if cid in continuation:
            source_runs.insert(0, continuation[cid]['run_dir'])
        for row in records:
            replacement = trial.parent / row['source_run_id'] / 'runtime'
            if (replacement / 'run_manifest.json').exists() and str(replacement) not in source_runs:
                source_runs.append(str(replacement))
        for run in source_runs:
            if not unchecked:
                break
            store = open_run(run)
            try:
                available = [job['job_id'] for job in store.jobs('succeeded') if job['job_id'] in unchecked]
                for uid, output in store.selected_outputs(available).items():
                    if unchecked[uid]['sections'] != output['sections']:
                        raise ValueError(f'Selected P03 output differs from export for {cid}')
                    del unchecked[uid]
            finally:
                store.close()
        if unchecked:
            raise ValueError(f'No selected generation artifact for {len(unchecked)} proposals in {cid}')
        pending.append((call, trial, records))

    ids = {row['record_id'] for _, _, records in pending for row in records}
    if len(ids) != EXPECTED or sum(len(records) for _, _, records in pending) != EXPECTED:
        raise ValueError(f'Expected {EXPECTED} unique, accepted, unmeasured P03 proposals')
    atomic_json(OUT / 'duplicate_check.json', previous.assert_unassigned(ids))

    runs = []
    for call, trial, records in pending:
        cid = call['call_id']
        folder = OUT / cid
        source = folder / 'p05_inputs.json'
        atomic_json(source, records)
        config = read_json(Path(call['source_folder']) / 'human_p05_config.json')
        config.update(run_id=f'novo_{cid}_{RUN_TAG}', source_manifest=str(source),
                      prompt_root=str(ROOT / 'prompts/novo/v10_measurement_parts'),
                      measurement_acceptance_policy=POLICY, measurement_validation_version=VERSION)
        config['runtime']['max_attempts_per_job'] = 1
        report = planning_report(config, 'extract-components', records)
        if report['blocked'] or len(report['jobs']) != len(records):
            raise ValueError(f'Blocked or missing P05 work for {cid}')
        if config['measurement_execution']['mode'] != 'google_batch':
            raise ValueError('Only Batch transport is permitted')
        for job in report['jobs']:
            if (job['task'], job['model'], job['request']['settings']['thinking_level']) != (
                'component_extraction', 'gemini-3.8-flash', 'medium'
            ):
                raise ValueError('Wrong task, measurement model, or thinking level')
        shared.budget(config, report['jobs'])
        atomic_json(folder / 'config.json', config)
        receipt = measure(config, 'extract-components', source, dry_run=False)
        store = open_run(receipt['run_dir'])
        try:
            checked = preflight(store, require_context=True)
            if not checked['valid'] or {j['target_id'] for j in store.jobs()} != {r['record_id'] for r in records}:
                raise ValueError(f'P05 preflight failed for {cid}: {checked["errors"]}')
        finally:
            store.close()
        runs.append({'call_id': cid, 'trial': str(trial), 'source_count': len(records),
                     'source_sha256': file_digest(source), **receipt})

    manifest = {'requests': EXPECTED, 'model': 'gemini-3.8-flash', 'thinking_level': 'medium',
                'execution_mode': 'google_batch', 'generation_requests': 0, 'runs': runs}
    atomic_json(manifest_path, manifest)
    return manifest


def submit_prepared():
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types

    manifest = read_json(OUT / 'launch_manifest.json')
    records = []
    with (OUT / 'submit.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        load_dotenv(ROOT / '.env', override=False)
        with genai.Client(http_options=types.HttpOptions(timeout=120000,
                          retry_options=types.HttpRetryOptions(attempts=1))) as client:
            for entry in manifest['runs']:
                store = open_run(entry['run_dir'])
                try:
                    created = list(store.run_dir.glob('batches/*/created.json'))
                    for job in store.jobs():
                        if job['task'] != 'component_extraction' or job['model'] != manifest['model']:
                            raise ValueError('Unexpected job in frozen P05 run')
                    if created:
                        if len(created) != 1 or not read_json(created[0]).get('name'):
                            raise ValueError('Unexpected provider batch records')
                        batch = read_json(created[0])
                        result = {'provider_name': batch['name'], 'batch_id': created[0].parent.name,
                                  'submitted': len(read_json(created[0].parent / 'intent.json')['entries'])}
                    else:
                        checked = preflight(store, require_context=True)
                        if not checked['valid']:
                            raise ValueError(checked['errors'])
                        result = submit(store, client, max_jobs=entry['source_count'])
                    if result['submitted'] != entry['source_count']:
                        raise ValueError('Provider receipt count differs from frozen count')
                    records.append({'call_id': entry['call_id'], **result})
                    atomic_json(OUT / 'submission_receipts.json', records, overwrite=True)
                    print(json.dumps(records[-1]), flush=True)
                finally:
                    store.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['prepare', 'submit'])
    args = parser.parse_args()
    if args.action == 'prepare':
        manifest = prepare()
        print(json.dumps({'runs': len(manifest['runs']), 'requests': manifest['requests']}))
    else:
        submit_prepared()
