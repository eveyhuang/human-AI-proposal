"""Freeze and run the explicitly authorized available-persona P02 -> P05 cohort.

Uses the existing durable Gemini Batch runtime without changing its native-size
planner or any historical run. No API access occurs without watch --live.
"""
import argparse
import copy
from datetime import date
import fcntl
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from NOVO.artifacts import atomic_json, read_json, file_digest, digest, canonical_json
from NOVO.cli import (open_run, preflight, measure, _implementation_hashes,
                      _environment, _prompt_hashes)
from NOVO.config import load_config
from NOVO.job_store import JobStore, TERMINAL
from NOVO.proposal_generation import _packet, _request, _job, build_request
from NOVO.measurement_jobs import planning_report as measurement_plan
from NOVO.gemini_batch import submit, poll, payload

CARDS = ROOT / 'data/NOVO-data/persona/prepared_20261123_v3'
DEST = ROOT / 'data/NOVO-data/prepared/persona_batch_20261123_v2'
BULK = ROOT / 'data/NOVO-data/prepared/gemini_all_calls_20261120_v1'
PROTOCOL = {
    'version': 'available_team_publication_personas_20261123_v2',
    'authorization': 'User requested Gemini Batch P02 for 2034 available personas and Flash P05 for accepted generated proposals.',
    'proposal_count': 2034, 'excluded_missing_personas': 78, 'partial_teams_included': 79,
    'replicates': 1, 'generation_model': 'gemini-4-carbon', 'p05_model': 'gemini-3.8-flash',
    'profile_mode': 'Supplied source publication titles/abstracts; no synthesized expertise claims.',
    'publication_duplicates': 'User requested review of all 35 candidate cards before submission; 11 work pairs merged across 15 cards, 8 distinct/expanded publication pairs retained. Full original records and decisions preserved in v3 cards.',
    'identity_status': 'Supplied corpus mapping, not independently verified; collision flags retained.',
    'date_policy': 'Retain year precision; year must precede each call deadline year.',
    'matching': 'Original archive proposal slots retained; compare on the available-persona subset.',
    'reuse': 'Preserve observed proposal/team assignments and duplicate evidence flags; never replace missing personas.',
    'failure_policy': 'One attempt per job; failures retained; no replacement draws or synchronous fallback.',
    'measurement_policy': 'Current Flash P05 accept_all_returned_v1; provisional acceptance is not scientific validation.',
}


def save(path, data, mutable=False):
    atomic_json(path, data, overwrite=mutable)


def persona_input(profile, assignment, deadline):
    """Structural admission of supplied evidence, not a claim of expert checking."""
    if profile.get('schema_version') != 'novo_persona_evidence_draft_v1':
        raise ValueError('Unknown persona evidence schema')
    if profile['persona_id'] != assignment['persona_id'] or assignment['persona_missing']:
        raise ValueError('Missing or mismatched persona assignment')
    cutoff = date.fromisoformat(profile['knowledge_cutoff'])
    deadline = date.fromisoformat(deadline[:10])
    if cutoff >= deadline: raise ValueError('Persona cutoff must precede deadline')
    members = [{k: m[k] for k in ('member_key', 'role', 'usable_paper_count')} for m in profile['members']]
    member_ids = {m['member_key'] for m in members}
    if len(member_ids) != len(members): raise ValueError('Duplicate member IDs')
    papers = []
    for item in profile['publications']:
        year = item['publication_year']
        if type(year) is not int or not 1 <= year < deadline.year or year > cutoff.year:
            raise ValueError('Publication outside admitted year interval')
        if item.get('date_precision') != 'year': raise ValueError('Expected explicit year precision')
        for key in ('source_id', 'title', 'abstract'):
            if not isinstance(item.get(key), str) or not item[key].strip(): raise ValueError('Missing publication '+key)
        if not item['member_keys'] or set(item['member_keys']) - member_ids:
            raise ValueError('Publication/member mapping invalid')
        papers.append({k: copy.deepcopy(item[k]) for k in ('source_id', 'publication_year', 'date_precision', 'title', 'abstract', 'member_keys')})
    if not papers or len({p['source_id'] for p in papers}) != len(papers):
        raise ValueError('Missing or duplicate paper evidence')
    if len(papers) != assignment['usable_paper_count']: raise ValueError('Evidence count changed')
    return {'profile_kind': 'team_publication_evidence', 'knowledge_cutoff': str(cutoff),
            'evidence_status': 'Publication evidence supplied by the study corpus; author attribution is not independently verified. Infer only scientific experience supported by these texts. Missing member evidence does not prove lack of expertise.',
            'members': members, 'publications': papers}


