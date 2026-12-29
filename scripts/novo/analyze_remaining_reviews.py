"""Analyze the 44 remaining NOVO calls with the frozen 12-call review methods."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import fcntl
import math
import os
from pathlib import Path

import analyze_12_calls as previous
from NOVO.artifacts import read_json
from NOVO.cohort_analysis import COMPONENTS, R, auxiliary, infer, table
from NOVO.provenance import canonical_hash

ROOT, BASE = previous.ROOT, previous.BASE
VERSION = 'novo_44calls_reviews_20261130_v1'
PREP = ROOT / 'data/NOVO-data/prepared' / VERSION
RESULT = ROOT / 'results-NOVO' / VERSION
CONFIG = ROOT / 'configs/novo' / f'{VERSION}.json'
FAMILY_CALLS = {
    'proof_of_concept': '5806884 5820776',
    'plant_biotechnology': '5819817 5844888 5844898 5877301 5888261 5916979 5937107 5937466 5977839',
    'industrial_biotechnology': '5825957 5844906 5857092 5857095 5888262 5888264 5917081 5937110 5937467 5981798 5981799',
    'data_science_investigator': '5830934 5897010 5897011 5947494 5947496 5947498',
    'bioscience_project_grants': '5844674 5878053 5920149',
    'bioscience_investigator': '5857112 5891798 5891799 5891800 5941998 5941999 5981364 5981491',
    'coordinated_care': '5870139',
    'endocrinology_metabolism': '5888903 5888920 5940187',
    'nursing': '5926287',
}


def configure(entries):
    old = previous.read(previous.CONFIG)
    calls = [r['call_id'] for r in entries if r['call_id'] not in old['calls']]
    families = {cid: family for family, ids in FAMILY_CALLS.items() for cid in ids.split()}
    assert len(calls) == len(families) == 44 and set(calls) == set(families)
    config = {**old, 'analysis_version': VERSION, 'calls': calls, 'call_families': families,
              'baseline_config_sha256': previous.sha(previous.CONFIG),
              'family_map_policy': 'Group by funding program across years and investigator tiers using call names. Keep the same family names as the 12-call run for shared programs.',
              'cohort_policy': '44 calls outside the completed-P03 cohort. Matched available P10 review analysis only.',
              'matching_policy': 'Same human target, equal-size appraisal-present panels, same 32 matching draws and support policies as the initial 12-call analysis.',
              'primary_family_size': None, 'primary_correction': None}
    if CONFIG.exists() and previous.read(CONFIG) != config:
        raise ValueError('Frozen 44-call analysis configuration changed')
    previous.write(CONFIG, config)
    return config


def source_paths(entry):
    tables = Path(entry['generation']['run_dir']).parent / 'tables'
    return Path(entry['source_folder']) / 'human_sources.json', tables / 'reviews.json', tables / 'measurement_index_v3.json'


def p10_rows(index_path):
    return [row for row in previous.read(index_path)['records'] if row['stage'] in {'human_p10', 'ai_p10'}]


def prepare(config, entries):
    from NOVO.measurement_acceptance import accepted

    coverage, sources = [], {}
    for cid in config['calls']:
        human_path, generated_path, index_path = source_paths(entries[cid])
        human = previous.read(human_path)
        targets = {row['record_id'] for row in human if row['entity_kind'] == 'proposal'}
        reviews = [row for row in human if row['entity_kind'] == 'review'] + previous.read(generated_path)
        rows = p10_rows(index_path)
        index = {row['record_id']: row for row in rows if row.get('accepted_for_analysis')}
        if len(reviews) != len(index) or set(index) != {row['record_id'] for row in reviews}:
            raise ValueError(f'Incomplete or duplicated review/P10 linkage in {cid}')
        counts = Counter()
        normalized = []
        for row in reviews:
            uid = row['record_id']
            if row['proposal_uid'] not in targets:
                raise ValueError(f'Review target outside original human proposals in {cid}')
            entry = index[uid]
            measured = read_json(entry['artifact_path'], entry['artifact_sha256'])['record']
            if not accepted(measured):
                raise ValueError(f'Unexpected P10 acceptance status for {uid}')
            counts[row['condition']] += 1
            normalized.append({**row, 'source_uid': uid, 'sample_uid': uid, 'review_uid': uid,
                               'family_id': config['call_families'][cid], 'stage': 'P10',
                               'source_sections': row['sections'], 'replicate_id': row.get('replicate_id', 1),
                               'extraction_version': 'novo_p05_p10_accept_all_v1', 'measurement': measured,
                               'measurement_status': 'accepted_unverified', 'measurement_hash': canonical_hash(measured)})
        path = PREP / cid / 'review_measurements.json'
        previous.write(path, normalized)
        sources[cid] = dict(human_sources=previous.sha(human_path), generated_reviews=previous.sha(generated_path),
                            p10_registry=canonical_hash(rows), prepared=previous.sha(path))
        coverage.append(dict(call_id=cid, family_id=config['call_families'][cid], human_proposals=len(targets), **counts))
        print(f'Prepared {cid}: {len(reviews)} P10 reviews', flush=True)
    assert sum(row['human_proposals'] for row in coverage) == 1729
    assert sum(row['human'] + row['R-independent'] + row['R-focus-diverse'] for row in coverage) == 15705
    previous.write(PREP / 'coverage.json', coverage)
    previous.write(PREP / 'fingerprints.json', sources)


def review_view(row):
    return row['component'] in ('whole', *COMPONENTS) and row['stance'] in ('whole', 'strength', 'weakness')


def review_analysis(config, encoder, *, result_root=RESULT):
    from NCEMS.facets import compute, direct_contrasts, normalize_records

    settings = {**config, 'include_contrasts': False, 'primary_encoder': 'biolinkbert',
                'matching_draws': config['facet_matching_draws']}
    for cid in config['calls']:
        destination = result_root / 'calls' / cid / encoder / 'analysis.json'
        path = PREP / cid / encoder / 'review_embeddings.json'
        measurement_path = PREP / cid / 'review_measurements.json'
        hashes = {str(p.relative_to(ROOT)): previous.sha(p) for p in (path, measurement_path)}
        if destination.exists():
            if previous.read(destination)['source_hashes'] != hashes:
                raise ValueError(f'Source changed for {cid}/{encoder}')
            continue
        records = normalize_records(previous.read(path))
        facets = compute(records, config=settings)
        contrasts = direct_contrasts(records, config={**settings, 'metrics': ['spread', 'vendi_q1']},
                                     registry=facets['support_registry'])
        for rows in (facets['metric_rows'], facets['presence'], facets['attention'], contrasts):
            for row in rows:
                row.update(call_id=cid, family_id=config['call_families'][cid])
        lexical = auxiliary([], records, [], previous.read(measurement_path), config, cid, encoder)['lexical'] if encoder == 'biolinkbert' else []
        previous.write(destination, {**facets, 'contrasts': contrasts, 'lexical': lexical, 'source_hashes': hashes,
                                     'cohort_engine_version': 2})
        print(f'Saved analysis {cid}/{encoder}: {len(facets["metric_rows"])} metric rows', flush=True)


def reviewer_dependence(config):
    prior = previous.read(previous.CONFIG)
    families = {**prior['call_families'], **config['call_families']}
    calls_by_reviewer = defaultdict(set)
    for cid in families:
        source = previous.read(BASE / cid / 'human_p05_config.json')['source_files'][0]
        for proposal in previous.read(ROOT / source)['proposals']:
            for reviewer in proposal['reviews']:
                if reviewer.get('reviewer_id') is not None:
                    calls_by_reviewer[str(reviewer['reviewer_id'])].add(cid)
    output = {}
    for label, allowed in [('44_calls', set(config['calls'])), ('56_calls', set(families))]:
        sets = [reviewer_calls & allowed for reviewer_calls in calls_by_reviewer.values()]
        crossing = Counter(tuple(sorted({families[cid] for cid in group})) for group in sets if group)
        output[label] = dict(unique_reviewers=sum(bool(s) for s in sets), repeated_reviewers=sum(len(s)>1 for s in sets),
                             cross_family_reviewers=sum(v for k,v in crossing.items() if len(k)>1),
                             cross_family_patterns=[{'families': list(k), 'reviewers': v} for k,v in sorted(crossing.items()) if len(k)>1])
    previous.write(RESULT / 'reviewer_dependence.json', output)
    return output


def reviewer_linked_families(families, patterns):
    """Connected components based on reviewer reuse, independently of outcomes."""
    clusters = {family: {family} for family in set(families.values())}
    for row in patterns:
        shared = set().union(*(clusters[family] for family in row['families']))
        for family in shared:
            clusters[family] = shared
    return {family: '+'.join(sorted(linked)) for family, linked in clusters.items()}


def lexical_effects(rows, config):
    from statistics import mean

    panels = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row['mattr50'] is not None:
            panels[row['call_id'], row['proposal_uid']][row['condition']].append(row['mattr50'])
    differences = defaultdict(list)
    for (cid, _), groups in panels.items():
        for condition in R:
            if groups['human'] and groups[condition]:
                differences[cid, condition].append(mean(groups[condition]) - mean(groups['human']))
    return [dict(call_id=cid, family_id=config['call_families'][cid], task='reviews', condition=condition,
                 metric='mattr50_difference', effect=mean(values), targets=len(values))
            for (cid, condition), values in sorted(differences.items())]


def attention_effects(presence):
    from statistics import mean

    fields = ('call_id', 'family_id', 'encoder_key', 'component', 'stance')
    groups = defaultdict(list)
    for row in presence:
        if row['target_uid'] is not None and row['present_fraction_eligible'] is not None:
            condition = 'human' if row['origin'] == 'human' else row['condition']
            groups[(*[row[k] for k in fields], condition)].append(row['present_fraction_eligible'])
    return [{**dict(zip((*fields, 'condition'), key)), 'mean_attention_fraction': mean(values),
             'targets': len(values)} for key, values in sorted(groups.items())]


def summarize(config):
    from NOVO.diversity_inference import adjust_pvalues

    metric_rows, contrasts, presence, lexical = [], [], [], []
    coverage = previous.read(PREP / 'coverage.json')
    for cid in config['calls']:
        for encoder in config['encoders']:
            data = previous.read(RESULT / 'calls' / cid / encoder / 'analysis.json')
            metric_rows.extend(r for r in data['metric_rows'] if r.get('target_uid') is None)
            contrasts.extend(r for r in data['contrasts'] if r.get('target_uid') is None)
            presence.extend(data['presence'])
            lexical.extend(data['lexical'])
    dependence = reviewer_dependence(config)
    linked = reviewer_linked_families(config['call_families'], dependence['44_calls']['cross_family_patterns'])

    def aggregate(rows, keys, kind):
        groups = defaultdict(list)
        for row in rows:
            groups[tuple(tuple(row[k]) if isinstance(row.get(k), list) else row.get(k) for k in keys)].append(row)
        output = []
        for key, members in sorted(groups.items(), key=lambda kv: repr(kv[0])):
            out = {**dict(zip(keys, key)), **infer(members, config)}
            out['interpretation'] = 'Remaining 44 calls; matched available reviews. Intervals rely on program-family clustering.'
            out['scope'] = 'matched_available'
            out['primary'] = False
            if kind == 'facets':
                out['multiplicity_family'] = 'reviews_facets_secondary'
            else:
                axis = out['contrast_axis']
                out['multiplicity_family'] = 'review_focus' if axis == 'condition' else f'reviews_{axis}'
            sensitivity = infer([{**r, 'family_id': linked[r['family_id']]} for r in members], config)
            out['reviewer_linked_families'] = sensitivity.get('families')
            out['reviewer_linked_interval'] = sensitivity['interval']
            out['reviewer_linked_p'] = sensitivity['p']
            out['reviewer_linked_sign_flip_p'] = sensitivity['family_sign_flip_p_sensitivity']
            if out.get('effect_type') == 'log_ratio' and out['estimate'] is not None:
                out['ratio'] = math.exp(out['estimate'])
                out['ratio_interval'] = [math.exp(x) for x in out['interval']]
                if sensitivity['interval'] is not None:
                    out['reviewer_linked_ratio_interval'] = [math.exp(x) for x in sensitivity['interval']]
            output.append(out)
        for family in {out['multiplicity_family'] for out in output}:
            group = [out for out in output if out['multiplicity_family'] == family]
            for out, adjusted in zip(group, adjust_pvalues([out['p'] for out in group], method='bh')):
                out.update(p_adjusted=adjusted, correction='bh')
        return output

    summaries = aggregate(metric_rows, ['encoder_key','task','condition','representation','component','stance','metric','effect_type'], 'facets')
    paired = aggregate(contrasts, ['encoder_key','task','condition','contrast_axis','contrast','metric','component','stance','left_view','right_view'], 'contrasts')
    lexical_calls = lexical_effects(lexical, config)
    lexical_summary = [dict(task='reviews', condition=condition, metric='mattr50_difference',
                            **infer([row for row in lexical_calls if row['condition'] == condition], config))
                       for condition in R]
    for row in lexical_summary:
        row['interpretation'] = 'Matched available reviews in the remaining 44 calls. MATTR-50 requires at least 50 words.'
    payload = dict(analysis_version=VERSION, coverage=coverage, completed_call_encoder_pairs=[[cid,key] for cid in config['calls'] for key in config['encoders']],
                   summaries=summaries, contrasts=paired, reviewer_dependence=dependence, reviewer_linked_family_map=linked,
                   lexical_summary=lexical_summary,
                   analysis_scope='Review appraisal analysis of the 44 remaining calls. Review texts measure expressed scientific appraisals. Combined inference with the original 12 calls is deferred.')
    for name, rows in [('summary', summaries), ('call_effects', metric_rows), ('condition_component_contrasts', paired),
                       ('call_contrasts', contrasts), ('component_presence_review_attention', presence),
                       ('review_attention_call_means', attention_effects(presence)), ('lexical_controls', lexical),
                       ('lexical_call_effects', lexical_calls)]:
        table(RESULT / 'tables' / f'{name}.csv', rows)
    previous.write(RESULT / 'synthesis.json', payload)
    print('Saved 44-call review synthesis', flush=True)


def verify(config, entries):
    expected_sources = previous.read(PREP / 'fingerprints.json')
    eligibility_rows = previous.read(BASE / 'remaining_cohort_p03_p05_20261130_v1' / 'review_appraisal_availability.json')['rows']
    eligibility_by_call = {row['call_id']: row['support'] for row in eligibility_rows}
    counts = Counter()
    review_ids = set()
    whole_target_support = Counter()
    for cid in config['calls']:
        human, generated, index = source_paths(entries[cid])
        sources = expected_sources[cid]
        assert previous.sha(human) == sources['human_sources'] and previous.sha(generated) == sources['generated_reviews']
        assert canonical_hash(p10_rows(index)) == sources['p10_registry']
        measured = PREP / cid / 'review_measurements.json'
        assert previous.sha(measured) == sources['prepared']
        uids = [row['review_uid'] for row in previous.read(measured)]
        assert len(uids) == len(set(uids)) and not review_ids.intersection(uids)
        review_ids.update(uids)
        presence_by_encoder = {}
        for encoder in config['encoders']:
            path = PREP / cid / encoder / 'review_embeddings.json'
            rows = previous.read(path)
            counts[f'{encoder}_vectors'] += sum(r['vector'] is not None for r in rows)
            counts[f'{encoder}_missing'] += sum(r['vector'] is None for r in rows)
            assert len(rows) == len(uids) * len(config['contrast_components']) * 3
            presence_by_encoder[encoder] = {r['record_id']: r['presence_state'] for r in rows}
            analysis = previous.read(RESULT / 'calls' / cid / encoder / 'analysis.json')
            assert analysis['source_hashes'][str(path.relative_to(ROOT))] == previous.sha(path)
            assert all(r['task'] == 'reviews' for r in analysis['metric_rows'])
            for row in analysis['metric_rows']:
                ids = row.get('supported_target_ids', [])
                assert len(ids) == len(set(ids))
                if row.get('target_uid') is None and row['metric'] == 'spread':
                    condition = 'independent' if row['condition'] == 'R-independent' else 'focus_diverse'
                    availability = eligibility_by_call[cid][f'{row["component"]}/{row["stance"]}'][condition]
                    assert len(ids) <= availability
                    if row['component'] == row['stance'] == 'whole':
                        whole_target_support[encoder + '/' + condition] += len(ids)
            counts['call_encoder_pairs'] += 1
        assert presence_by_encoder['biolinkbert'] == presence_by_encoder['specter2']
    total = previous.read(RESULT / 'synthesis.json')
    assert len(total['completed_call_encoder_pairs']) == counts['call_encoder_pairs'] == 88
    assert counts['biolinkbert_vectors'] == counts['specter2_vectors']
    assert len(review_ids) == 15705
    previous.write(RESULT / 'verification.json', dict(valid=True, counts=counts, unique_review_ids=len(review_ids),
                                                      whole_spread_target_support=whole_target_support, api_calls=0))
    print(dict(counts), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'embed-and-analyze', 'synthesize', 'verify'])
    parser.add_argument('--encoder', choices=['biolinkbert', 'specter2'])
    args = parser.parse_args()
    previous.offline()
    os.environ['MPLCONFIGDIR'] = str(PREP / 'mpl-cache')
    entries = previous.read(BASE / 'launch_manifest_q3.json')['calls']
    config = configure(entries)
    by_call = {r['call_id']: r for r in entries}
    if args.action == 'prepare':
        prepare(config, by_call)
    elif args.action == 'embed-and-analyze':
        if not args.encoder:
            parser.error('--encoder required for embed-and-analyze')
        with (PREP / f'{args.encoder}.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            previous.embed(config, args.encoder, prep=PREP, kinds=('review',), view_filter=review_view)
            review_analysis(config, args.encoder)
    elif args.action == 'synthesize':
        summarize(config)
    else:
        verify(config, by_call)


if __name__ == '__main__':
    main()
