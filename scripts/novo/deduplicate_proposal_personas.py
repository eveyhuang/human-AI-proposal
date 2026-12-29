"""Apply the reviewed publication-identity decisions to a new persona version."""
import copy
import csv
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[2]
OLD = ROOT / 'data/NOVO-data/persona/prepared_20261123_v2'
NEW = ROOT / 'data/NOVO-data/persona/prepared_20261123_v3'
DECISIONS = ROOT / 'configs/novo/persona_publication_dedup_20261123.json'


def read(path): return json.loads(path.read_text())
def save(path, data): path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def fingerprint(papers):
    content = [{k: v for k, v in p.items() if k not in ('member_keys', 'merged_source_ids')} for p in papers]
    return hashlib.sha256(json.dumps(content, ensure_ascii=False, sort_keys=True).encode()).hexdigest() if papers else None


def merge_card(profile, decisions):
    result = copy.deepcopy(profile); records = {p['source_id']: p for p in result['publications']}; changes = []
    for decision in decisions:
        ids = ['openalex:' + x for x in decision['ids']]
        if decision['action'] != 'merge' or not all(s in records for s in ids): continue
        keep = 'openalex:' + decision['keep']
        original = [copy.deepcopy(records[s]) for s in ids]
        canonical = copy.deepcopy(records[keep])
        canonical['member_keys'] = sorted({m for p in original for m in p['member_keys']})
        canonical['merged_source_ids'] = sorted(ids)
        for sid in ids: del records[sid]
        records[keep] = canonical
        changes.append({'kept_source_id': keep, 'merged_source_ids': ids, 'original_records': original,
                        'reason': decision['reason'], 'evidence_sources': decision['sources']})
    result['publications'] = sorted(records.values(), key=lambda p: p['source_id'])
    for member in result['members']:
        member['usable_paper_count'] = sum(member['member_key'] in p['member_keys'] for p in result['publications'])
    result['publication_deduplication'] = {'policy_version': 'reviewed_publication_identity_20261123_v1',
                                         'merged_record_count': sum(len(c['merged_source_ids']) - 1 for c in changes)}
    return result, changes


