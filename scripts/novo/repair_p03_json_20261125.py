"""Two audited, local-only repairs of completed P03 responses; no API dispatch."""
import json
import re
import sqlite3
import fcntl

import resume_p03_chains as continuation
from NOVO.artifacts import read_json, atomic_json, file_digest

OUT = continuation.OUT / 'json_recovery_20261125_v1'
RULES = {
    'novo-d9726af25739560dfd904d1cc13c01dd': 'close_section_object',
    'novo-d6319ee5c8c03983ac444e6454a55ef5': 'remove_stray_null_check',
}
STRING = re.compile(r'"(?:[^"\\]|\\.)*"')


def repair(raw, rule):
    if rule == 'close_section_object':
        before, after = '\"],"completion_flags":', '\"}],"completion_flags":'
        if raw.count(before) != 1:
            raise ValueError('Expected one missing section-object boundary')
        position = raw.index(before)
    elif rule == 'remove_stray_null_check':
        matches = list(re.finditer(r',\s*"sections_check"\s*:\s*null(?=\])', raw))
        if len(matches) != 1:
            raise ValueError('Expected one stray null check')
        position, before, after = matches[0].start(), matches[0].group(), ''
    else:
        raise ValueError('Unknown repair rule')
    fixed = raw[:position] + after + raw[position + len(before):]
    # Compare every JSON string token byte-for-byte. The sole allowed removal
    # is the inspected metadata key, whose value is null, outside section text.
    removed = list(STRING.finditer(before)) if rule == 'remove_stray_null_check' else []
    original_tokens = [m.group() for m in STRING.finditer(raw)
                       if not (removed and position <= m.start() < position + len(before))]
    if original_tokens != STRING.findall(fixed):
        raise ValueError('A protected JSON string changed')
    obj = json.loads(fixed)
    return fixed, obj, dict(rule=rule, position=position, before=before, after=after,
                           protected_string_tokens_preserved=True, scientific_text_changed=False)


def main():
    rows = read_json(OUT / 'inventory.json')
    if {r['job_id'] for r in rows} != RULES.keys():
        raise ValueError('Unexpected repair scope')
    results = []
    with (continuation.OUT / 'coordinator.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for row in rows:
            entry = row['entry']; store = continuation.open_run(entry['run_dir'])
            try:
                with store.coordinator_lock():
                    attempt = store.get_attempt(row['attempt']['attempt_id'])
                    request = read_json(store.run_dir / attempt['request_path'], attempt['request_file_hash'])
                    response = read_json(store.run_dir / attempt['response_path'], attempt['response_file_hash'])
                    if response['finish_reason'] != 'completed':
                        raise ValueError('Only completed responses may be repaired')
                    fixed, obj, audit = repair(response['raw_response'], RULES[row['job_id']])
                    checked = continuation.validator(request, {**response, 'raw_response': fixed})
                    if checked['sections'] != obj['sections']:
                        raise ValueError('Validation altered section content')
                    audit.update(job_id=row['job_id'], attempt_id=attempt['attempt_id'],
                                 request_sha256=attempt['request_file_hash'], response_sha256=attempt['response_file_hash'],
                                 new_api_requests=0)
                    backup = OUT / 'ledger_backups' / f"{entry['call_id']}.sqlite"
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    if not backup.exists():
                        db = sqlite3.connect(backup)
                        try:
                            store.connection.backup(db)
                        finally:
                            db.close()
                    atomic_json(OUT / 'receipts' / f"{row['job_id']}.json", audit)
                    checked['inspection_json_repair_20261125'] = audit
                    store.succeed(attempt['attempt_id'], checked, response)
                    store.refresh_ready()
                    store.export()
                    continuation.publish_call(entry, store)
                    assert file_digest(store.run_dir / attempt['response_path']) == attempt['response_file_hash']
                    assert store.selected_outputs([row['job_id']])[row['job_id']]['sections'] == obj['sections']
                    results.append(dict(call_id=entry['call_id'], slot=row['slot'], job_id=row['job_id'],
                                        status=store.get_job(row['job_id'])['status'], audit=audit,
                                        remaining_slots=sum(j['status'] != 'succeeded' for j in store.jobs())))
            finally:
                store.close()
    status = continuation.status()
    result = dict(recovered=len(results), new_api_requests=0, coordinator_restarted=False,
                  total_accepted_p03=179 + status['new_jobs']['succeeded'], records=results)
    atomic_json(OUT / 'status.json', result, overwrite=True)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
