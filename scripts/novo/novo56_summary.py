"""Add sample-size denominators and the 56-call sensitivity analyses."""
from collections import defaultdict
import math

import numpy as np

import analyze_remaining_reviews as review_run
from NOVO.cohort_analysis import G, R, infer, read, table, write
from NOVO.cohort_figures import csvrows
from NOVO.diversity_inference import adjust_pvalues


METRIC_KEYS = ('encoder_key','task','condition','representation','component','stance','metric','effect_type')
CONTRAST_KEYS = ('encoder_key','task','condition','contrast_axis','contrast','metric','component','stance','left_view','right_view')


def key(row, fields):
    return tuple(tuple(row[k]) if isinstance(row.get(k),list) else row.get(k) for k in fields)


def groups(rows, fields):
    grouped=defaultdict(list)
    for row in rows:
        grouped[key(row,fields)].append(row)
    return grouped


def add_support(out, rows):
    calls=set(out['call_ids'])
    supported=[r for r in rows if r['call_id'] in calls and r.get('effect') is not None]
    assert len(supported)==len(calls)
    field, unit=('target_n','human-proposal review panels') if out.get('task')=='reviews' else ('matched_n','matched proposals per group, summed over calls')
    sizes=[r.get(field) for r in supported]
    out['sample_n']=sum(sizes) if sizes and all(isinstance(n,int) for n in sizes) else None
    out['sample_unit']=unit if out['sample_n'] is not None else None
    return supported


def linked_review_sensitivity(out, supported, config):
    if out.get('task')!='reviews':return
    linked=config['review_linked_call_families']
    fit=infer([{**r,'family_id':linked[r['call_id']]} for r in supported],config)
    out['reviewer_linked_families']=fit.get('families')
    out['reviewer_linked_interval']=fit['interval']
    out['reviewer_linked_p']=fit['p']
    out['reviewer_linked_sign_flip_p']=fit['family_sign_flip_p_sensitivity']
    if out.get('effect_type')=='log_ratio' and fit['interval'] is not None:
        out['reviewer_linked_ratio_interval']=[math.exp(x) for x in fit['interval']]


def add_lexical_persona(data, config, result):
    from statistics import mean
    rows=groups(csvrows(result/'tables/lexical_controls.csv'),('call_id','task','condition'))
    contrasts=[]
    for cid in config['calls']:
        values=[[r['mattr50'] for r in rows[cid,'proposals',condition] if r.get('mattr50') is not None]
                for condition in ('G-persona','G-independent')]
        contrasts.append(dict(call_id=cid,family_id=config['call_families'][cid],effect=mean(values[0])-mean(values[1]) if all(values) else None))
    lex=infer(contrasts,config)
    samples_by_family=defaultdict(list)
    for row in contrasts:
        if row['effect'] is not None:samples_by_family[row['family_id']].append(row['effect'])
    arrays=[np.asarray(x) for _,x in sorted(samples_by_family.items())]
    rng=np.random.default_rng(config['seed'])
    chosen=rng.integers(0,len(arrays),size=(config['bootstrap_draws'],len(arrays)))
    sums=np.array([a.sum() for a in arrays]); sizes=np.array([len(a) for a in arrays])
    samples=sums[chosen].sum(axis=1)/sizes[chosen].sum(axis=1)
    obs=lex['estimate']
    lex.update(task='proposals',encoder_key='text',condition='G-persona',contrast_axis='condition',
        contrast='G-persona minus G-independent',component='whole',stance='whole',metric='mattr50_difference',
        p_two_sided=lex['p'],p=(1+int((samples-obs>=obs-1e-15).sum()))/(len(samples)+1),
        test_direction='greater',multiplicity_family='persona',correction='bh')
    data['contrasts']=[r for r in data['contrasts'] if r.get('metric')!='mattr50_difference']+[lex]
    family=[r for r in data['contrasts'] if r['multiplicity_family']=='persona']
    for row, adjusted in zip(family,adjust_pvalues([r['p'] for r in family],method='bh')):
        row.update(p_adjusted=adjusted,family_size=len(family))
    table(result/'tables/lexical_persona_call_effects.csv',contrasts)