def main():
    if NEW.exists(): raise FileExistsError('Refusing to overwrite deduplicated cards')
    catalog = read(DECISIONS); audit = read(OLD / 'publication_deduplication_audit.json')
    actual_pairs = {tuple(sorted(g['source_ids'])) for g in audit['unique_candidate_groups']}
    reviewed_pairs = {tuple(sorted('openalex:' + x for x in d['ids'])) for d in catalog['decisions']}
    assert actual_pairs == reviewed_pairs and len(actual_pairs) == 19
    shutil.copytree(OLD, NEW)
    all_assignments, changes, paper_count = [], [], 0
    for folder in sorted((NEW / 'calls').iterdir()):
        profiles = read(folder / 'persona_profiles.draft.json')
        assignments = read(folder / 'persona_assignments.draft.json')
        linkage = read(folder / 'linkage_and_evidence_audit.json'); by_id = {a['persona_id']: a for a in linkage}
        for assignment in assignments:
            pid = assignment['persona_id']; before = profiles[pid]
            after, merges = merge_card(before, catalog['decisions'])
            profiles[pid] = after; paper_count += len(after['publications'])
            assert bool(before['publications']) == bool(after['publications'])
            assert [bool(m['usable_paper_count']) for m in before['members']] == [bool(m['usable_paper_count']) for m in after['members']]
            alias_map = {s: c['kept_source_id'] for c in merges for s in c['merged_source_ids']}
            assignment['usable_paper_count'] = len(after['publications'])
            assignment['evidence_fingerprint'] = fingerprint(after['publications'])
            row = by_id[pid]
            row.update(usable_paper_count=assignment['usable_paper_count'], evidence_fingerprint=assignment['evidence_fingerprint'])
            for member in row['members']:
                member['usable_source_ids'] = sorted({alias_map.get(s, s) for s in member['usable_source_ids']})
                member['title_only_source_ids'] = sorted({alias_map.get(s, s) for s in member['title_only_source_ids']})
            if merges:
                changes.append({'persona_id': pid, 'call_id': folder.name, 'before_count': len(before['publications']),
                                'after_count': len(after['publications']), 'merges': merges})
        save(folder / 'persona_profiles.draft.json', profiles)
        save(folder / 'persona_assignments.draft.json', assignments)
        save(folder / 'linkage_and_evidence_audit.json', linkage)
        all_assignments.extend(assignments)
    save(NEW / 'persona_assignments.draft.json', all_assignments)
    with (NEW / 'proposal_coverage.csv').open('w', newline='') as stream:
        w = csv.DictWriter(stream, fieldnames=list(all_assignments[0])); w.writeheader(); w.writerows(all_assignments)
    report = {'schema_version': 'novo_persona_duplicate_merge_v1', 'reviewed_cards': 35, 'reviewed_unique_pairs': 19,
              'merge_decisions': sum(d['action'] == 'merge' for d in catalog['decisions']),
              'retain_decisions': sum(d['action'] == 'retain' for d in catalog['decisions']),
              'modified_cards': len(changes), 'publication_instances_before': audit['summary']['publication_instances'],
              'publication_instances_after': paper_count,
              'removed_duplicate_instances': sum(c['before_count'] - c['after_count'] for c in changes),
              'coverage_changed': False, 'decisions': catalog['decisions'], 'changes': changes}
    save(NEW / 'publication_merge_report.json', report)
    manifest = read(OLD / 'manifest.json')
    manifest.update(schema_version='novo_persona_preparation_v2', parent_manifest=str(OLD / 'manifest.json'),
                    parent_manifest_sha256=sha(OLD / 'manifest.json'), deduplication_script_sha256=sha(Path(__file__)),
                    publication_decisions_path=str(DECISIONS), publication_decisions_sha256=sha(DECISIONS),
                    publication_merge_report_sha256=sha(NEW / 'publication_merge_report.json'))
    manifest['profile_sha256'] = {str(p.resolve()): sha(p) for p in NEW.glob('calls/*/persona_profiles.draft.json')}
    save(NEW / 'manifest.json', manifest)
    # Pre-merge audit and old-corpus comparisons are retained as historical evidence.
    summary = read(NEW / 'summary.json')
    summary['publication_deduplication'] = {k: v for k, v in report.items() if k not in ('changes', 'decisions')}
    save(NEW / 'summary.json', summary)
    (NEW / 'README.md').write_text(
        '# Reviewed persona cards — v3\n\n'
        'Current version for the authorized P02/P05 Batch run. All 35 affected v2 cards were reviewed across 19 distinct publication pairs. '
        f"Merged {report['removed_duplicate_instances']} duplicate publication instances in {report['modified_cards']} cards; "
        'retained substantive updates, distinct editions, book/chapter and secondary-review records, and a potentially expanded journal version. '
        'Every original merged record, ID, decision and supporting source is preserved in publication_merge_report.json. Scientific text is copied from one supplied canonical record, never synthesized.\n\n'
        'Coverage is unchanged: 2,112 proposals, 2,034 available personas (1,955 complete teams and 79 partial teams), and 78 missing. '
        'Date filters and original proposal slots are unchanged. Shared OpenAlex author IDs remain flagged; publication duplicate review is not author-identity verification.\n\n'
        'Each calls/<call_id>/ directory contains profiles, assignments, linkage audit and call summary. '
        'The inherited publication_deduplication_audit.json describes the pre-merge v2 candidates; publication_merge_report.json records their resolution. '
        'The inherited comparison_with_v1 files describe the earlier corpus change, not this duplicate merge.\n')
    print(json.dumps({k: v for k, v in report.items() if k not in ('changes', 'decisions')}, indent=2))


if __name__ == '__main__': main()
