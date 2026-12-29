"""Reproduce local length, dossier-coverage and provider-failure diagnostics."""
import json
import sqlite3
import statistics
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'results-NOVO/5816366/full_nonpersona_v2/audits/scale_readiness_2026-11-20'


def read(path):
    return json.loads((ROOT / path).read_text())


def main():
    human = read('data/NOVO-data/prepared/full_5816366_flash_batch_v2/human_sources.json')
    ai = read('data/NOVO-data/generated/5816366/full_nonpersona_v2/tables/proposals.json')
    groups = defaultdict(list)
    for r in human:
        if r['entity_kind'] == 'proposal':
            groups[('human', 'human')].append(r)
    for r in ai:
        groups[(r['model'], r['condition'])].append(r)
    lengths = []
    for (model, condition), records in groups.items():
        words, chars = defaultdict(list), defaultdict(list)
        for r in records:
            sections = {s['section_id']: s['text'] for s in r['sections']}
            texts = {'title': sections.get('project_title', r.get('title', '')),
                     'brief': sections['proposal_brief'], 'body': sections['proposal_text']}
            texts['total'] = '\n\n'.join(texts.values())
            for k, t in texts.items():
                words[k].append(len(t.split()))
                chars[k].append(len(t))
        lengths.append({'model': model, 'condition': condition, 'n': len(records),
                        'mean_words': {k: statistics.mean(v) for k, v in words.items()},
                        'mean_characters': {k: statistics.mean(v) for k, v in chars.items()}})
    branch = 'data/NOVO-data/prepared/full_5816366_v1/in_progress/'
    components = read(branch + 'component_records.json')
    meta = {r['record_id']: r for r in read(branch + 'source_records.json')}
    abstracts = defaultdict(list)
    for rid, r in components.items():
        m = meta[rid]
        key = ('human', 'human') if m['origin'] == 'human' else (m['model'], m['condition'])
        abstracts[key].append(len(' '.join(s['text'] for s in r['scientific_abstract']['sentences']).split()))
    root = ROOT / 'data/NOVO-data/generated/5816366/full_nonpersona_v2/runtime'
    db = sqlite3.connect(f'file:{root}/runtime.sqlite?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    opus, failures, details, gemini = Counter(), Counter(), Counter(), []
    length_failures = []
    for a in db.execute('select a.*, j.spec_json from attempts a join jobs j using(job_id)'):
        j = json.loads(a['spec_json'])
        response = json.loads((root / a['response_path']).read_text()) if a['response_path'] else {}
        if j['model'] == 'claude-opus-5-5':
            opus[(j['condition'], a['status'], a['error_class'], response.get('finish_reason'))] += 1
            failures[(a['error_class'], a['error_message'])] += 1
            if response.get('finish_reason') == 'refusal':
                details[response.get('provider_envelope', {}).get('stop_details', {}).get('category')] += 1
            if a['error_class'] == 'TechnicalResponseError':
                text = response['raw_response'].strip().removeprefix('```json').removeprefix('```').removesuffix('```').strip()
                obj = json.loads(text)
                length_failures.append({'job_id': j['job_id'], 'attempt': a['number'],
                                        'condition': j['condition'], 'slot': j['slot_index'],
                                        'characters': {s['section_id']: len(s['text']) for s in obj['sections']}})
        if j['model'] == 'gemini-4-carbon' and j['condition'] == 'G-sequential-different' and j['slot_index'] == 7:
            gemini.append({'attempt': a['number'], 'usage': response.get('usage'),
                           'finish_reason': response.get('finish_reason'),
                           'error': a['error_message'], 'settings': j['request']['settings']})
    db.close()
    sources = read('data/NOVO-data/included-research_projects_investigator/2019_28_5816366.json')['proposals']
    fields = ['applicant_name', 'applicant_institution', 'applicant_research_summary', 'applicant_cv', 'co_applicants', 'literature_references']
    result = {
        'counting_policy': 'Whitespace-separated words; title + brief + body for all origins. Historical abstracts are Astra extractions, not current Flash.',
        'proposal_lengths': lengths,
        'historical_abstract_lengths': [{'model': k[0], 'condition': k[1], 'n': len(v), 'mean_words': statistics.mean(v), 'min_words': min(v), 'max_words': max(v)} for k, v in abstracts.items()],
        'author_field_coverage_out_of_28': {k: sum(p.get(k) not in (None, '', [], {}) for p in sources) for k in fields},
        'human_briefs_above_ai_500_character_limit': sum(len(p['proposal_brief']) > 500 for p in sources),
        'human_bodies_above_5000_characters': sum(len(p['proposal_text']) > 5000 for p in sources),
        'opus_attempts': [{'condition': k[0], 'status': k[1], 'error_class': k[2], 'finish_reason': k[3], 'n': n} for k, n in opus.items()],
        'opus_refusal_categories': dict(details),
        'opus_length_failures': length_failures,
        'gemini_sequential_slot7': gemini,
        'review_pair_counts': {},
    }
    panel_sizes = [len(p['reviews']) for p in sources]
    within = sum(n * (n - 1) // 2 for n in panel_sizes)
    total_reviews = sum(panel_sizes)
    pairs = total_reviews * (total_reviews - 1) // 2
    result['review_pair_counts'] = {'within_target': within, 'all_pairs': pairs, 'between_target': pairs - within}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'followup_evidence.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
