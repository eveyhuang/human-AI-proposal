"""Bounded replacements for six inspected, definitively unusable P03 outputs.

Uncertain requests are excluded. Original attempts and materialized prompts are
preserved; successful replacements are imported into the continuation ledger.
"""
import argparse
import copy
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import resume_p03_chains as continuation
from NOVO.artifacts import atomic_json, read_json, digest
from NOVO.cli import open_run, preflight, _implementation_hashes, _environment, _prompt_hashes
from NOVO.job_store import JobStore
from NOVO.runner import Runner, reservation_tokens
from NOVO.ai_models_interface import AIModelsInterface

OUT = continuation.OUT / 'failure_inspection_20261124_v1'
CALLS = {'5819817', '5825957', '5844906', '5857092', '5857095', '5844674'}


def prepare():
    path = OUT / 'replacement_manifest.json'
    if path.exists():
        return read_json(path)
    entries = []
    for row in read_json(OUT / 'initial_inventory.json'):
        if row['call_id'] not in CALLS:
            continue
        source = open_run(row['run_dir'])
        try:
            job = source.get_job(row['job_id'])
            attempt = source.get_attempt(row['attempt']['attempt_id'])
            if job['status'] != 'failed_terminal' or not attempt['response_path']:
                raise ValueError('Replacement requires a confirmed terminal response')
            request_path = source.run_dir / attempt['request_path']
            response_path = source.run_dir / attempt['response_path']
            request = read_json(request_path, attempt['request_file_hash'])
            response = read_json(response_path, attempt['response_file_hash'])
            if request.get('history_pending') or response['finish_reason'] not in {'completed', 'incomplete'}:
                raise ValueError('Unexpected saved request or response')
            cfg = copy.deepcopy(source.manifest['config'])
            cfg['run_id'] = f"novo_{row['call_id']}_p03_inspected_replacement_20261124_v1"
            bound = reservation_tokens(request)
            cfg['runtime']['budget_policy'] = dict(max_jobs=1, max_submissions=1, token_budget=bound, timeout_seconds=1800)
            cfg['recovery_policy'] = dict(authorization='User: do those inspections now and fix the problems',
                original_run=str(source.run_dir), original_job_id=job['job_id'],
                max_replacements=1, unchanged_prompt_history_and_settings=True,
                ambiguous_requests_excluded=True)
            frozen_job = json.loads(source.connection.execute('SELECT spec_json FROM jobs WHERE job_id=?', (job['job_id'],)).fetchone()[0])
            frozen_job.update(request=request, dependencies=[],
                frozen_history_dependencies=frozen_job['dependencies'],
                execution_mode='saved_materialized_request_replay')
            manifest = dict(schema_version='novo_run_v1', run_id=cfg['run_id'], config=cfg,
                schedule_hash=digest([frozen_job]),
                source_hashes={str(request_path): attempt['request_file_hash'], str(response_path): attempt['response_file_hash']},
                implementation_hashes=_implementation_hashes(continuation.ROOT), prompt_hashes=_prompt_hashes(cfg),
                environment=_environment(), blocked=[], scientific_status='development_replacement_draw')
            run = continuation.ROOT / 'data/NOVO-data/generated' / row['call_id'] / cfg['run_id'] / 'runtime'
            store = JobStore(run, manifest=manifest)
            try:
                with store.coordinator_lock():
                    store.add_jobs([frozen_job])
                check = preflight(store, require_context=True)
                if not check['valid']:
                    raise ValueError(check['errors'])
                assert store.get_job(job['job_id'])['request'] == request
            finally:
                store.close()
            entries.append(dict(call_id=row['call_id'], job_id=job['job_id'], slot=row['slot'],
                run_dir=str(run), source_run=str(source.run_dir), original_attempt_id=attempt['attempt_id'],
                original_error=row['error']))
        finally:
            source.close()
    if len(entries) != 6:
        raise ValueError('Expected exactly six confirmed failures')
    result = dict(runs=entries, max_new_requests=6, uncertain_replacements=0,
                  prompt_history_model_settings='identical to saved original', new_p05_requests=0)
    atomic_json(path, result)
    return result


def replace(entry):
    store = open_run(entry['run_dir'])
    try:
        check = preflight(store, require_context=True)
        if not check['valid']:
            raise ValueError(check['errors'])
        # Runner will never retry an already attempted terminal or uncertain job.
        runner = Runner(store, AIModelsInterface(live=True),
            request_builder=lambda job, selected: copy.deepcopy(job['request']),
            validator=continuation.validator, provider_concurrency={'google': 1},
            max_attempts=1, per_attempt_timeout_seconds=900)
        result = runner.run(**store.manifest['config']['runtime']['budget_policy'], job_ids=[entry['job_id']])
        store.export()
        if store.get_job(entry['job_id'])['status'] == 'succeeded':
            source = open_run(entry['source_run'])
            try:
                with source.coordinator_lock():
                    continuation.import_seed(source, entry['job_id'], store, entry['job_id'])
                    source.event('inspected_replacement_selected', entry['job_id'],
                        original_attempt_id=entry['original_attempt_id'], replacement_run=str(store.run_dir),
                        original_attempt_retained=True)
                    source.refresh_ready()
                    source.export()
                    original_entry = next(e for e in read_json(continuation.OUT / 'launch_manifest.json')['runs'] if e['call_id'] == entry['call_id'])
                    continuation.publish_call(original_entry, source)
            finally:
                source.close()
        return dict(call_id=entry['call_id'], status=store.get_job(entry['job_id'])['status'], result=result)
    finally:
        store.close()


def live():
    from dotenv import load_dotenv
    load_dotenv(continuation.ROOT / '.env', override=False)
    manifest = read_json(OUT / 'replacement_manifest.json')
    state = read_json(continuation.OUT / 'coordinator_state.json')
    if state['status'] == 'running':
        raise ValueError('Wait for continuation coordinator to drain before replacements')
    # Hold its lock throughout: replacement workers and continuation cannot overlap.
    import fcntl
    with (continuation.OUT / 'coordinator.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = {pool.submit(replace, e): e for e in manifest['runs']}
            results = []
            from concurrent.futures import as_completed
            for future in as_completed(futures):
                entry = futures[future]
                try:
                    result = future.result()
                except Exception as exc:
                    result = dict(call_id=entry['call_id'], error=str(exc), status='inspection_required')
                results.append(result)
                atomic_json(OUT / 'replacement_status.json', dict(results=results, updated_unix=time.time()), overwrite=True)
                print(json.dumps(result), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['prepare', 'live'])
    args = parser.parse_args()
    if args.action == 'prepare':
        print(json.dumps(prepare()))
    else:
        live()
