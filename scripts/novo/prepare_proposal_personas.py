"""Prepare call-grouped proposal persona evidence offline; never approve or dispatch P02.

One slot per archived proposal, with lead and co-applicant evidence kept distinct.
Year precision is preserved: only years strictly before the deadline year qualify.
No application prose, current author metrics, or generated expertise enters profiles.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
POLICY = {
    'version': 'proposal_team_evidence_v1',
    'unit': 'one draft persona per archived proposal; lead plus listed co-applicants',
    'member_parsing': 'lead applicant_name; split co_applicants on semicolons, name before first comma',
    'date_rule': 'publication_year < call_deadline.year; same-year papers unresolved and excluded',
    'usable_paper': 'matched author ID, work ID, nonblank title and abstract, admissible year',
    'available_persona': 'at least one usable paper from at least one team member',
    'partial_team': 'available persona with at least one member without usable papers',
    'title_only_sensitivity': 'count dated titled papers even when abstract is missing',
    'identity': 'corpus name joins are not verified identity; shared OpenAlex IDs flagged, not silently resolved',
    'selection': 'retain all qualifying supplied papers; deduplicate work IDs within each team',
    'excluded_inputs': ['research_summary', 'author_topics', 'h_index', 'works_count',
                        'cited_by_count', 'last_known_institution', 'proposal text/title', 'reviews', 'outcomes'],
    'scientific_profile': 'publication evidence only; no AI synthesis or inferred methods/resources',
    'runtime_ready': False,
}


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def members(proposal):
    names = [(str(proposal.get('applicant_name') or '').strip(), 'lead')]
    names.extend((part.split(',', 1)[0].strip(), 'co_applicant')
                 for part in (proposal.get('co_applicants') or '').split(';') if part.strip())
    seen, result = set(), []
    for name, role in names:
        if name in seen:
            continue
        seen.add(name)
        result.append({'member_key': f'member_{len(result) + 1}', 'name': name, 'role': role})
    return result


def identity_collisions(corpus):
    ids = defaultdict(list)
    for name, entry in corpus.items():
        if entry.get('openalex_id'):
            ids[entry['openalex_id']].append(name)
    return {key: sorted(names) for key, names in ids.items() if len(names) > 1}


def build_proposal(call, proposal, slot, corpus, collisions):
    cid, pid = str(call['call_id']), str(proposal['_id'])
    try:
        deadline = date.fromisoformat(str(call.get('call_deadline', ''))[:10])
    except ValueError:
        deadline = None
    profile_id = f'novo:persona:team:{cid}:{pid}'
    audits, papers, title_only_ids, source_conflicts = [], {}, set(), []
    for member in members(proposal):
        name = member['name']
        entry = corpus.get(name, {})
        audit = {**member, 'corpus_found': name in corpus,
                 'openalex_author_id': entry.get('openalex_id'),
                 'openalex_matched_name': entry.get('openalex_matched_name'),
                 'shared_author_id_names': collisions.get(entry.get('openalex_id'), []),
                 'usable_source_ids': [], 'title_only_source_ids': [], 'excluded_papers': []}
        for article in entry.get('articles', []):
            year, work = article.get('publication_year'), article.get('openalex_id')
            reasons = []
            if not entry.get('openalex_id'): reasons.append('missing_author_id')
            if not work: reasons.append('missing_work_id')
            if not nonblank(article.get('title')): reasons.append('missing_title')
            if deadline is None: reasons.append('missing_call_deadline')
            elif type(year) is not int or not 1 <= year <= 9999: reasons.append('missing_or_invalid_year')
            elif year > deadline.year: reasons.append('after_call_year')
            elif year == deadline.year: reasons.append('same_year_date_unresolved')
            sid = f'openalex:{work}' if work else None
            if not reasons:
                title_only_ids.add(sid)
                audit['title_only_source_ids'].append(sid)
            if not nonblank(article.get('abstract')): reasons.append('missing_abstract')
            if reasons:
                audit['excluded_papers'].append({'source_id': sid, 'publication_year': year, 'reasons': reasons})
                continue
            audit['usable_source_ids'].append(sid)
            evidence = {'source_id': sid, 'publication_year': year, 'date_precision': 'year',
                        'publication_date_lower_bound': f'{year:04d}-01-01',
                        'publication_date_upper_bound': f'{year:04d}-12-31',
                        'title': article['title'], 'abstract': article['abstract']}
            if sid not in papers:
                papers[sid] = {**evidence, 'member_keys': [member['member_key']]}
            else:
                if any(papers[sid][k] != v for k, v in evidence.items()):
                    source_conflicts.append(sid)
                if member['member_key'] not in papers[sid]['member_keys']:
                    papers[sid]['member_keys'].append(member['member_key'])
        audit['usable_source_ids'] = sorted(set(audit['usable_source_ids']))
        audit['title_only_source_ids'] = sorted(set(audit['title_only_source_ids']))
        audits.append(audit)
    covered = sum(bool(m['usable_source_ids']) for m in audits)
    status = 'missing' if not papers else ('complete_team_evidence' if covered == len(audits) else 'partial_team_evidence')
    # Content identity deliberately excludes per-proposal persona IDs and assignment linkage.
    # Equal hashes reveal repeated scientific evidence; unique IDs never imply unique expertise.
    evidence = sorted(papers.values(), key=lambda p: p['source_id'])
    fingerprint = digest([{k: v for k, v in p.items() if k != 'member_keys'} for p in evidence]) if evidence else None
    reasons = sorted({reason for m in audits for p in m['excluded_papers'] for reason in p['reasons']})
    if any(not m['corpus_found'] for m in audits): reasons.append('member_missing_from_corpus')
    if any(not corpus.get(m['name'], {}).get('articles') for m in audits): reasons.append('member_has_no_articles')
    assignment = {'call_id': cid, 'task': 'proposal', 'proposal_uid': f'novo:proposal:{pid}',
                  'source_proposal_id': pid, 'slot_index': slot, 'persona_id': profile_id,
                  'coverage_status': status, 'persona_missing': not bool(papers),
                  'team_member_count': len(audits), 'covered_member_count': covered,
                  'lead_missing': not bool(audits[0]['usable_source_ids']),
                  'title_only_persona_missing': not bool(title_only_ids),
                  'usable_paper_count': len(papers),
                  'identity_collision_flag': any(m['shared_author_id_names'] for m in audits),
                  'source_metadata_conflict': bool(source_conflicts),
                  'evidence_fingerprint': fingerprint, 'runtime_ready': False}
    profile = {'schema_version': 'novo_persona_evidence_draft_v1', 'persona_id': profile_id,
               'checked': False, 'profile_kind': 'proposal_team_publication_evidence',
               'knowledge_cutoff': f'{deadline.year - 1:04d}-12-31' if deadline else None,
               'date_policy': 'Year-bounded evidence; bounds are not exact publication dates.',
               'members': [{'member_key': m['member_key'], 'role': m['role'],
                            'usable_paper_count': len(m['usable_source_ids'])} for m in audits],
               'publications': evidence,
               'preparation_status': status,
               'scientific_synthesis_status': 'not_synthesized; original titles and abstracts retained',
               'remaining_checks': ['author_identity', 'source_supported_expertise', 'runtime_profile_schema']}
    linkage = {**assignment, 'call_deadline': call.get('call_deadline'), 'members': audits,
               'evidence_issue_categories': sorted(set(reasons)),
               'conflicting_source_ids': sorted(set(source_conflicts))}
    return assignment, profile, linkage


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def write_csv(path, rows):
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def prepare(corpus_path, source_root, output):
    corpus_path, source_root, output = map(Path, (corpus_path, source_root, output))
    if output.exists():
        raise FileExistsError(f'Use a new output version; refusing to overwrite {output}')
    corpus = json.loads(corpus_path.read_text())
    collisions = identity_collisions(corpus)
    call_results, all_assignments, snapshots, seen_calls, seen_proposals = [], [], [], set(), set()
    for path in sorted(source_root.glob('*.json')):
        raw = path.read_bytes()
        doc = json.loads(raw)
        call, proposals = doc['call'], doc['proposals']
        cid = str(call['call_id'])
        if cid in seen_calls: raise ValueError(f'Duplicate call {cid}')
        seen_calls.add(cid)
        assignments, profiles, linkage = [], {}, []
        for slot, proposal in enumerate(proposals, 1):
            pid = str(proposal['_id'])
            if pid in seen_proposals: raise ValueError(f'Duplicate proposal {pid}')
            seen_proposals.add(pid)
            assignment, profile, audit = build_proposal(call, proposal, slot, corpus, collisions)
            assignments.append(assignment); profiles[profile['persona_id']] = profile; linkage.append(audit)
        counts = Counter(a['coverage_status'] for a in assignments)
        fingerprints = Counter(a['evidence_fingerprint'] for a in assignments if a['evidence_fingerprint'])
        summary = {'call_id': cid, 'call_name': call.get('call_name'), 'deadline': call.get('call_deadline'),
                   'proposals': len(assignments), 'persona_available': len(assignments) - counts['missing'],
                   'persona_missing': counts['missing'], 'partial_team': counts['partial_team_evidence'],
                   'complete_team': counts['complete_team_evidence'],
                   'lead_missing': sum(a['lead_missing'] for a in assignments),
                   'missing_if_titles_allowed': sum(a['title_only_persona_missing'] for a in assignments),
                   'identity_flagged_proposals': sum(a['identity_collision_flag'] for a in assignments),
                   'source_conflict_proposals': sum(a['source_metadata_conflict'] for a in assignments),
                   'repeated_evidence_extra_slots': sum(n - 1 for n in fingerprints.values() if n > 1),
                   'runtime_ready': 0}
        call_results.append((cid, summary, assignments, profiles, linkage))
        all_assignments.extend(assignments)
        snapshots.append({'path': str(path.resolve()), 'sha256': hashlib.sha256(raw).hexdigest(),
                          'call_id': cid, 'proposals': len(proposals)})
    if not call_results: raise ValueError('No input calls')
    call_results.sort(key=lambda r: r[0])
    output.mkdir(parents=True)
    for cid, summary, assignments, profiles, linkage in call_results:
        folder = output / 'calls' / cid; folder.mkdir(parents=True)
        for filename, value in [('persona_profiles.draft.json', profiles),
                                ('persona_assignments.draft.json', assignments),
                                ('linkage_and_evidence_audit.json', linkage), ('summary.json', summary)]:
            write_json(folder / filename, value)
    summaries = [r[1] for r in call_results]
    total_keys = [k for k in summaries[0] if k not in ('call_id', 'call_name', 'deadline')]
    totals = {key: sum(s[key] for s in summaries) for key in total_keys}
    totals.update(calls=len(summaries), corpus_authors=len(corpus),
                  calls_with_zero_missing=sum(s['persona_missing'] == 0 for s in summaries),
                  calls_with_complete_team_coverage=sum(s['complete_team'] == s['proposals'] for s in summaries),
                  shared_openalex_author_ids=len(collisions))
    write_json(output / 'summary.json', {'totals': totals, 'calls': summaries, 'policy': POLICY})
    write_csv(output / 'call_summary.csv', summaries)
    write_csv(output / 'proposal_coverage.csv', all_assignments)
    write_json(output / 'persona_assignments.draft.json', all_assignments)
    write_json(output / 'author_identity_collisions.json', collisions)
    write_json(output / 'manifest.json', {'schema_version': 'novo_persona_preparation_v1', 'policy': POLICY,
               'corpus': {'path': str(corpus_path.resolve()), 'sha256': file_hash(corpus_path)},
               'source_files': snapshots, 'script_sha256': file_hash(Path(__file__)),
               'totals': totals, 'api_calls': 0, 'generation_configs_modified': False})
    lines = ['# Proposal persona preparation', '',
             'One draft publication-evidence profile per proposal, grouped by call. No API calls or scientific persona synthesis.', '',
             'Available means at least one team member has a paper with an ID, title and abstract published in a year strictly before the call deadline year. Missing means no such team evidence. Partial means evidence exists but not for every listed member. Title-only and lead-only counts are separate sensitivities.', '',
             'These are evidence-coverage counts, not counts of checked or runtime-ready personas. Profiles retain year precision and are checked=false. Identity collisions are flags, not proven errors. All profiles still require identity/content checks and conversion to the runtime schema. No current-author metrics, application summaries, titles, reviews or outcomes enter profile text.', '',
             'The assigned slot follows archive proposal order. Identical evidence fingerprints remain explicit; proposal-specific IDs do not establish distinct expertise or bypass the runtime no-recycling policy. Do not point a live P02 configuration at these draft files.', '',
             'Each calls/<call_id>/ folder contains draft profiles, assignments, linkage/evidence audit and summary. call_summary.csv contains every call; proposal_coverage.csv identifies missing/partial proposal slots. The manifest hashes the corpus, source calls and preparation script.', '',
             f"Totals: {totals['proposals']} proposals; {totals['persona_available']} with evidence; {totals['persona_missing']} missing; {totals['partial_team']} partial teams; {totals['complete_team']} complete teams.", '',
             '| Call | Proposals | Missing | Partial team | Complete team | Missing with titles allowed |',
             '|---|---:|---:|---:|---:|---:|']
    lines.extend(f"| {s['call_id']} | {s['proposals']} | {s['persona_missing']} | {s['partial_team']} | {s['complete_team']} | {s['missing_if_titles_allowed']} |" for s in summaries)
    (output / 'README.md').write_text('\n'.join(lines) + '\n')
    return totals


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--corpus', type=Path, default=ROOT / 'data/NOVO-data/persona/novo_author_corpus.json')
    parser.add_argument('--source-root', type=Path, default=ROOT / 'data/NOVO-data/included-research_projects_investigator')
    parser.add_argument('--output', type=Path, default=ROOT / 'data/NOVO-data/persona/prepared_20261123_v1')
    args = parser.parse_args()
    print(json.dumps(prepare(args.corpus, args.source_root, args.output), indent=2))