def augment_summary(config,prep,result):
    data=read(result/'synthesis.json')
    table_root=result/'tables'
    effects=csvrows(table_root/'call_effects.csv')
    by_metric=groups(effects,METRIC_KEYS)
    by_contrast=groups(csvrows(table_root/'call_contrasts.csv'),CONTRAST_KEYS)
    for rows, lookup, fields in ((data['summaries'],by_metric,METRIC_KEYS),(data['contrasts'],by_contrast,CONTRAST_KEYS)):
        for row in rows:
            supported=add_support(row,lookup[key(row,fields)])
            linked_review_sensitivity(row,supported,config)
    primary=[row for row in data['summaries'] if row['primary']]
    assert len(primary)==3
    for row,p in zip(primary,adjust_pvalues([r['family_sign_flip_p_sensitivity'] for r in primary],method='holm',family_size=3)):
        row['family_sign_flip_holm_sensitivity']=p
    pvals=[r['reviewer_linked_sign_flip_p'] if r['task']=='reviews' else r['family_sign_flip_p_sensitivity'] for r in primary]
    for row,p in zip(primary,adjust_pvalues(pvals,method='holm',family_size=3)):
        row['dependence_sensitivity_holm_p']=p
    complete={r['call_id'] for r in data['coverage'] if r['p03_complete']}
    sensitivity=[]
    for row in data['summaries']:
        if row['task']!='proposals' or row['condition']!='G-sequential-different' or row['component']!='whole' or row['metric'] not in ('spread','vendi_q1'):
            continue
        selected=[r for r in by_metric[key(row,METRIC_KEYS)] if r['call_id'] in complete]
        item={**dict(zip(METRIC_KEYS,key(row,METRIC_KEYS))),**infer(selected,config),'scope':'complete_p03_only'}
        add_support(item,selected)
        item['ratio']=math.exp(item['estimate']);item['ratio_interval']=[math.exp(x) for x in item['interval']]
        sensitivity.append(item)
    geometry=[]
    for item in read(result/'geometric_screening.json'):
        points=item.get('rows',[])
        if not points:continue
        x=np.array([p['peripherality'] for p in points]);y=np.array([p['excess_omission'] for p in points]);cid=item['call_id']
        geometry.append(dict(call_id=cid,family_id=config['call_families'][cid],encoder_key=item['encoder_key'],condition=item['condition'],
            effect=float(y.mean()),peripherality_slope=float(np.polyfit(x,y,1)[0]) if len(x)>2 and np.std(x)>1e-12 else None,
            target_n=len(points),threshold=item['threshold'],interpretation='Geometric screening using a human-calibrated threshold.'))
    geometry_summary=[]
    for (enc,condition),rows in groups(geometry,('encoder_key','condition')).items():
        geometry_summary.append(dict(encoder_key=enc,condition=condition,endpoint='excess_geometric_misses',
                                     sample_n=sum(r['target_n'] for r in rows),**infer(rows,config)))
    curves=csvrows(table_root/'accumulation_curves.csv')
    by_curve=groups(curves,('encoder_key','condition','call_id'))
    crossing=[]
    for (enc,condition,cid),rows in by_curve.items():
        if condition=='human':continue
        reached=[r['m'] for r in rows if r['vendi_q1']>=r['human_full_vendi']-1e-12]
        last=max(rows,key=lambda r:r['m'])
        crossing.append(dict(encoder_key=enc,condition=condition,call_id=cid,last_n=last['m'],
               last_vendi=last['vendi_q1'],human_full_vendi=last['human_full_vendi'],first_crossing=min(reached) if reached else None))
    attention=review_run.attention_effects([r for r in csvrows(table_root/'component_presence_review_attention.csv') if r['task']=='reviews'])
    data.update(p03_complete_chain_sensitivity=sensitivity,geometric_screening_summary=geometry_summary,
                volume_crossing_summary=[dict(encoder_key=k[0],condition=k[1],calls=len(v),crossings=sum(r['first_crossing'] is not None for r in v))
                  for k,v in groups(crossing,('encoder_key','condition')).items()],
                reviewer_dependence=read(review_run.RESULT/'reviewer_dependence.json')['56_calls'],
                analysis_scope='All 56 bulk calls, matched available data, with native-complete P01 and complete-chain P03 sensitivities. Sample sizes describe contributing call or target support.')
    add_lexical_persona(data,config,result)
    write(result/'synthesis.json',data)
    for filename, rows in [('summary',data['summaries']),('condition_component_contrasts',data['contrasts']),('primary_tests',primary),
                           ('p03_complete_chain_sensitivity',sensitivity),('geometric_screening_call_effects',geometry),
                           ('volume_crossings',crossing),('review_attention_call_means',attention)]:
        table(table_root/f'{filename}.csv',rows)
    print(f'Summarized {len(data["completed_call_encoder_pairs"])} call/encoder pairs',flush=True)
