"""Offline NOVO cohort adapter and analysis entry point. Never dispatch providers.

Uses the NCEMS scientific text views and pinned local encoders. Generated files
are isolated from immutable generation/measurement artifacts and paused ledgers.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import socket
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
VERSION = 'novo_12calls_20261128_v1'
PREP = ROOT / 'data/NOVO-data/prepared' / VERSION
RESULT = ROOT / 'results-NOVO' / VERSION
BASE = ROOT / 'data/NOVO-data/prepared/gemini_all_calls_20261120_v1'
PERSONA = ROOT / 'data/NOVO-data/prepared/persona_batch_20261123_v2'
CONFIG = ROOT / 'configs/novo' / (VERSION + '.json')


def offline():
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
                      MPLCONFIGDIR=str(PREP / 'mpl-cache'), TOKENIZERS_PARALLELISM='false')
    original = socket.socket.connect
    def connect(sock, address):
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            raise RuntimeError('Network connections prohibited in offline NOVO analysis')
        return original(sock, address)
    socket.socket.connect = connect


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False))
    tmp.replace(path)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def configure():
    if CONFIG.exists(): return read(CONFIG)
    ncems = read(ROOT / 'configs/ncems/analysis_20261124_complete_v3.json')
    census = read(BASE / 'complete_p03_p05_20261125_v1/final_verification.json')
    families = {
        '5806408': 'bioscience_investigator', '5806409': 'bioscience_investigator',
        '5857111': 'bioscience_investigator', '5857114': 'bioscience_investigator',
        '5830929': 'data_science_investigator', '5830935': 'data_science_investigator',
        '5862459': 'data_science_investigator', '5842290': 'recruit',
        '5842539': 'steno_collaborative', '5858051': 'coordinated_care',
        '5882141': 'nursing', '5923474': 'young_investigator_awards'}
    config = dict(analysis_version=VERSION, calls=[r['call_id'] for r in census['calls']],
        call_families=families, encoders=ncems['encoders'], seed=20261120,
        matching_draws=200, facet_matching_draws=32, reference_draws=64, bootstrap_draws=10000,
        neighborhood_k=3, content_tokens=448, overlap=64,
        metrics=list(ncems['analysis']['metrics']),
        contrast_components=['whole','research_question','hypothesis','methods','datasets','contribution'],
        review_component_label_policy='canonical_plural_aliases_v1',
        network_policy='all_internet_connections_blocked',
        inference='equal_call_mean_family_cluster_bootstrap',
        family_map_policy='Conservative shared-program grouping across investigator seniority and years; frozen before inspecting effects. Seven families; report few-family uncertainty and exact family-sign-flip sensitivity.',
        cohort_policy='12 complete P03 calls selected by completion; observed-output development analysis, not population-confirmatory sampling.',
        matching_policy='Native-complete independent primary subset plus all-call matched-available sensitivity. Persona contrasts use source-human persona eligibility; P03 contrasts use seeded matched available sets, never sequential slots as replicates.',
        primary_family_size=3, primary_correction='holm', secondary_correction='bh',
        ncems_config_sha256=sha(ROOT / 'configs/ncems/analysis_20261124_complete_v3.json'))
    write(CONFIG, config)
    return config


def persona_results(entry):
    tables = Path(entry['generation_run']).parent / 'tables'
    outputs = read(tables / 'p05_records.json')
    links = {}
    receipt = read(Path(entry['source_folder']) / 'p05_run.json')
    if not receipt.get('empty'):
        db = sqlite3.connect('file:' + str(Path(receipt['run_dir']) / 'runtime.sqlite') + '?mode=ro', uri=True)
        try:
            for (spec,) in db.execute('SELECT spec_json FROM jobs'):
                job = json.loads(spec); links[job['job_id']] = job['target_id']
        finally: db.close()
    recovery = tables / 'persona_recovery.json'
    if recovery.exists():
        for link in read(recovery)['recovery_p05_links']:
            links[link['p05_job_id']] = link['proposal_record_id']
    result = {}
    for jid, value in outputs.items():
        uid = links[jid]
        if uid in result: raise ValueError('Duplicate persona measurement: ' + uid)
        result[uid] = value
    return result


def prepare(config):
    from NOVO.measurement_recovery import load_measurements
    from NOVO.provenance import canonical_hash
    if (PREP/'source_fingerprints.json').exists():
        for name,value in read(PREP/'source_fingerprints.json').items():
            if sha(ROOT/name)!=value:raise ValueError('Frozen source changed; create a new analysis version: '+name)
        print('Reusing frozen prepared cohort',VERSION,flush=True)
        return read(PREP/'coverage.json')
    calls = {e['call_id']: e for e in read(BASE / 'launch_manifest_q3.json')['calls']}
    personas = {e['call_id']: e for e in read(PERSONA / 'launch_manifest.json')['calls']}
    coverage = []; fingerprints = {}
    for cid in config['calls']:
        e = calls[cid]; trial = Path(e['generation']['run_dir']).parent
        paths = [Path(e['source_folder'])/'human_sources.json', trial/'tables/proposals.json',
                 trial/'tables/reviews.json', trial/'tables/measurement_index_v3.json',
                 Path(personas[cid]['generation_run']).parent/'tables/proposals.json',
                 Path(personas[cid]['generation_run']).parent/'tables/p05_records.json']
        for path in paths: fingerprints[str(path.relative_to(ROOT))] = sha(path)
        human = read(paths[0]); generated = read(paths[1]) + read(paths[2]); persona = read(paths[4])
        measurements = {}
        for stage in ('human_p05','human_p10','ai_p05','ai_p10'):
            for uid, record in load_measurements(trial, stage).items():
                if uid in measurements: raise ValueError('Duplicate measurement source')
                measurements[uid] = record
        measurements.update(persona_results(personas[cid]))
        normalized = []
        for original in human + generated + persona:
            row = dict(original); uid = row['record_id']
            kind = row.get('entity_kind', 'proposal')
            row.update(entity_kind=kind, source_uid=uid, sample_uid=uid,
                       family_id=config['call_families'][cid], call_id=cid,
                       stage='P05' if kind=='proposal' else 'P10',
                       extraction_version='novo_p05_p10_accept_all_v1',
                       source_sections=row['sections'], measurement=measurements[uid],
                       measurement_hash=canonical_hash(measurements[uid]),
                       measurement_status='accepted_unverified', replicate_id=row.get('replicate_id',1))
            row['review_uid' if kind=='review' else 'proposal_uid'] = uid
            normalized.append(row)
        ids=[r['source_uid'] for r in normalized]
        if len(ids)!=len(set(ids)): raise ValueError('Duplicate source IDs')
        human_ids={r['proposal_uid'] for r in normalized if r['entity_kind']=='proposal' and r['origin']=='human'}
        if any(r['proposal_uid'] not in human_ids for r in normalized if r['entity_kind']=='review'):
            raise ValueError('Review target is not an original human proposal')
        if any(r['matched_human_proposal_uid'] not in human_ids for r in persona):
            raise ValueError('Persona target outside human call')
        for kind in ('proposal','review'):
            write(PREP/cid/(kind+'_measurements.json'),[r for r in normalized if r['entity_kind']==kind])
        counts=Counter(r['condition'] for r in normalized)
        counts['human_proposals']=len(human_ids)
        counts['human_reviews']=sum(r['entity_kind']=='review' and r['origin']=='human' for r in normalized)
        coverage.append(dict(call_id=cid, family_id=config['call_families'][cid], **counts,
                             persona_eligible=personas[cid]['scheduled_proposals'],
                             missing_personas=personas[cid]['missing_personas']))
        print('Prepared', cid, dict(counts), flush=True)
    pause=BASE/'p03_continuation_20261124_v1/generation_pause.json'
    fingerprints[str(pause.relative_to(ROOT))]=sha(pause)
    write(PREP/'source_fingerprints.json',fingerprints)
    write(PREP/'coverage.json',coverage)
    return coverage


def embed(config, key, *, prep=PREP, kinds=('proposal', 'review'), view_filter=None):
    from NCEMS.measurement import build_views
    from NOVO.measurement_pipeline import embed_records
    from study_embeddings.factory import create_encoder
    from NOVO.provenance import canonical_hash
    base_encoder=create_encoder(config['encoders'][key],local_files_only=True)
    class CachedTexts:
        def __getattr__(self,name): return getattr(base_encoder,name)
        def path(self,text):
            return prep/'text_cache'/key/(canonical_hash([base_encoder.descriptor(),text,config['content_tokens'],config['overlap']])+'.json')
        def prime(self,texts):
            missing=[t for t in dict.fromkeys(texts) if t and not self.path(t).exists()]
            if missing:
                base_encoder.prime(missing,content_tokens=config['content_tokens'],overlap=config['overlap'])
                for text in missing:
                    value=base_encoder.embed(text,content_tokens=config['content_tokens'],overlap=config['overlap'])
                    write(self.path(text),value)
                base_encoder._primed.clear()
        def embed(self,text,**kwargs): return read(self.path(text))
    encoder=CachedTexts()
    for cid in config['calls']:
        for kind in kinds:
            destination=prep/cid/key/(kind+'_embeddings.json')
            if destination.exists():
                print('Reuse',cid,key,kind,flush=True);continue
            sources=read(prep/cid/(kind+'_measurements.json'))
            views=build_views(sources,review_component_label_policy=config['review_component_label_policy'])
            if view_filter is not None:
                views=[view for view in views if view_filter(view)]
            for view in views: view['family_id']=config['call_families'][cid]
            print('Embedding',cid,key,kind,'views',len(views),'present',sum(bool(v['text']) for v in views),flush=True)
            # Chunked priming limits RAM; disk caches permit restart within a call.
            all_rows=[];blocked=[]
            for start in range(0,len(views),128):
                batch=views[start:start+128]
                cache=prep/'embedding_cache'/key
                encoder.prime(v['text'] for v in batch if v.get('text'))
                # embed_records checks immutable content caches before calling encoder.
                result=embed_records(batch,encoder,cache,content_tokens=config['content_tokens'],
                                     overlap=config['overlap'],require_scientific_validation=False)
                for row in result['records']:
                    row['encoder_key']=key
                all_rows.extend(result['records']);blocked.extend(result['blocked'])
                if hasattr(encoder,'_primed'):encoder._primed.clear()
                print('Progress',cid,key,kind,min(start+128,len(views)), '/',len(views),flush=True)
            if blocked:raise ValueError('Technical embedding failures: '+str(blocked[:3]))
            write(destination,all_rows)
            print('Saved',destination,len(all_rows),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','embed','analyze','synthesize','figures','verify','report'])
    parser.add_argument('--encoder',choices=['biolinkbert','specter2'],default='biolinkbert')
    args=parser.parse_args();offline();config=configure()
    frozen=PREP/'analysis_config.json'
    if frozen.exists() and read(frozen)!=config:
        raise ValueError('Analysis configuration changed; create a new version instead of reusing cached results')
    if args.action=='prepare':prepare(config)
    elif args.action=='embed':embed(config,args.encoder)
    elif args.action=='report':
        from NOVO.cohort_reporting import build
        build(config,PREP,RESULT)
    else:
        from NOVO.cohort_analysis import run
        run(args.action,config,PREP,RESULT)


if __name__=='__main__':main()