def generation_jobs(cfg, call, assignments, profiles):
    packet, visible = _packet(call)
    available = [a for a in assignments if not a['persona_missing']]
    if len(assignments) != call['N_c']: raise ValueError('Native proposal count changed')
    if {a['slot_index'] for a in assignments} != set(range(1, call['N_c'] + 1)):
        raise ValueError('Original slots must be conserved')
    jobs = []
    for a in available:
        if str(a['call_id']) != str(call['call_id']): raise ValueError('Cross-call assignment')
        science = persona_input(profiles[a['persona_id']], a, call['deadline'])
        variables = {'CALL_PACKET': visible, 'BACKGROUND_PACKET_OR_EMPTY': '',
                     'OUTPUT_LANGUAGE': packet['language'],
                     'PROPOSAL_FORMAT_AND_LENGTH_RULES': {'sections': packet['required_sections'], 'length_limits': packet['length_limits']},
                     'SANITIZED_PERSONA_PROFILE': science}
        allowed = sorted(set(packet.get('allowed_source_ids', [])) | {p['source_id'] for p in science['publications']})
        request = _request(cfg, 'gemini-4-carbon', 'proposal', 'P02', variables,
                           expected_sections=packet['required_sections'], allowed_source_ids=allowed,
                           history_pending=False, memory_policy=copy.deepcopy(cfg['proposal_memory_policy']),
                           persona_evidence_hash=digest(science), persona_id=a['persona_id'],
                           matched_human_proposal_uid=a['proposal_uid'])
        job = _job(cfg, 'proposal', call['call_id'], 'G-persona', 'gemini-4-carbon', None, a['slot_index'], 1, request)
        job.update(native_size=call['N_c'], scheduled_set_size=len(available),
                   persona_id=a['persona_id'], matched_human_proposal_uid=a['proposal_uid'],
                   persona_coverage_status=a['coverage_status'], identity_collision_flag=a['identity_collision_flag'],
                   evidence_fingerprint=a['evidence_fingerprint'])
        jobs.append(job)
    return jobs


def budget(cfg, jobs):
    total = 0
    for job in jobs:
        r = job['request']; bound = r['input_token_bound'] + r['max_output_tokens']
        if bound > cfg['provider_readiness'][job['model']]['context_window_tokens']:
            raise ValueError('Context overflow')
        if len(canonical_json([payload(r, 'k' * 64)]).encode()) > 17_500_000:
            raise ValueError('Single request exceeds inline batch bound')
        total += bound
    cfg['runtime']['budget_policy'] = {'max_jobs': len(jobs), 'max_submissions': len(jobs),
                                     'token_budget': total, 'timeout_seconds': 604800}


