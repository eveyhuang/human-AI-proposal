"""Combine the 56 bulk NOVO calls using local P05/P10 measurements and pinned encoders."""
from __future__ import annotations

import argparse
from collections import Counter
import fcntl
import os
from pathlib import Path

import analyze_12_calls as initial
import analyze_remaining_reviews as reviews
from NOVO import cohort_analysis as cohort
from NOVO.measurement_recovery import load_measurements
from NOVO.provenance import canonical_hash

ROOT, BASE = initial.ROOT, initial.BASE
VERSION = 'novo_56calls_20261130_v1'
PREP = ROOT / 'data/NOVO-data/prepared' / VERSION
RESULT = ROOT / 'results-NOVO' / VERSION
CONFIG = ROOT / 'configs/novo' / f'{VERSION}.json'
NEW = RESULT / 'new_proposal_analyses'
P05_PUBLICATION = BASE / 'remaining_cohort_p03_p05_20261130_v1' / 'publication_verification.json'
C = ['human', *cohort.G]
read, write, sha = initial.read, initial.write, initial.sha


def configure(entries):
    original = read(initial.CONFIG)
    extension = read(reviews.CONFIG)
    ids = [r['call_id'] for r in entries]
    families = {**original['call_families'], **extension['call_families']}
    assert len(ids) == len(set(ids)) == len(families) == 56 and set(ids) == set(families)
    dependence = read(reviews.RESULT / 'reviewer_dependence.json')['56_calls']
    linked = reviews.reviewer_linked_families(families, dependence['cross_family_patterns'])
    config = {**original, 'analysis_version': VERSION, 'calls': ids, 'call_families': families,
              'review_linked_call_families': {cid: linked[f] for cid, f in families.items()},
              'inference_interpretation': '56-call bulk archive, observed available outputs. P03 partial chains are informative only about the observed prefixes.',
              'family_map_policy': 'Frozen shared program families from the 12-call and 44-call runs. Review sensitivity links families sharing a human reviewer.',
              'cohort_policy': 'All 56 bulk NOVO calls; original pilot excluded. Within-call matched available analyses and native complete P01 primary checks.',
              'matching_policy': 'Same condition, encoder, and call support as the 12-call protocol; match proposal set size or review panel size. P02 human reference limited to actual persona eligible paired targets.',
              'source_configs': {str(p.relative_to(ROOT)): sha(p) for p in (initial.CONFIG, reviews.CONFIG)}}
    if CONFIG.exists():
        if read(CONFIG) != config:
            raise ValueError('Frozen analysis configuration changed')
    else:
        write(CONFIG, config)
    return config


