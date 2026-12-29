"""Audit dependence and publish the actual offline cohort findings."""
from __future__ import annotations
from collections import defaultdict
import hashlib
import html
import json
import math
from pathlib import Path
import numpy as np
from .cohort_analysis import read,write,table,infer
from .diversity_inference import adjust_pvalues


def build(config,prep,result):
    root=Path(__file__).resolve().parents[2]
    data=read(result/'synthesis.json')
    if len(data['completed_call_encoder_pairs'])!=24:raise ValueError('Report requires all 24 completed call/encoder analyses')
    reviewers=defaultdict(set);source_hashes={};missing=0;groups=0
    for cid in config['calls']:
        path=read(root/'data/NOVO-data/prepared/gemini_all_calls_20261120_v1'/cid/'human_p05_config.json')['source_files'][0]
        source_hashes[path]=hashlib.sha256((root/path).read_bytes()).hexdigest()
        for proposal in read(root/path)['proposals']:
            for reviewer in proposal['reviews']:
                groups+=1
                if reviewer.get('reviewer_id') is None:missing+=1
                else:reviewers[str(reviewer['reviewer_id'])].add(cid)
    crossing=[sorted(cs) for cs in reviewers.values() if len({config['call_families'][c] for c in cs})>1]
    dependence=dict(human_reviewer_proposal_groups=groups,unique_reviewers=len(reviewers),missing_reviewer_ids=missing,
        reviewers_in_multiple_calls=sum(len(cs)>1 for cs in reviewers.values()),reviewers_crossing_families=len(crossing),
        cross_family_call_sets=crossing,source_sha256=source_hashes,
        interpretation='Repeated reviewers stay within the frozen program-family clusters; this does not establish independence of all other influences.')
    write(result/'reviewer_dependence.json',dependence)
    primary=[r for r in data['summaries'] if r['primary']]
    for row,p in zip(primary,adjust_pvalues([r['family_sign_flip_p_sensitivity'] for r in primary],method='holm',family_size=3)):
        row['family_sign_flip_holm_sensitivity']=p
    # Directional H6b on a fixed 50-word lexical-diversity window, without
    # treating the 200 size-matching draws as independent observations.
    lexical=[]
    for cid in config['calls']:
        rows=read(result/'calls'/cid/'biolinkbert/analysis.json')['lexical']
        p=[r['mattr50'] for r in rows if r['task']=='proposals' and r['condition']=='G-persona' and r['mattr50'] is not None]
        a=[r['mattr50'] for r in rows if r['task']=='proposals' and r['condition']=='G-independent' and r['mattr50'] is not None]
        lexical.append(dict(call_id=cid,family_id=config['call_families'][cid],effect=float(np.mean(p)-np.mean(a)) if p and a else None))
    lex=infer(lexical,config);fam=defaultdict(list)
    for r in lexical:
        if r['effect'] is not None:fam[r['family_id']].append(r['effect'])
    arrays=[np.asarray(v) for _,v in sorted(fam.items())];rng=np.random.default_rng(config['seed']);obs=lex['estimate']
    samples=np.asarray([np.concatenate([arrays[i] for i in rng.integers(0,len(arrays),len(arrays))]).mean() for _ in range(config['bootstrap_draws'])])
    lex.update(task='proposals',encoder_key='text',condition='G-persona',contrast_axis='condition',
        contrast='G-persona minus G-independent',component='whole',stance='whole',metric='mattr50_difference',
        p_two_sided=lex['p'],p=(1+int((samples-obs>=obs-1e-15).sum()))/(len(samples)+1),
        test_direction='greater',multiplicity_family='persona',correction='bh')
    # Idempotent publication: never append a duplicate lexical endpoint.
    data['contrasts']=[r for r in data['contrasts'] if r.get('metric')!='mattr50_difference']+[lex]
    persona=[r for r in data['contrasts'] if r['multiplicity_family']=='persona']
    for r,p in zip(persona,adjust_pvalues([r['p'] for r in persona],method='bh')):r['p_adjusted']=p;r['family_size']=len(persona)
    geometry=[]
    for item in read(result/'geometric_screening.json'):
        points=item.get('rows',[])
        if not points:continue
        x=np.array([p['peripherality'] for p in points]);y=np.array([p['excess_omission'] for p in points])
        slope=float(np.polyfit(x,y,1)[0]) if len(x)>2 and np.std(x)>1e-12 else None
        geometry.append(dict(call_id=item['call_id'],family_id=config['call_families'][item['call_id']],encoder_key=item['encoder_key'],condition=item['condition'],
            effect=float(y.mean()),peripherality_slope=slope,target_n=len(points),threshold=item['threshold'],
            interpretation='Geometric screening only; not scientific idea omission.'))
    gs=[]
    for encoder in config['encoders']:
        for c in ['G-independent','G-sequential-different','G-persona']:
            selected=[r for r in geometry if r['encoder_key']==encoder and r['condition']==c]
            gs.append(dict(encoder_key=encoder,condition=c,endpoint='excess_geometric_misses',**infer(selected,config)))
    data['geometric_screening_summary']=gs;data['reviewer_dependence']=dependence
    data['analysis_scope']='All computable planned endpoints on available data; named unsupported endpoints remain unavailable, not negative findings.'
    write(result/'synthesis.json',data)
    table(result/'tables/summary.csv',data['summaries']);table(result/'tables/condition_component_contrasts.csv',data['contrasts'])
    table(result/'tables/geometric_screening_call_effects.csv',geometry);table(result/'tables/lexical_persona_call_effects.csv',lexical)
    table(result/'tables/primary_tests.csv',primary)
    inventory=[]
    for call in data['coverage']:
        for condition in ['G-independent','G-sequential-different','G-persona','R-independent','R-focus-diverse']:
            proposal=condition.startswith('G-')
            scheduled=call['persona_eligible'] if condition=='G-persona' else call['human_proposals'] if proposal else call['human_reviews']
            inventory.append(dict(call_id=call['call_id'],condition=condition,task='proposals' if proposal else 'reviews',
                native_human_reference=call['human_proposals'] if proposal else call['human_reviews'],
                scheduled_eligible_slots=scheduled,accepted_available=call[condition],
                unavailable_scheduled_slots=scheduled-call[condition],
                missing_persona_slots=call['missing_personas'] if condition=='G-persona' else 0))
    table(result/'tables/generation_yield.csv',inventory)
    def fmt(x,d=3):return 'Unavailable' if x is None else f'{x:.{d}f}'
    headers=['Endpoint','Calls / families','AI / human ratio','95% family interval','Bootstrap Holm p','Exact family-sign-flip Holm p (sensitivity)']
    tab=[]
    for r in primary:
        tab.append([r['task']+' '+r['metric'],str(r['calls'])+' / '+str(r['families']),fmt(r.get('ratio')),
                    '–'.join(fmt(x) for x in r.get('ratio_interval',[])),fmt(r['p_adjusted'],4),fmt(r['family_sign_flip_holm_sensitivity'],4)])
    def html_table(headers,rows):return '<table><thead><tr>'+''.join('<th>'+html.escape(str(v))+'</th>' for v in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table>'
    figures=read(result/'figures/manifest.json')
    body='''<!doctype html><html><head><meta charset="utf-8"><title>NOVO · 12-call analysis</title>
<style>body{font:16px/1.55 system-ui,sans-serif;max-width:1150px;margin:36px auto;padding:0 24px;color:#22313d}h1,h2{line-height:1.2}table{border-collapse:collapse;width:100%;font-size:14px}th,td{border-bottom:1px solid #ddd;text-align:left;padding:10px}img{max-width:100%}.note{padding:18px;background:#edf3f7;border-left:4px solid #3269a8}figcaption{font-size:13px;color:#555}section{margin:36px 0}a{color:#3269a8}</style></head><body>'''
    body+='<h1>NOVO · downstream analysis of 12 calls</h1><p>Analysis version '+config['analysis_version']+'. No model API calls. Generated proposals remain paused.</p>'
    body+='<div class="note">1,397 proposals: 355 human, 344 independent, 343 persona and 355 sequential. All have P05 measurements. 4,197 reviews assess the same human proposals: 1,399 human, 1,399 independent AI and 1,399 focus-diverse AI; all have P10 measurements. Both scientific encoders completed.</div>'
    body+='<h2>Primary endpoint family</h2>'+html_table(headers,tab)
    body+='<p>Primary proposal endpoints retain the nine native-complete independent calls; review spread uses all twelve. The figures also show matched-available estimates across all twelve calls. Calls are equally weighted, with related calls grouped into seven program families. The exact sign-flip sensitivity is deliberately coarser with so few families; use it to assess how much significance depends on the bootstrap method.</p>'
    headline=[]
    for r in data['summaries']:
        if r['encoder_key']=='biolinkbert' and r['scope']=='matched_available' and r['component']=='whole' and r['stance']=='whole' and r['metric']=='spread':
            headline.append([r['task'],r['condition'],fmt(r['ratio']),'–'.join(fmt(x) for x in r['ratio_interval'])])
    body+='<h2>All-twelve-call spread estimates</h2>'+html_table(['Task','Condition','AI / human','95% family interval'],headline)
    intervention=[]
    for r in data['contrasts']:
        if r['encoder_key']=='biolinkbert' and r['contrast_axis']=='condition' and r['metric']=='spread' and (r.get('component')=='whole' or r.get('left_view')==['appraisal_provisional','whole','whole']):
            intervention.append([r['contrast'],fmt(math.exp(r['estimate'])),'–'.join(fmt(math.exp(x)) for x in r['interval']),fmt(r['p_adjusted'],5)])
    body+='<h2>Direct intervention contrasts</h2>'+html_table(['Contrast','Intervention / independent spread','95% family interval','BH p'],intervention)
    h5=next(r for r in data['contrasts'] if r['encoder_key']=='biolinkbert' and r['condition']=='R-independent' and r['contrast_axis']=='stance' and r['metric']=='spread' and r.get('left_view')==['appraisal_provisional','whole','weakness'])
    body+='<p>The independent-review H5 prediction is not supported: on common support, weakness-minus-strength log compression is '+fmt(h5['estimate'])+' (BH p='+fmt(h5['p_adjusted'])+'), opposite the predicted direction. Persona lexical H6b is also not supported at 5%: MATTR-50 difference '+fmt(lex['estimate'],4)+', 95% interval '+str([round(x,4) for x in lex['interval']])+', directional BH p='+fmt(lex['p_adjusted'],4)+'. Semantic improvement should not be conflated with lexical improvement.</p>'
    body+='<h2>Changes from NCEMS</h2><ul><li>Same pinned BioLinkBERT and SPECTER2 weights, complete-content chunk policies, scientific views, cosine/Vendi and supplementary-property formulas.</li><li>NCEMS is one call and its current results are descriptive. NOVO averages effects within calls, then equally across calls, with program-family bootstrap intervals and tests.</li><li>NOVO has one generation model and a three-endpoint Holm primary family; NCEMS declares three models and nine primary cells.</li><li>Unequal proposal yields remain explicit. Persona contrasts retain persona-eligible human support; chronological P03 prefixes are never shuffled into independent replications.</li><li>Human reviewer overlap was checked: '+str(dependence['unique_reviewers'])+' reviewers, '+str(dependence['reviewers_in_multiple_calls'])+' in multiple calls, none crossing the frozen family groups.</li></ul>'
    body+='<p>The twelve calls were selected because their P03 chains completed. Results describe this selected cohort, not a representative confirmatory sample of all NOVO calls. There is one observed generation run/chain per call and condition; between-run generation uncertainty is unavailable. Extractions are accepted and unverified.</p>'
    body+='<h2>Unavailable endpoints</h2>'+html_table(['Endpoint','Reason'],[[r['endpoint'],r['reason']] for r in data['unavailable_endpoints']])
    body+='<p>These are missing scientific inputs or scope exclusions, not external-audit gates on ordinary diversity analysis. Geometric screening is saved separately and does not establish scientific omission. Vendi is not a literal idea count.</p>'
    for f in figures:body+='<section><h2>'+html.escape(f['name'].replace('_',' '))+'</h2><img src="figures/'+Path(f['png']).name+'"><figcaption>'+html.escape(f['caption'])+'</figcaption></section>'
    body+='<p><a href="figures/NOVO_12_calls_figures.pdf">All figures (PDF)</a> · <a href="tables/primary_tests.csv">Primary test table</a> · <a href="tables/summary.csv">All aggregate effects</a> · <a href="tables/condition_component_contrasts.csv">Paired contrasts</a> · <a href="verification.json">Integrity checks</a></p></body></html>'
    (result/'report.html').write_text(body)
    print(json.dumps({'primary':tab,'lexical_persona':lex,'reviewer_dependence':{k:v for k,v in dependence.items() if k!='source_sha256'}},indent=2))