def prepare():
    manifest_path = DEST / 'launch_manifest.json'
    if manifest_path.exists(): raise ValueError('Cohort is already frozen; use status/watch')
    origin = read_json(CARDS / 'manifest.json')
    read_json(origin['corpus']['path'], origin['corpus']['sha256'])
    for source in origin['source_files']: read_json(source['path'], source['sha256'])
    for path, expected in origin.get('profile_sha256', {}).items(): read_json(path, expected)
    read_json(origin['publication_decisions_path'], origin['publication_decisions_sha256'])
    read_json(CARDS / 'publication_merge_report.json', origin['publication_merge_report_sha256'])
    defaults = load_config(ROOT / 'configs/novo/defaults_v2.yaml')
    summaries = read_json(CARDS / 'summary.json')
    if summaries['totals']['persona_available'] != 2034: raise ValueError('Authorized cohort count changed')
    inventory = []
    for summary in summaries['calls']:
        cid = summary['call_id']; folder = DEST / cid
        old_bundle_path = (BULK / cid / 'source_bundle.json') if cid != '5816366' else ROOT / 'data/NOVO-data/prepared/pilot_5816366_prompt_revision/pilot_manifest.json'
        old_bundle = read_json(old_bundle_path)
        call = copy.deepcopy(next(c for c in old_bundle['calls'] if str(c['call_id']) == cid))
        call['deadline'] = summary['deadline']
        if call['N_c'] != summary['proposals']: raise ValueError('Original call N_c differs')
        # Keep the checked call packet and existing format. Make the memory anchor
        # section-neutral because the retained 5816366 packet uses two sections.
        call['call_packet']['length_limits']['memory_summary_serialization_rule'] = (
            'Return exactly one memory source quote: the first eight whitespace-separated words of the first scientific section, '
            'copied character-for-character, with its section_id. This is a document anchor, not scientific validation. '
            'Keep memory_summary.text at 150–250 words.')
        assignments_path = CARDS / 'calls' / cid / 'persona_assignments.draft.json'
        profiles_path = CARDS / 'calls' / cid / 'persona_profiles.draft.json'
        assignments, profiles = read_json(assignments_path), read_json(profiles_path)
        source = folder / 'source_bundle.json'; packet_path = folder / 'call_packet.json'
        save(source, {'calls': [call], 'assignments': assignments})
        save(packet_path, {cid: call['call_packet']})
        cfg = copy.deepcopy(defaults)
        cfg.update(run_id=f'novo_{cid}_persona_20261123_v2', analysis_version='persona_20261123_v2',
                   replicate_count=1, phase='development', enabled_proposal_conditions=['G-persona'],
                   enabled_review_conditions=[], source_manifest=str(source),
                   eligibility_policy=str(assignments_path), call_packet_manifest=str(packet_path),
                   persona_profiles=str(profiles_path), persona_assignments=str(assignments_path),
                   persona_execution_policy=PROTOCOL)
        cfg['runtime'] = {'max_attempts_per_job': 1, 'per_attempt_timeout_seconds': 900,
                          'ambiguous_outcome_policy': 'hold', 'provider_concurrency': {'google': 1}, 'budget_policy': None}
        jobs = generation_jobs(cfg, call, assignments, profiles); budget(cfg, jobs)
        save(folder / 'generation_config.json', cfg)
        source_hashes = {str(p.resolve()): file_digest(p) for p in (source, packet_path, assignments_path, profiles_path, Path(__file__))}
        frozen = {'schema_version': 'novo_run_v1', 'run_id': cfg['run_id'], 'config': cfg,
                  'source_hashes': source_hashes, 'bundle_hash': digest(read_json(source)),
                  'schedule_hash': digest(jobs), 'implementation_hashes': _implementation_hashes(ROOT),
                  'prompt_hashes': _prompt_hashes(cfg), 'blocked': [], 'environment': _environment(),
                  'scientific_status': 'development_provisional_persona_mapping'}
        run = ROOT / 'data/NOVO-data/generated' / cid / cfg['run_id'] / 'runtime'
        store = JobStore(run, manifest=frozen)
        try:
            with store.coordinator_lock(): store.add_jobs(jobs)
            check = preflight(store, require_context=True)
            if not check['valid']: raise ValueError(check['errors'])
        finally: store.close()
        measurement_cfg = copy.deepcopy(cfg)
        measurement_cfg.update(run_id=f'novo_{cid}_persona_p05_20261123_v2', storage_trial_id=cfg['run_id'])
        save(folder / 'p05_config_template.json', measurement_cfg)
        inventory.append({'call_id': cid, 'source_folder': str(folder), 'generation_run': str(run),
                          'native_proposals': call['N_c'], 'scheduled_proposals': len(jobs),
                          'missing_personas': summary['persona_missing'], 'partial_teams': summary['partial_team']})
        print(json.dumps({'prepared': cid, 'jobs': len(jobs)}), flush=True)
    if sum(e['scheduled_proposals'] for e in inventory) != 2034: raise ValueError('Cohort count mismatch')
    save(manifest_path, {'schema_version': 'novo_persona_batch_cohort_v1', 'protocol': PROTOCOL, 'calls': inventory,
                        'script_sha256': file_digest(Path(__file__)), 'defaults_sha256': file_digest(ROOT / 'configs/novo/defaults_v2.yaml'),
                        'cards_manifest_sha256': file_digest(CARDS / 'manifest.json')})


def tick(run, client):
    store = open_run(run)
    try:
        counts = store.status()['counts']
        if counts.get('needs_reconciliation'):
            return {'counts': counts, 'hold': 'uncertain_provider_outcome'}, False
        result = poll(store, client)
        counts = store.status()['counts']
        if counts.get('ready') and not counts.get('running'):
            check = preflight(store, require_context=True)
            if not check['valid']: raise ValueError(check['errors'])
            size, n = 2, 0
            for job in store.jobs('ready'):
                length = len(canonical_json(payload(build_request(job, {}), 'k' * 64)).encode()) + 1
                if size + length > 17_500_000: break
                size += length; n += 1
            if not n: raise ValueError('No request fits batch')
            result['submitted'] = submit(store, client, max_jobs=n)
        return {'counts': store.status()['counts'], 'submitted': result.get('submitted'),
                'batches': result.get('batches', [])}, all(j['status'] in TERMINAL for j in store.jobs())
    finally: store.close()