def prepare(config, entries, original_ids):
    p05 = read(P05_PUBLICATION)
    assert p05['published'] == 278 and p05['availability'] == {'abstracts': 278, 'component_text': 278}
    persona = {r['call_id']: r for r in read(initial.PERSONA / 'launch_manifest.json')['calls']}
    all_reviews = {r['call_id']: r for p in (initial.PREP, reviews.PREP) for r in read(p / 'coverage.json')}
    fingerprints, inventory = {}, []

    def remember(path):
        fingerprints[str(path.relative_to(ROOT))] = sha(path)

    for cid in config['calls']:
        entry = entries[cid]
        trial = Path(entry['generation']['run_dir']).parent
        tables = trial / 'tables'
        persona_trial = Path(persona[cid]['generation_run']).parent / 'tables'
        for path in (Path(entry['source_folder']) / 'human_sources.json', tables / 'proposals.json',
                     tables / 'measurement_index_v3.json', persona_trial / 'proposals.json', persona_trial / 'p05_records.json'):
            remember(path)
        if cid in original_ids:
            path = initial.PREP / cid / 'proposal_measurements.json'
            out = PREP / cid / 'proposal_measurements.json'
            out.parent.mkdir(parents=True, exist_ok=True)
            if not out.exists(): out.symlink_to(path)
            normalized = read(path)
        else:
            records = [r for r in read(Path(entry['source_folder']) / 'human_sources.json') if r['entity_kind']=='proposal']
            records += read(tables / 'proposals.json') + read(persona_trial / 'proposals.json')
            measured = {}
            for stage in ('human_p05', 'ai_p05'):
                measured.update(load_measurements(trial, stage))
            measured.update(initial.persona_results(persona[cid]))
            assert len(measured) == len(records) and set(measured) == {r['record_id'] for r in records}, cid
            normalized = []
            for row in records:
                uid = row['record_id']
                m = measured[uid]
                normalized.append({**row, 'source_uid': uid, 'sample_uid': uid, 'proposal_uid': uid,
                                   'family_id': config['call_families'][cid], 'entity_kind': 'proposal', 'stage': 'P05',
                                   'source_sections': row['sections'], 'replicate_id': row.get('replicate_id',1),
                                   'extraction_version': 'novo_p05_p10_accept_all_v1', 'measurement': m,
                                   'measurement_status': 'accepted_unverified', 'measurement_hash': canonical_hash(m)})
            out = PREP / cid / 'proposal_measurements.json'
            write(out, normalized)
        remember(out)
        counts = Counter(r['condition'] for r in normalized)
        availability = {cond: {field: sum(bool(r['measurement']['representation_availability'].get(field))
                          for r in normalized if r['condition']==cond) for field in ('abstract','component_texts')} for cond in C}
        reviewer_counts = all_reviews[cid]
        inventory.append(dict(call_id=cid, family_id=config['call_families'][cid], human_proposals=counts['human'],
                              p03_complete=counts['G-sequential-different']==counts['human'],
                              persona_eligible=persona[cid]['scheduled_proposals'], missing_personas=persona[cid]['missing_personas'],
                              human_reviews=reviewer_counts.get('human_reviews',reviewer_counts['human']),
                              **{c:counts[c] for c in cohort.G}, **{c:reviewer_counts[c] for c in cohort.R}, p05_availability=availability))
        print(cid,dict(counts),flush=True)
    totals = {c:sum(r['human_proposals' if c=='human' else c] for r in inventory) for c in C}
    assert totals == {'human':2084,'G-independent':2049,'G-sequential-different':729,'G-persona':2006}, totals
    assert sum(r['human_reviews'] for r in inventory)==6638
    write(PREP/'coverage.json',inventory)
    write(PREP/'source_fingerprints.json',fingerprints)
    print('Frozen all 56 proposal inventories',totals,flush=True)


def new_proposals(config, original_ids, encoder):
    selected={**config,'calls':[cid for cid in config['calls'] if cid not in original_ids],
              'encoders':{encoder:config['encoders'][encoder]}}
    with (PREP/f'{encoder}.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        initial.embed(selected,encoder,prep=PREP,kinds=('proposal',),
                      view_filter=lambda row:row['component'] in ('whole',*cohort.COMPONENTS))
        cohort.analyze(selected,PREP,NEW,include_reviews=False)


