"""Offline recovery of failed proposal JSON; never dispatches provider work."""
from .artifacts import atomic_json, read_json, file_digest
from .generation_json import repair_proposal_json, VERSION
from .ai_models_interface import validate_response, ResponseValidationError
import json


def recover_proposal(store, job_id, *, apply=False):
    """Repair an explicit saved attempt, retaining the original failure lineage.

    Caller owns the coordinator lock and backs up the ledger before apply=True.
    This does not retry a request, replace a selected attempt, or unblock chains.
    """
    job = store.get_job(job_id)
    if job['task'] != 'proposal': raise ValueError('Proposal recovery only')
    attempt_row = store.connection.execute(
        'SELECT * FROM attempts WHERE job_id=? ORDER BY number DESC LIMIT 1', (job_id,)).fetchone()
    if attempt_row is None: raise ValueError('No returned proposal attempt')
    attempt = dict(attempt_row)
    if not attempt['response_path']: raise ValueError('No saved provider response')
    request_path = store.run_dir/attempt['request_path']
    response_path = store.run_dir/attempt['response_path']
    request = read_json(request_path, attempt['request_file_hash'])
    response = read_json(response_path, attempt['response_file_hash'])
    payload, audit = repair_proposal_json(response['raw_response'])
    if not isinstance(payload,dict): raise ValueError('Repaired response is not an object')
    payload['json_repair'] = audit
    error = None
    try: checked = validate_response(request, {**response, 'raw_response':json.dumps(payload,ensure_ascii=False)})
    except ResponseValidationError as exc: error = str(exc); checked = None
    row = {'job_id':job_id, 'call_id':job['call_id'], 'condition':job['condition'],
           'attempt_id':attempt['attempt_id'], 'response_path':str(response_path),
           'response_sha256':attempt['response_file_hash'], 'request_sha256':attempt['request_file_hash'],
           'repair_version':VERSION, 'json_repaired':audit['syntax_repaired'],
           'protected_text_preserved':audit['protected_text_preserved'],
           'status':'recovered' if checked is not None else 'json_repaired_schema_pending',
           'remaining_error':error, 'new_api_requests':0}
    directory = response_path.parent
    candidate_path = directory/'json_repaired.json'
    receipt_path = directory/'json_repair_receipt.json'
    if apply:
        prior = read_json(receipt_path) if receipt_path.exists() else None
        receipt = {**row, 'original_job_status':job['status'],
                   'original_job_error':job['last_error'], 'original_attempt_error':attempt['error_message'],
                   'repaired_output_path':str(candidate_path)}
        if prior:
            if any(prior[k] != row[k] for k in ('job_id','attempt_id','response_sha256','request_sha256','status')):
                raise ValueError('Recovery receipt disagrees with the saved attempt')
        else:
            if job['status'] != 'failed_terminal' or job['selected_attempt']:
                raise ValueError('Only a terminal failed attempt can be newly recovered')
        atomic_json(candidate_path,payload)
        if not prior: atomic_json(receipt_path,receipt)
        if checked is not None:
            store.succeed(attempt['attempt_id'],checked,response)
        elif not prior:
            with store.connection:
                store.connection.execute('UPDATE jobs SET last_error=? WHERE job_id=? AND status=?',
                    ('After local JSON repair: '+error,job_id,'failed_terminal'))
        if not prior:
            with store.connection:
                store.event('local_proposal_json_repair',job_id,attempt['attempt_id'],
                    repair_version=VERSION,remaining_error=error,receipt_path=str(receipt_path),new_api_requests=0)
        if file_digest(response_path) != attempt['response_file_hash'] or file_digest(request_path) != attempt['request_file_hash']:
            raise ValueError('Original request/response changed during local recovery')
        row['repaired_output_path'] = str(candidate_path)
        row['receipt_path'] = str(receipt_path)
    return row
