"""Read-only census of the paused P03 cohort and cross-condition review targets."""
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import resume_p03_chains as continuation
from NOVO.artifacts import read_json, atomic_json, file_digest

OUT = continuation.BASE / 'p03_paused_snapshot_20261125_v1'


def snapshot():
    manifest = read_json(continuation.BASE / 'launch_manifest_q3.json')
    persona_manifest = continuation.ROOT / 'data/NOVO-data/prepared/persona_batch_20261123_v2/launch_manifest.json'
    personas = {x['call_id']: x for x in read_json(persona_manifest)['calls']}
    rows, cohort, hashes = [], [], {}
    totals = Counter()
    for entry in manifest['calls']:
        cid = entry['call_id']
        tables = Path(entry['generation']['run_dir']).parent / 'tables'
        prop_path, review_path = tables / 'proposals.json', tables / 'reviews.json'
        human_path = Path(entry['source_folder']) / 'human_sources.json'
        index_path = tables / 'measurement_index_v3.json'
        persona_path = Path(personas[cid]['generation_run']).parent / 'tables/proposals.json'
        props, reviews, human = map(read_json, (prop_path, review_path, human_path))
        index, p2 = read_json(index_path)['records'], read_json(persona_path)
        for path in (prop_path, review_path, human_path, index_path, persona_path):
            hashes[str(path.resolve())] = file_digest(path)
        humanprops = [v for v in human if v['entity_kind'] == 'proposal']
        humanreviews = [v for v in human if v['entity_kind'] == 'review']
        humanids = {v['proposal_uid'] for v in humanprops}
        p1 = [v for v in props if v['condition'] == 'G-independent']
        p3 = [v for v in props if v['condition'] == 'G-sequential-different']
        assert all(v['condition'] == 'G-persona' for v in p2)
        aiids = {v['record_id'] for v in props + p2}
        assert not aiids & humanids
        assert all(v['proposal_uid'] in humanids for v in reviews + humanreviews)
        assert len(aiids) == len(props) + len(p2)
        slots = sorted(v['slot_index'] for v in p3)
        assert slots == list(range(1, len(p3) + 1)), (cid, slots)
        measured = {v['record_id'] for v in index if v['stage'] == 'ai_p05'}
        stages, rv = Counter(v['stage'] for v in index), Counter(v['condition'] for v in reviews)
        human_count = Counter(v['proposal_uid'] for v in humanreviews)
        panelstats = {}
        for condition in ('R-independent', 'R-focus-diverse'):
            count = Counter(v['proposal_uid'] for v in reviews if v['condition'] == condition)
            panelstats[condition] = {
                'human_proposals_with_any_review': sum(count[pid] > 0 for pid in humanids),
                'human_proposals_with_complete_panel': sum(count[pid] == human_count[pid] for pid in humanids),
            }
        config = read_json(Path(entry['source_folder']) / 'human_p05_config.json')
        call = read_json(continuation.ROOT / config['source_files'][0])['call']
        row = dict(call_id=cid, call_name=call['call_name'], human_proposals=len(humanprops),
            p03_accepted=len(p3), p03_scheduled=entry['native_proposals'],
            p03_chain_complete=len(p3) == entry['native_proposals'], p01_accepted=len(p1),
            p02_accepted=len(p2), p02_scheduled=personas[cid]['scheduled_proposals'],
            p02_missing_personas=personas[cid]['missing_personas'],
            p03_p05_accepted=sum(v['record_id'] in measured for v in p3),
            human_reviews=len(humanreviews), p08_accepted=rv['R-independent'],
            p13_accepted=rv['R-focus-diverse'], reviews_targeting_ai_proposals=0,
            panel_coverage=panelstats, p10_human=stages['human_p10'], p10_ai=stages['ai_p10'])
        rows.append(row)
        for proposal in p3:
            cohort.append({k: proposal[k] for k in ('call_id', 'record_id', 'condition', 'slot_index', 'source_run_id')}
                          | {'proposal_table': str(prop_path), 'p03_chain_complete': row['p03_chain_complete']})
        for key in ('human_proposals', 'p03_accepted', 'p03_scheduled', 'p01_accepted', 'p02_accepted',
                    'p02_scheduled', 'p02_missing_personas', 'p03_p05_accepted', 'human_reviews',
                    'p08_accepted', 'p13_accepted', 'reviews_targeting_ai_proposals', 'p10_human', 'p10_ai'):
            totals[key] += row[key]
    assert totals['p03_accepted'] == 729
    summary = dict(checked_at=datetime.now(ZoneInfo('America/Chicago')).isoformat(),
        generation_paused=True, new_api_requests=0, bulk_call_count=len(rows),
        calls_with_p03=sum(x['p03_accepted'] > 0 for x in rows),
        complete_p03_chains=sum(x['p03_chain_complete'] for x in rows), totals=dict(totals),
        p03_calls_totals={k: sum(x[k] for x in rows if x['p03_accepted']) for k in totals},
        p03_complete_chain_totals={k: sum(x[k] for x in rows if x['p03_chain_complete']) for k in totals},
        calls_without_p03=[x for x in rows if not x['p03_accepted']],
        p01_full_native_calls=sum(x['p01_accepted'] == x['human_proposals'] for x in rows),
        p02_all_scheduled_accepted_calls=sum(x['p02_accepted'] == x['p02_scheduled'] for x in rows),
        all_existing_reviews_target_human_proposals=True, source_hashes=hashes)
    atomic_json(OUT / 'summary.json', summary)
    atomic_json(OUT / 'call_coverage.json', rows)
    atomic_json(OUT / 'p03_cohort_index.json', cohort)
    return summary, rows


if __name__ == '__main__':
    import json
    summary, rows = snapshot()
    print(json.dumps({k: v for k, v in summary.items() if k != 'source_hashes'}, indent=2))
    for row in rows:
        print(row['call_id'], row['call_name'],
              f"P03 {row['p03_accepted']}/{row['human_proposals']}; P01 {row['p01_accepted']}; P02 {row['p02_accepted']}")