def combine(config, original_ids):
    """Merge saved call effects before performing inference on the pooled cohort."""
    source_index=[]
    for cid in config['calls']:
        for encoder in config['encoders']:
            name = Path('calls') / cid / encoder / 'analysis.json'
            if cid in original_ids:
                saved = initial.RESULT/name
                data = read(saved)
                assert data['persona_reference_reconciled']
                sources = [saved]
            else:
                proposal = NEW/name
                review = reviews.RESULT/name
                data = read(proposal)
                if not data.get('persona_reference_reconciled'):
                    data = cohort.reconcile_persona_reference(data,config,PREP,cid,encoder)
                prior_review = read(review)
                for field in ('metric_rows','presence','attention','contrasts','lexical'):
                    data[field] += prior_review[field]
                sources = [proposal,review]
            # The original target-level rows remain addressable in the source files.
            # Freeze compact call-level inputs for the combined 56-call synthesis.
            keep = {k:data.get(k,[]) for k in ('metric_rows','contrasts','presence','omnibus_inputs','curves','geometric_screening','lexical','length_sensitivity')}
            for k in ('metric_rows','contrasts'):
                keep[k] = [{key:v for key,v in row.items() if key not in ('target_metric_metadata','target_effects','draw_effects')}
                           for row in keep[k] if row.get('target_uid') is None]
            if encoder!='biolinkbert':keep['lexical']=[]
            keep['persona_reference_reconciled']=True
            hashes = {str(p.relative_to(ROOT)):sha(p) for p in sources}
            write(RESULT/name,keep)
            source_index.append(dict(call_id=cid,encoder_key=encoder,source_sha256=hashes,output_sha256=sha(RESULT/name)))
            print(f'Combined {cid}/{encoder}',flush=True)
    write(RESULT/'combined_source_index.json',source_index)
    cohort.synthesize(config,PREP,RESULT)
    from novo56_summary import augment_summary
    augment_summary(config,PREP,RESULT)


def verify(config,original_ids):
    import numpy as np
    totals=Counter()
    for rel, expected in read(PREP/'source_fingerprints.json').items():
        assert sha(ROOT/rel)==expected,rel
    for row in read(RESULT/'combined_source_index.json'):
        for rel, expected in row['source_sha256'].items():
            assert sha(ROOT/rel)==expected,rel
        cid,key=row['call_id'],row['encoder_key']
        assert sha(RESULT/'calls'/cid/key/'analysis.json')==row['output_sha256']
        vectors=(initial.PREP if cid in original_ids else PREP)/cid/key/'proposal_embeddings.json'
        seen=set()
        for rec in read(vectors):
            if rec['component'] not in ('whole',*cohort.COMPONENTS):continue
            assert rec['call_id']==cid and rec['record_id'] not in seen
            seen.add(rec['record_id'])
            vector=rec.get('vector')
            if vector is not None:
                assert len(vector)==(1024 if key=='biolinkbert' else 768)
                assert np.isfinite(vector).all() and abs(np.linalg.norm(vector)-1)<1e-5
                assert canonical_hash(vector)==rec['provenance']['vector_hash']
                totals[key+'_present']+=1
            else:
                totals[key+'_missing']+=1
        totals['call_encoder_pairs']+=1
    report=read(RESULT/'synthesis.json')
    assert len(report['completed_call_encoder_pairs'])==totals['call_encoder_pairs']==112
    assert totals['biolinkbert_present']==totals['specter2_present']
    assert totals['biolinkbert_missing']==totals['specter2_missing']
    assert all(0<=r['p_adjusted']<=1 for r in report['summaries'] if r.get('p_adjusted') is not None)
    write(RESULT/'verification.json',dict(valid=True,counts=totals,new_extraction_requests=0,new_generation_requests=0,review_analysis_reused=True))
    print(dict(totals),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','proposal','combine','verify','figures'])
    parser.add_argument('--encoder',choices=['biolinkbert','specter2'])
    args=parser.parse_args()
    initial.offline()
    os.environ['MPLCONFIGDIR']=str(PREP/'mpl-cache')
    entries=read(BASE/'launch_manifest_q3.json')['calls']
    config=configure(entries)
    original_ids=set(read(initial.CONFIG)['calls'])
    if args.action=='prepare':prepare(config,{r['call_id']:r for r in entries},original_ids)
    elif args.action=='proposal':
        if not args.encoder:parser.error('--encoder is required for proposal')
        new_proposals(config,original_ids,args.encoder)
    elif args.action=='combine':combine(config,original_ids)
    elif args.action=='verify':verify(config,original_ids)
    else:
        from novo56_figures import build
        build(config,PREP,RESULT)


if __name__=='__main__':main()
