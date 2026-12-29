"""One-time call-first results cleanup requested by the user; no API calls.

Retains current measurement audits, the existing full-call preliminary analysis,
and study/storage audit receipts. Deletes explicitly enumerated old experiments.
Preview is the default; --apply performs checked moves followed by deletion.
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'results-NOVO'
TRIAL = BASE / '5816366/full_nonpersona_v2'
MOVES = {
    'full_5816366_flash_batch_v2': 'analyses/flash_v2',
    'full_5816366_v1/in_progress': 'analyses/astra_interim',
    'full_5816366_v1/audits': 'audits/full_run_history',
    'audits/scale_readiness_2026-11-20': 'audits/scale_readiness_2026-11-20',
    'audits/generated_storage_cleanup_2026-11-20': 'audits/generated_storage_cleanup_2026-11-20',
}
DELETE = [
    'full_5816366_flash_batch_v1', 'full_5816366_gemini_v1', 'full_5816366_gemini_v2',
    'implementation_2026-11-19', 'implementation_2026-11-20',
    'pilot_5816366_2026-11-19', 'pilot_5816366_current', 'pilot_5816366_downstream_v1',
    'pilot_5816366_openai_opus_reviews', 'pilot_5816366_prompt_revision',
]


def hashes(directory):
    return {str(p.relative_to(directory)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in directory.rglob('*') if p.is_file()}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + '\n')


def main(apply=False):
    if TRIAL.exists():
        raise ValueError('Target exists; this one-time cleanup must not be rerun')
    expected = {p.split('/')[0] for p in MOVES} | set(DELETE)
    actual = {p.name for p in BASE.iterdir() if p.is_dir()}
    if actual != expected or any(p.is_symlink() for p in BASE.iterdir()):
        raise ValueError(f'Unexpected directories/symlinks; expected {expected}, found {actual}')
    for old in MOVES:
        if not (BASE / old).is_dir():
            raise ValueError('Missing retained folder: ' + old)
    plan = {'retained': MOVES, 'deleted_result_folders': DELETE,
            'call_id': '5816366', 'trial': 'full_nonpersona_v2',
            'preliminary_results': 'analyses/astra_interim',
            'current_measurement_results': 'analyses/flash_v2', 'network_calls': 0}
    if not apply:
        print(json.dumps(plan, indent=2)); return
    before = {old: hashes(BASE / old) for old in MOVES}
    retired = {old: {'files': len(hashes(BASE / old)),
                     'bytes': sum(p.stat().st_size for p in (BASE / old).rglob('*') if p.is_file())}
               for old in DELETE}
    audit = TRIAL / 'audits/results_storage_cleanup_2026-11-20'
    write(audit / 'before_cleanup.json', {**plan, 'retained_hashes': before, 'deleted_inventory': retired})
    for old, new in MOVES.items():
        target = TRIAL / new
        target.parent.mkdir(parents=True, exist_ok=True)
        (BASE / old).rename(target)
        assert hashes(target) == before[old], f'Content changed during move: {old}'
    # Empty former grouping directories are removed only after successful moves.
    (BASE / 'full_5816366_v1').rmdir()
    (BASE / 'audits').rmdir()
    for old in DELETE:
        path = BASE / old
        assert path.parent == BASE and path.name in DELETE and not path.is_symlink()
        shutil.rmtree(path)
    write(audit / 'cleanup_result.json', {**plan, 'complete': True,
          'deleted_directory_count': len(DELETE), 'retained_artifacts_unchanged': True,
          'retained_file_count': sum(len(v) for v in before.values())})
    print(json.dumps({'complete': True, 'deleted_directory_count': len(DELETE),
                      'retained_file_count': sum(len(v) for v in before.values())}))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apply', action='store_true')
    main(p.parse_args().apply)
