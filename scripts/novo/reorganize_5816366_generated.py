"""One-time, explicitly requested cleanup. No network/provider actions.

Default is a preview. --apply moves the retained full trial, verifies all raw
JSON artifacts and accepted counts, then deletes enumerated superseded folders.
Only generated/ is cleaned; source/prepared data and analysis results are not.
"""
import argparse
import fcntl
import hashlib
import json
import shutil
import sqlite3
from contextlib import ExitStack
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from NOVO.cli import open_run, preflight

BASE = ROOT / 'data/NOVO-data/generated'
TRIAL = BASE / '5816366/full_nonpersona_v2'
GEN = 'novo_5816366_full_nonpersona_v2'
MEAS = ['novo_5816366_flash_batch_human_components_v2', 'novo_5816366_flash_batch_ai_components_v2']
EXPORT = BASE / 'exports/full_5816366_flash_batch_v2'
AUDIT = ROOT / 'results-NOVO/5816366/full_nonpersona_v2/audits/generated_storage_cleanup_2026-11-20'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')


def raw_hashes(directory):
    # Preserve all frozen inputs, responses and selected scientific outputs.
    return {str(p.relative_to(directory)): sha(p) for p in directory.rglob('*.json')
            if 'exports' not in p.relative_to(directory).parts and p.name != 'storage_migration.json'}


def main(apply=False):
    if TRIAL.exists():
        raise ValueError('Cleanup target already exists; do not rerun this destructive migration')
    retained = {GEN: TRIAL / 'runtime', **{name: TRIAL / 'measurements' / name for name in MEAS}}
    runs = sorted(p for p in BASE.iterdir() if p.is_dir() and (p / 'run_manifest.json').is_file())
    if not set(retained) <= {p.name for p in runs}:
        raise ValueError('A required retained run is missing')
    unknown = [p.name for p in BASE.iterdir() if p.is_dir() and p not in runs and p.name != 'exports']
    if unknown or any(p.is_symlink() for p in runs):
        raise ValueError(f'Unexpected generated directories/symlinks: {unknown}')
    delete = [p for p in runs if p.name not in retained]
    rows = {name: read(EXPORT / 'tables' / f'{name}.json') for name in ('proposals', 'reviews')}
    assert len(rows['proposals']) == 94 and len(rows['reviews']) == 411
    record_ids = {name: sorted(r['record_id'] for r in records) for name, records in rows.items()}
    report = {'retained_run_destinations': {k: str(v.relative_to(ROOT)) for k, v in retained.items()},
              'delete_runs': [p.name for p in delete],
              'delete_export_branches': [p.name for p in (BASE / 'exports').iterdir() if p.is_dir() and p != EXPORT],
              'accepted_counts': {k: len(v) for k, v in rows.items()}, 'network_actions': 0}
    if not apply:
        print(json.dumps(report, indent=2)); return
    AUDIT.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        for path in runs:
            lock = stack.enter_context((path / 'coordinator.lock').open('a+'))
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        before = {name: raw_hashes(BASE / name) for name in retained}
        export_hashes = {str(p.relative_to(EXPORT)): sha(p) for p in EXPORT.rglob('*') if p.is_file()}
        retired = []
        for p in delete:
            item = {'run_id': p.name, 'manifest_sha256': sha(p / 'run_manifest.json'),
                    'deleted_bytes': sum(f.stat().st_size for f in p.rglob('*') if f.is_file()),
                    'provider_batch_receipts': []}
            db = sqlite3.connect(f'file:{p}/runtime.sqlite?mode=ro', uri=True)
            item['status_counts'] = dict(db.execute('select status,count(*) from jobs group by status'))
            db.close()
            for created in (p / 'batches').glob('*/created.json'):
                item['provider_batch_receipts'].append({'created': read(created),
                    'local_import_complete': (created.parent / 'completed.json').exists()})
            retired.append(item)
        write(AUDIT / 'before_cleanup.json', {**report, 'retired_run_metadata': retired,
              'retained_raw_hashes': before, 'retained_export_hashes': export_hashes,
              'remote_note': 'Local cleanup does not cancel provider batches. Minimal old batch handles retained here for reconciliation; no old payloads copied.'})
        for name, destination in retained.items():
            destination.parent.mkdir(parents=True, exist_ok=True)
            (BASE / name).rename(destination)
        for p in list(EXPORT.iterdir()):
            p.rename(TRIAL / p.name)
        EXPORT.rmdir()
        for name, destination in retained.items():
            assert raw_hashes(destination) == before[name], f'Raw bytes changed for {name}'
            manifest = read(destination / 'run_manifest.json')
            write(destination / 'storage_migration.json', {
                'schema_version': 'novo_storage_migration_v1',
                'manifest_sha256': sha(destination / 'run_manifest.json'),
                'original_relative_path': str((BASE / name).relative_to(ROOT)),
                'new_relative_path': str(destination.relative_to(ROOT)),
                'code_compatibility': {'src/NOVO/cli.py': {
                    'from': manifest['implementation_hashes']['src/NOVO/cli.py'],
                    'to': sha(ROOT / 'src/NOVO/cli.py')}},
                'scope': 'Call-first path resolution only; frozen scientific artifacts and manifest unchanged'})
            store = open_run(name)
            assert store.run_dir == destination.resolve()
            for j in store.jobs('succeeded'):
                store.selected_outputs([j['job_id']])
            # Terminal generation predates later measurement-code revisions.
            # Preserve that original mismatch; do not reauthorize old execution.
            check = preflight(store) if name != GEN else {'valid': True, 'scope': 'terminal generation integrity only; no execution reauthorization'}
            store.close()
            if not check['valid']:
                raise ValueError(f'Relocated preflight failed, nothing deleted: {name}: {check["errors"]}')
        assert {str(p.relative_to(TRIAL)): sha(p) for p in TRIAL.rglob('*')
                if p.is_file() and str(p.relative_to(TRIAL)) in export_hashes} == export_hashes
        for name, expected in record_ids.items():
            assert sorted(r['record_id'] for r in read(TRIAL / 'tables' / f'{name}.json')) == expected
        # Deletion happens only after every retained run/export passed checks.
        for p in delete:
            assert p.parent.resolve() == BASE.resolve() and p.name.startswith('novo_5816366_')
            shutil.rmtree(p)
        shutil.rmtree(BASE / 'exports')
        report.update(completed=True, deleted_run_count=len(delete),
                      retained_raw_artifacts_unchanged=True, accepted_ids_unchanged=True,
                      current_measurement_preflights_passed=True,
                      terminal_generation_integrity_passed=True)
        write(AUDIT / 'cleanup_result.json', report)
        print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    main(parser.parse_args().apply)
