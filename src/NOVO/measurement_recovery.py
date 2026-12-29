"""Immutable-response recovery registry shared by scripts and notebooks."""
from pathlib import Path
import json
import sqlite3
from .artifacts import atomic_json, file_digest, read_json
from .measurement_validation import VERSION, validate_parts, usable_abstract


def recover_run(run, output, stage):
    run, output = Path(run), Path(output)
    db = sqlite3.connect(f'file:{run}/runtime.sqlite?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    rows = []
    try:
        for job in db.execute('SELECT * FROM jobs ORDER BY job_id'):
            spec = json.loads(job['spec_json'])
            attempts = list(db.execute('SELECT * FROM attempts WHERE job_id=? ORDER BY created_at', (job['job_id'],)))
            if len(attempts) > 1: raise ValueError('Multiple attempts require explicit selection; do not infer the best output')
            row = {'record_id': spec['target_id'], 'job_id': job['job_id'], 'call_id': spec['call_id'],
                   'stage': stage, 'original_status': job['status'], 'source_run': str(run), 'status': 'unavailable'}
            if not attempts or not attempts[0]['response_path']:
                rows.append(row); continue
            a = attempts[0]
            request = read_json(run/a['request_path'], a['request_file_hash'])
            response = read_json(run/a['response_path'], a['response_file_hash'])
            artifact = {'validation_version': VERSION, 'record_id': spec['target_id'], 'stage': stage,
                'provenance': {'request_path': str(run/a['request_path']), 'response_path': str(run/a['response_path']),
                    'request_sha256': a['request_file_hash'], 'response_sha256': a['response_file_hash'],
                    'original_status': job['status'], 'original_error': job['last_error'],
                    'operation': 'local_validation_and_unique_exact_offset_repair', 'paid_retry': False}}
            try:
                if response.get('finish_reason') != 'completed': raise ValueError('Provider response is not complete')
                raw = response['raw_response'].strip()
                if raw.startswith('```json\n') and raw.endswith('\n```'): raw = raw[8:-4].strip()
                parsed = json.loads(raw)
                checked = validate_parts(request, parsed)
                artifact['record'] = checked
                v = checked['verification']
                basic = v['structural_valid']
                if stage.endswith('p05'):
                    row.update(components_valid=basic, abstract_valid=v['abstract_valid'])
                    full = basic and v['abstract_valid']
                else:
                    row.update(basic_valid=basic, mapping_available=v['mapping_available'], mapping_valid=v['mapping_valid'])
                    full = basic and v['mapping_valid']
                row['status'] = ('fully_valid' if full else 'partially_valid') if basic else 'unusable'
                row['locator_repairs'] = len(checked['locator_repairs'])
            except (ValueError, TypeError, KeyError, AttributeError) as exc:
                artifact['error'] = str(exc)
                row['status'] = 'unusable'
                row['error'] = str(exc)
            path = output/stage/(job['job_id']+'.json')
            atomic_json(path, artifact, overwrite=True)
            row.update(artifact_path=str(path), artifact_sha256=file_digest(path))
            rows.append(row)
    finally: db.close()
    return rows


def load_measurements(trial, stage, *, representation=None, policy='current'):
    """Use the recovery registry, not historical failed/succeeded ledger counts.

    The current v3 registry retains all returned records as accepted-unverified;
    representation availability must be inspected separately. With validated_v2
    (or no v3 registry), P05 defaults to valid components and P10 to valid basic
    claims. In that historical mode, representation='abstract' or 'mapping'
    selects the corresponding validated subset.
    """
    trial = Path(trial)
    if policy not in {'current','validated_v2'}:raise ValueError('Unknown measurement loading policy')
    current=trial/'tables/measurement_index_v3.json'
    accept_all=policy=='current' and current.exists()
    index = read_json(current if accept_all else trial/'tables/measurement_index_v2.json')
    output = {}
    for row in index['records']:
        if row['stage'] != stage: continue
        if accept_all:
            if not row.get('accepted_for_analysis'):continue  # Only sources with no returned payload.
            artifact=read_json(row['artifact_path'],row['artifact_sha256'])
            if row['record_id'] in output:raise ValueError('Duplicate source extraction in registry')
            output[row['record_id']]=artifact['record']
            continue
        key = ('abstract_valid' if representation == 'abstract' else 'components_valid') if stage.endswith('p05') else ('mapping_valid' if representation == 'mapping' else 'basic_valid')
        if not row.get(key): continue
        artifact = read_json(row['artifact_path'], row['artifact_sha256'])
        if row['record_id'] in output: raise ValueError('Duplicate source extraction in registry')
        record = artifact['record']
        if representation == 'abstract' and not usable_abstract(record): raise ValueError('Invalid abstract in registry')
        output[row['record_id']] = record
    return output