def prepare_p05(entry):
    folder = Path(entry['source_folder']); receipt = folder / 'p05_run.json'
    if receipt.exists(): return read_json(receipt)
    store = open_run(entry['generation_run'])
    try:
        jobs = store.jobs()
        if any(j['status'] not in TERMINAL for j in jobs): raise ValueError('Generation not terminal')
        outputs = store.selected_outputs(); records = []
        for job in jobs:
            if job['status'] != 'succeeded': continue
            o = outputs[job['job_id']]
            records.append({'record_id': job['job_id'], 'call_id': entry['call_id'], 'sections': o['sections'],
                            'title': o['title'], 'origin': 'ai', 'condition': 'G-persona', 'model': job['model'],
                            'slot_index': job['slot_index'], 'persona_id': job['persona_id'],
                            'matched_human_proposal_uid': job['matched_human_proposal_uid']})
        store.export()
        trial = store.run_dir.parent
        save(trial / 'tables/proposals.json', records)
        save(trial / 'tables/generation_yield.json', [{k: j.get(k) for k in ('job_id', 'slot_index', 'persona_id', 'status', 'last_error')} for j in jobs])
    finally: store.close()
    source = folder / 'p05_inputs.json'; save(source, records)
    if not records:
        result = {'empty': True, 'scheduled_jobs': 0}; save(receipt, result); return result
    cfg = read_json(folder / 'p05_config_template.json'); cfg['source_manifest'] = str(source)
    report = measurement_plan(cfg, 'extract-components', records)
    if report['blocked']: raise ValueError(report['blocked'])
    budget(cfg, report['jobs']); save(folder / 'p05_config.json', cfg)
    result = measure(cfg, 'extract-components', source, dry_run=False)
    save(receipt, result)
    return result


def status():
    manifest = read_json(DEST / 'launch_manifest.json'); totals = {'generation': {}, 'p05': {}}
    rows = []; submitted = {'generation': 0, 'p05': 0}; batches = {'generation': 0, 'p05': 0}
    for entry in manifest['calls']:
        row = {'call_id': entry['call_id']}
        runs = {'generation': entry['generation_run']}
        receipt = Path(entry['source_folder']) / 'p05_run.json'
        if receipt.exists() and not read_json(receipt).get('empty'): runs['p05'] = read_json(receipt)['run_dir']
        for stage, run in runs.items():
            store = open_run(run)
            try:
                counts = store.status()['counts']; row[stage] = counts
                for key, value in counts.items(): totals[stage][key] = totals[stage].get(key, 0) + value
                for created in store.run_dir.glob('batches/*/created.json'):
                    if read_json(created).get('name'):
                        batches[stage] += 1; submitted[stage] += len(read_json(created.parent / 'intent.json')['entries'])
            finally: store.close()
        rows.append(row)
    return {'totals': totals, 'provider_confirmed_requests': submitted, 'provider_batches': batches, 'calls': rows}


def watch(hours):
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types
    manifest = read_json(DEST / 'launch_manifest.json')
    if file_digest(Path(__file__)) != manifest['script_sha256']: raise ValueError('Cohort script changed')
    load_dotenv(ROOT / '.env', override=False)
    client = genai.Client(http_options=types.HttpOptions(timeout=120000, retry_options=types.HttpRetryOptions(attempts=1)))
    lock = (DEST / 'coordinator.lock').open('a'); fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    state = {'status': 'running', 'pid': os.getpid(), 'started_unix': time.time(), 'calls': {}}
    end = time.monotonic() + hours * 3600
    try:
        while time.monotonic() < end:
            all_done = True
            for entry in manifest['calls']:
                if (DEST / 'stop').exists(): state['status'] = 'stopped_at_call_boundary'; return
                row = state['calls'].setdefault(entry['call_id'], {})
                row['generation'], done = tick(entry['generation_run'], client)
                if done:
                    p05 = prepare_p05(entry)
                    if not p05.get('empty'):
                        row['p05'], measurement_done = tick(p05['run_dir'], client)
                        all_done &= measurement_done
                        if measurement_done:
                            store = open_run(p05['run_dir'])
                            try:
                                store.export()
                                save(Path(entry['generation_run']).parent / 'tables/p05_records.json', store.selected_outputs(), mutable=True)
                            finally: store.close()
                else: all_done = False
                state['updated_unix'] = time.time(); save(DEST / 'pipeline_state.json', state, mutable=True)
                print(json.dumps({'call_id': entry['call_id'], 'status': row}), flush=True)
            if all_done: state['status'] = 'terminal_with_recorded_failures'; break
            time.sleep(30)
        else: state['status'] = 'monitoring_window_ended_resumable'
    except BaseException as exc:
        state.update(status='stopped_requires_inspection', error_class=type(exc).__name__, error=str(exc)[:1500])
        raise
    finally:
        state['updated_unix'] = time.time(); save(DEST / 'pipeline_state.json', state, mutable=True)
        client.close(); lock.close()


if __name__ == '__main__':
    os.chdir(ROOT)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'status', 'watch'])
    parser.add_argument('--live', action='store_true')
    parser.add_argument('--hours', type=float, default=168)
    args = parser.parse_args()
    if args.action == 'prepare': prepare()
    elif args.action == 'status': print(json.dumps(status(), indent=2))
    elif not args.live: raise ValueError('Explicit --live required')
    else: watch(args.hours)
