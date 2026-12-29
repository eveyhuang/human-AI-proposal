"""Offline multi-call analysis using the NCEMS metric and measurement contracts.

Calls, not proposals, reviews, matched draws or chain slots, are replication
units. Related calls remain together in the declared family bootstrap.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from itertools import product, combinations
import csv
import hashlib
import json
import math
from pathlib import Path
import random
import re

COMPONENTS=['research_question','hypothesis','methods','datasets','contribution']
G=['G-independent','G-sequential-different','G-persona']
R=['R-independent','R-focus-diverse']


def read(path): return json.loads(Path(path).read_text())


def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2))
    tmp.replace(path)


def table(path,rows):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fields=list(dict.fromkeys(k for r in rows for k in r))
    with path.open('w') as f:
        w=csv.DictWriter(f,fields);w.writeheader()
        for row in rows:w.writerow({k:json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in row.items()})


def exact_family_sign_flip(rows):
    """Sensitivity: symmetric independent family contributions, equal-call mean."""
    groups=defaultdict(list)
    for r in rows:
        if r.get('effect') is not None:groups[r['family_id']].append(r['effect'])
    sums=[sum(v) for v in groups.values()]
    if len(sums)<2:return None
    observed=abs(sum(sums));null=[abs(sum(v*s for v,s in zip(sums,sign))) for sign in product([-1,1],repeat=len(sums))]
    return sum(x>=observed-1e-12 for x in null)/len(null)


def infer(rows,config):
    from .diversity_inference import family_bootstrap
    valid=[r for r in rows if r.get('effect') is not None and math.isfinite(r['effect'])]
    result=family_bootstrap(valid,draws=config['bootstrap_draws'],seed=config['seed'])
    result['family_sign_flip_p_sensitivity']=exact_family_sign_flip(valid)
    result['sign_flip_assumption']='Independent families with symmetric null family contributions; sensitivity, not an additional confirmatory test.'
    result['call_ids']=[r['call_id'] for r in valid]
    result['interpretation']=config.get('inference_interpretation', 'Selected complete-chain cohort; development/observed-output inference with few families.')
    return result


def _compare_values(h,a,metric):
    from .diversity_inference import set_metrics
    hv=set_metrics(h)[metric];av=set_metrics(a)[metric]
    return math.log(av/hv) if hv>0 and av>0 else None


def proposal_condition_contrasts(records,sources,config,cid,encoder):
    """Same-size, same-human-support intervention effects; slots are not pairs."""
    from .diversity_inference import set_metrics
    from NCEMS.inference import support_hash
    by=defaultdict(list)
    for row in records:
        if row['presence_state']=='present':by[(row['component'],row['condition'])].append(row)
    eligible={r['matched_human_proposal_uid'] for r in sources if r['condition']=='G-persona'}
    output=[];registry={}
    for component in ['whole',*COMPONENTS]:
        for condition in G[1:]:
            h=sorted(by[(component,'human')],key=lambda r:r['sample_uid'])
            if condition=='G-persona':h=[r for r in h if r['sample_uid'] in eligible]
            a=sorted(by[(component,'G-independent')],key=lambda r:r['sample_uid'])
            b=sorted(by[(component,condition)],key=lambda r:r['sample_uid'])
            m=min(len(h),len(a),len(b));rng=random.Random(support_hash([config['seed'],cid,component,condition]))
            draws=config['matching_draws'] if any(len(x)>m for x in [h,a,b]) else 1
            values=defaultdict(list);members=[]
            if m>=2:
                for _ in range(draws):
                    hs,aa,bb=[rng.sample(x,m) for x in (h,a,b)]
                    hv,av,bv=[set_metrics([r['vector'] for r in x]) for x in (hs,aa,bb)]
                    members.append({k:[r['sample_uid'] for r in x] for k,x in [('human',hs),('independent',aa),('intervention',bb)]})
                    for metric in ('spread','vendi_q1'):
                        values[metric].append(math.log(bv[metric]/av[metric]) if min(hv[metric],av[metric],bv[metric])>0 else None)
            sh=support_hash(members);registry[sh]=members
            for metric in ('spread','vendi_q1'):
                v=values[metric];effect=sum(v)/len(v) if v and all(x is not None for x in v) else None
                output.append(dict(call_id=cid,family_id=config['call_families'][cid],encoder_key=encoder,
                    task='proposals',condition=condition,contrast=condition+' minus G-independent',
                    component=component,stance='whole',metric=metric,effect=effect,matched_n=m,
                    support_hash=sh,draw_count=draws,draw_effects=v,
                    support_policy='persona_eligible_human_reference' if condition=='G-persona' else 'matched_available_same_human_reference',
                    effect_type='difference_of_log_ratios',contrast_axis='condition'))
    return output,registry


def component_omnibus_inputs(records,config,cid,encoder):
    """All five components use identical proposal members in each draw."""
    from .diversity_inference import set_metrics
    from NCEMS.inference import support_hash
    idx={(r['sample_uid'],r['component']):r for r in records if r['presence_state']=='present'}
    output=[]
    for condition in G:
        pools=[]
        for origin,cond in [('human','human'),('ai',condition)]:
            ids={r['sample_uid'] for r in records if r['condition']==cond}
            pools.append(sorted(uid for uid in ids if all((uid,c) in idx for c in COMPONENTS)))
        n=min(map(len,pools));effects=[];members=[]
        rng=random.Random(support_hash([config['seed'],cid,condition,'omnibus']))
        if n>=2:
            for _ in range(config['matching_draws'] if any(len(x)>n for x in pools) else 1):
                h,a=[rng.sample(x,n) for x in pools];members.append({'human':h,'ai':a})
                effects.append([_compare_values([idx[(u,c)]['vector'] for u in h],[idx[(u,c)]['vector'] for u in a],'spread') for c in COMPONENTS])
        good=effects and all(v is not None for row in effects for v in row)
        output.append(dict(call_id=cid,family_id=config['call_families'][cid],encoder_key=encoder,
                           condition=condition,matched_n=n,components=COMPONENTS,
                           effects=[sum(x[i] for x in effects)/len(effects) for i in range(5)] if good else None,
                           sampled_members=members))
    return output


def auxiliary(proposal_records,review_records,sources,review_sources,config,cid,encoder):
    """Observed prefix curves, lexical controls, and disjoint geometric screening."""
    import numpy as np
    from .diversity_inference import set_metrics
    from NCEMS.coverage import calibrate_threshold,geometric_omission
    from NCEMS.inference import support_hash
    whole=[r for r in proposal_records if r['component']=='whole' and r['presence_state']=='present']
    groups={c:sorted([r for r in whole if r['condition']==c],key=lambda r:(r.get('slot_index') or 0,r['sample_uid'])) for c in ['human',*G]}
    curves=[];geometry=[];lexical=[]
    for c,rows in groups.items():
        if len(rows)<2:continue
        native_target=set_metrics([r['vector'] for r in groups['human']])['vendi_q1']
        for m in sorted(set([2,*range(5,len(rows)+1,5),len(rows)])):
            if m>len(rows):continue
            rng=random.Random(support_hash([config['seed'],cid,c,m,'curve']))
            samples=[rows[:m]] if c=='G-sequential-different' else [rng.sample(rows,m) for _ in range(32 if m<len(rows) else 1)]
            vals=[set_metrics([r['vector'] for r in sample]) for sample in samples]
            curves.append(dict(call_id=cid,encoder_key=encoder,condition=c,m=m,
                spread=float(np.mean([v['spread'] for v in vals])),vendi_q1=float(np.mean([v['vendi_q1'] for v in vals])),
                vendi_range=np.quantile([v['vendi_q1'] for v in vals],[.025,.975]).tolist(),
                human_full_vendi=native_target,interpretation='chronological_P03_prefix' if c=='G-sequential-different' else 'descriptive_random_rarefaction',
                sample_ids=[[r['sample_uid'] for r in x] for x in samples]))
    n=len(groups['human']);cal=max(2,n//4);ref=max(2,n//3)
    threshold=calibrate_threshold(groups['human'],calibration_n=cal,reference_n=ref,seed=config['seed'])
    if threshold:
        for c in G:
            value=geometric_omission(groups['human'],groups[c],calibration_n=cal,reference_n=ref,
                threshold=threshold['threshold'],threshold_provenance=threshold['threshold_provenance'],seed=config['seed'])
            geometry.append(dict(call_id=cid,encoder_key=encoder,condition=c,**value))
    # Fixed-window lexical diversity avoids treating longer generated texts as richer.
    for task,records in [('proposals',sources),('reviews',review_sources)]:
        for row in records:
            record=row['measurement']
            text=(record.get('analysis_views',{}).get('abstract') or '') if task=='proposals' else '\n'.join(c.get('appraisal_text','') for c in record.get('claims',[]) if isinstance(c,dict))
            words=re.findall(r"\b[^\W\d_]+(?:['’-][^\W\d_]+)*\b",text.lower(),flags=re.UNICODE)
            mattr=float(np.mean([len(set(words[i:i+50]))/50 for i in range(len(words)-49)])) if len(words)>=50 else None
            lexical.append(dict(call_id=cid,family_id=config['call_families'][cid],task=task,
                source_uid=row['source_uid'],proposal_uid=row['proposal_uid'],condition=row['condition'],
                words=len(words),mattr50=mattr,scientific_validation='accepted_unverified'))
    return dict(curves=curves,geometric_screening=geometry,lexical=lexical)


def analyze(config,prep,result,*,include_reviews=True):
    from NCEMS.facets import compute,normalize_records,direct_contrasts
    for encoder in config['encoders']:
        for cid in config['calls']:
            destination=result/'calls'/cid/encoder/'analysis.json'
            if destination.exists() and read(destination).get('cohort_engine_version')==2:continue
            files=[prep/cid/encoder/(kind+'_embeddings.json') for kind in (('proposal','review') if include_reviews else ('proposal',))]
            if not all(p.exists() for p in files):continue
            print('Analyze',cid,encoder,flush=True)
            proposal=normalize_records(read(files[0]))
            review=normalize_records(read(files[1])) if include_reviews else []
            # Literal supplementary labels retain full presence tables. Primary
            # scientific facet families follow the same five NCEMS components.
            p=[r for r in proposal if r['component'] in ['whole',*COMPONENTS]]
            r=[r for r in review if r['component'] in ['whole',*COMPONENTS] and r['stance'] in ['whole','strength','weakness']]
            settings={**config,'include_contrasts':False,'primary_encoder':'biolinkbert'}
            settings['matching_draws']=config.get('facet_matching_draws',32)
            facets=compute(p+r,config=settings)
            for name in ('metric_rows','presence','attention'):
                for row in facets[name]:row.update(call_id=cid,family_id=config['call_families'][cid])
            review_contrasts=direct_contrasts(r,config={**settings,'metrics':['spread','vendi_q1']},registry=facets['support_registry'])
            for row in review_contrasts:row.update(call_id=cid,family_id=config['call_families'][cid])
            sources=read(prep/cid/'proposal_measurements.json')
            review_sources=read(prep/cid/'review_measurements.json') if include_reviews else []
            contrasts,registry=proposal_condition_contrasts(p,sources,config,cid,encoder)
            facets['support_registry'].update(registry)
            facets['contrasts']=contrasts+review_contrasts
            facets['omnibus_inputs']=component_omnibus_inputs(p,config,cid,encoder)
            for omnibus in facets['omnibus_inputs']:
                if omnibus['effects'] is None:continue
                for i,j in combinations(range(5),2):
                    facets['contrasts'].append(dict(call_id=cid,family_id=config['call_families'][cid],
                        encoder_key=encoder,task='proposals',condition=omnibus['condition'],
                        contrast_axis='component',contrast=COMPONENTS[i]+' minus '+COMPONENTS[j],
                        metric='spread',effect=omnibus['effects'][i]-omnibus['effects'][j],
                        matched_n=omnibus['matched_n'],support_policy='same_members_all_five_components',
                        interpretation='Pairwise interpretation gated by corresponding component omnibus.'))
            # Prespecified length-overlap sensitivity uses source text lengths,
            # never distances/effects, to define support. Same P05 representation.
            source_by={s['source_uid']:s for s in sources}
            word_count={uid:len((s['measurement'].get('analysis_views',{}).get('abstract') or '').split()) for uid,s in source_by.items()}
            import numpy as np
            from NCEMS.facets import _compare
            whole=[x for x in p if x['component']=='whole' and x['presence_state']=='present']
            h=[x for x in whole if x['origin']=='human'];length_rows=[]
            for condition in G:
                a=[x for x in whole if x['condition']==condition]
                if not h or not a:continue
                hq=np.quantile([word_count[x['sample_uid']] for x in h],[.1,.9]);aq=np.quantile([word_count[x['sample_uid']] for x in a],[.1,.9])
                lo,hi=max(hq[0],aq[0]),min(hq[1],aq[1])
                hh=[x for x in h if lo<=word_count[x['sample_uid']]<=hi];aa=[x for x in a if lo<=word_count[x['sample_uid']]<=hi]
                meta=dict(call_id=cid,family_id=config['call_families'][cid],task='proposals',encoder_key=encoder,
                    condition=condition,model='gemini-4-carbon',replicate=1,target_uid=None,
                    component='whole',stance='whole',representation='scientific_abstract_v1',word_window=[float(lo),float(hi)])
                length_rows+=_compare(hh,aa,meta,{**settings,'metrics':['spread','vendi_q1']},facets['support_registry'],support_mode='length_overlap_q10_q90')
            facets['length_sensitivity']=length_rows
            facets.update(auxiliary(p,r,sources,review_sources,config,cid,encoder))
            facets['all_view_presence']=[{k:v for k,v in row.items() if k in ('sample_uid','call_id','family_id','condition','component','stance','presence_state','encoder_key','task','target_uid')} for row in proposal+review]
            facets['source_embedding_hashes']={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
            facets['cohort_engine_version']=2
            write(destination,facets)
            print('Saved analysis',cid,encoder,len(facets['metric_rows']),flush=True)


def synthesize(config,prep,result):
    from .diversity_inference import adjust_pvalues,joint_component_test
    import numpy as np
    coverage={r['call_id']:r for r in read(prep/'coverage.json')}
    call_rows=[];contrast_rows=[];omnibus_inputs=[];presence=[];curves=[];geometry=[];lexical=[];length_rows=[]
    available=[]
    for cid in config['calls']:
        for encoder in config['encoders']:
            p=result/'calls'/cid/encoder/'analysis.json'
            if not p.exists():continue
            data=read(p)
            if not data.get('persona_reference_reconciled'):
                data=reconcile_persona_reference(data,config,prep,cid,encoder)
                write(p,data)
            available.append([cid,encoder])
            call_rows += [r for r in data['metric_rows'] if r.get('target_uid') is None]
            contrast_rows += [r for r in data['contrasts'] if r.get('target_uid') is None]
            omnibus_inputs += data['omnibus_inputs'];presence+=data['presence'];curves+=data['curves'];geometry+=data['geometric_screening']
            length_rows+=data.get('length_sensitivity',[])
            if encoder=='biolinkbert':lexical+=data['lexical']
    keys=['encoder_key','task','condition','representation','component','stance','metric','effect_type']
    grouped=defaultdict(list)
    for row in call_rows:grouped[tuple(row.get(k) for k in keys)].append(row)
    summaries=[]
    for key,rows in grouped.items():
        meta=dict(zip(keys,key));scopes=['matched_available']
        isprimary=meta['encoder_key']=='biolinkbert' and meta['condition'] in ['G-independent','R-independent'] and meta['component']=='whole' and meta['stance']=='whole' and (meta['metric']=='spread' or meta['task']=='proposals' and meta['metric']=='vendi_q1')
        if isprimary:scopes.append('primary_native_complete')
        for scope in scopes:
            eligible=rows
            if scope=='primary_native_complete' and meta['task']=='proposals':
                eligible=[r for r in rows if coverage[r['call_id']]['G-independent']==coverage[r['call_id']]['human_proposals']
                          and r.get('human_present_n')==r.get('human_native_n')==r.get('ai_present_n')==r.get('ai_native_n')]
            summary={**meta,'scope':scope,**infer(eligible,config)}
            summary['primary']=scope=='primary_native_complete'
            summary['p_adjusted']=None
            if summary['primary']:summary['multiplicity_family']='primary_three';summary['correction']='holm'
            else:summary['multiplicity_family']=meta['task']+'_facets_secondary';summary['correction']='bh'
            if meta['effect_type']=='log_ratio' and summary['estimate'] is not None:
                summary['ratio']=math.exp(summary['estimate']);summary['ratio_interval']=[math.exp(v) for v in summary['interval']]
            summaries.append(summary)
    primary=[r for r in summaries if r['primary']]
    for row,p in zip(primary,adjust_pvalues([r['p'] for r in primary],method='holm',family_size=3)):row['p_adjusted']=p
    families=defaultdict(list)
    for row in summaries:
        if not row['primary']:families[row['multiplicity_family']].append(row)
    for rows in families.values():
        for row,p in zip(rows,adjust_pvalues([r['p'] for r in rows],method='bh')):row['p_adjusted']=p
    ck=['encoder_key','task','condition','contrast_axis','contrast','metric','component','stance','left_view','right_view']
    groups=defaultdict(list)
    for row in contrast_rows:groups[tuple(tuple(row[k]) if isinstance(row.get(k),list) else row.get(k) for k in ck)].append(row)
    contrasts=[]
    for key,rows in groups.items():
        meta=dict(zip(ck,key));out={**meta,**infer(rows,config)}
        out['multiplicity_family']=('persona' if meta['condition']=='G-persona' and meta['contrast_axis']=='condition' else 'sequential' if meta['condition']=='G-sequential-different' and meta['contrast_axis']=='condition' else 'review_focus' if meta['contrast_axis']=='condition' else meta['task']+'_'+str(meta['contrast_axis']))
        contrasts.append(out)
    families=defaultdict(list)
    for row in contrasts:families[row['multiplicity_family']].append(row)
    for rows in families.values():
        for row,p in zip(rows,adjust_pvalues([r['p'] for r in rows],method='bh')):row.update(p_adjusted=p,correction='bh')
    omnibus=[]
    for encoder in config['encoders']:
        for condition in G:
            rows=[r for r in omnibus_inputs if r['encoder_key']==encoder and r['condition']==condition and r['effects'] is not None]
            c=np.zeros((4,5));c[:,0]=-1;c[:,1:]=np.eye(4)
            out=joint_component_test(rows,c,draws=config['bootstrap_draws'],seed=config['seed'])
            omnibus.append(dict(encoder_key=encoder,condition=condition,components=COMPONENTS,**out))
    for row,p in zip(omnibus,adjust_pvalues([r['p'] for r in omnibus],method='bh')):row['p_adjusted']=p
    # Pairwise proposals are reported completely, with an explicit omnibus gate.
    for row in contrasts:
        if row['task']=='proposals' and row['contrast_axis']=='component':
            gate=next(x for x in omnibus if x['condition']==row['condition'] and x['encoder_key']==row['encoder_key'])
            row['omnibus_gate_passed']=gate.get('p_adjusted') is not None and gate['p_adjusted']<.05
    lengths=[]
    for encoder in config['encoders']:
        for condition in G:
            for metric in ['spread','vendi_q1']:
                rows=[r for r in length_rows if (r['encoder_key'],r['condition'],r['metric'])==(encoder,condition,metric)]
                lengths.append(dict(encoder_key=encoder,condition=condition,metric=metric,**infer(rows,config)))
    # Lexical tests use per-target differences first for reviews, then calls.
    lexical_effects=[]
    for cid in config['calls']:
        for task,conditions in [('proposals',G),('reviews',R)]:
            source=[r for r in lexical if r['call_id']==cid and r['task']==task and r['mattr50'] is not None]
            for condition in conditions:
                hs=[r for r in source if r['condition']=='human'];aa=[r for r in source if r['condition']==condition]
                if task=='proposals':
                    vals=[np.mean([r['mattr50'] for r in aa])-np.mean([r['mattr50'] for r in hs])] if aa and hs else []
                else:
                    targets=set(r['proposal_uid'] for r in hs)&set(r['proposal_uid'] for r in aa)
                    vals=[np.mean([r['mattr50'] for r in aa if r['proposal_uid']==t])-np.mean([r['mattr50'] for r in hs if r['proposal_uid']==t]) for t in targets]
                lexical_effects.append(dict(call_id=cid,family_id=config['call_families'][cid],task=task,condition=condition,effect=float(np.mean(vals)) if vals else None))
    lexical_summary=[dict(task=task,condition=c,metric='mattr50_difference',**infer([r for r in lexical_effects if r['task']==task and r['condition']==c],config)) for task,cs in [('proposals',G),('reviews',R)] for c in cs]
    payload=dict(analysis_version=config['analysis_version'],completed_call_encoder_pairs=available,
        expected_call_encoder_pairs=len(config['calls'])*len(config['encoders']),
        summaries=summaries,contrasts=contrasts,component_omnibus=omnibus,coverage=list(coverage.values()),
        length_sensitivity=lengths,lexical_summary=lexical_summary,
        unavailable_endpoints=[
            {'endpoint':'scientific_omission_and_linked_coverage','reason':'No coded/calibrated scientific equivalence matches; geometric screening is separate.'},
            {'endpoint':'literal_idea_census','reason':'No scientific idea type codebook and proposal/type incidence; Vendi is not a literal count.'},
            {'endpoint':'recognition_accuracy_and_unsupported_critique_rate','reason':'No independent reference judgments; attention and stance are descriptive.'},
            {'endpoint':'human_AI_score_AUC_rank_comparison','reason':'NOVO AI score anchors were unverified and AI scores were intentionally null.'},
            {'endpoint':'literature_regions_MeSH_historical_novelty','reason':'NCEMS literature mapping is not a call-specific NOVO reference; no compatible frozen NOVO map.'},
            {'endpoint':'prospective_quality_P14','reason':'Removed from active scope by user.'}])
    for name,rows in [('call_effects',call_rows),('summary',summaries),('condition_component_contrasts',contrasts),('call_contrasts',contrast_rows),('component_presence_review_attention',presence),('lexical_controls',lexical),('lexical_call_effects',lexical_effects),('length_sensitivity_call_effects',length_rows),('accumulation_curves',curves)]:table(result/'tables'/(name+'.csv'),rows)
    write(result/'synthesis.json',payload);write(result/'geometric_screening.json',geometry)
    return payload


def reconcile_persona_reference(data,config,prep,cid,encoder):
    """Use the actual persona-eligible human cohort for residual persona gaps.

    Main human presence denominators still describe all accepted humans; the
    persona-specific human denominator is saved separately rather than duplicated.
    """
    from NCEMS.facets import compute,normalize_records,_compare
    import numpy as np
    sources=read(prep/cid/'proposal_measurements.json')
    eligible={r['matched_human_proposal_uid'] for r in sources if r['condition']=='G-persona'}
    records=normalize_records(read(prep/cid/encoder/'proposal_embeddings.json'))
    records=[r for r in records if r['component'] in ['whole',*COMPONENTS] and
             (r['condition']=='G-persona' or r['origin']=='human' and r['sample_uid'] in eligible)]
    settings={**config,'matching_draws':config.get('facet_matching_draws',32),'include_contrasts':False,'primary_encoder':'biolinkbert'}
    corrected=compute(records,config=settings)
    for row in corrected['metric_rows']:
        row.update(call_id=cid,family_id=config['call_families'][cid],human_reference_policy='persona_eligible_human_sources')
    data['metric_rows']=[r for r in data['metric_rows'] if not(r['task']=='proposals' and r['condition']=='G-persona')]+corrected['metric_rows']
    data['support_registry'].update(corrected['support_registry'])
    data['persona_reference_presence']=[dict(r,call_id=cid,reference_condition='G-persona') for r in corrected['presence'] if r['origin']=='human']
    omnibus=next(r for r in component_omnibus_inputs(records,config,cid,encoder) if r['condition']=='G-persona')
    data['omnibus_inputs']=[r for r in data['omnibus_inputs'] if r['condition']!='G-persona']+[omnibus]
    data['contrasts']=[r for r in data['contrasts'] if not(r['task']=='proposals' and r['condition']=='G-persona' and r['contrast_axis']=='component')]
    if omnibus['effects'] is not None:
        for i,j in combinations(range(5),2):
            data['contrasts'].append(dict(call_id=cid,family_id=config['call_families'][cid],encoder_key=encoder,
                task='proposals',condition='G-persona',contrast_axis='component',contrast=COMPONENTS[i]+' minus '+COMPONENTS[j],
                metric='spread',effect=omnibus['effects'][i]-omnibus['effects'][j],matched_n=omnibus['matched_n'],
                support_policy='same_members_all_five_components_persona_eligible_human',
                interpretation='Pairwise interpretation gated by corresponding component omnibus.'))
    word_count={s['source_uid']:len((s['measurement'].get('analysis_views',{}).get('abstract') or '').split()) for s in sources}
    h=[r for r in records if r['origin']=='human' and r['component']=='whole' and r['presence_state']=='present']
    a=[r for r in records if r['condition']=='G-persona' and r['component']=='whole' and r['presence_state']=='present']
    hq=np.quantile([word_count[x['sample_uid']] for x in h],[.1,.9]);aq=np.quantile([word_count[x['sample_uid']] for x in a],[.1,.9])
    lo,hi=max(hq[0],aq[0]),min(hq[1],aq[1])
    meta=dict(call_id=cid,family_id=config['call_families'][cid],task='proposals',encoder_key=encoder,
        condition='G-persona',model='gemini-4-carbon',replicate=1,target_uid=None,component='whole',stance='whole',
        representation='scientific_abstract_v1',word_window=[float(lo),float(hi)],human_reference_policy='persona_eligible_human_sources')
    sensitivity=_compare([x for x in h if lo<=word_count[x['sample_uid']]<=hi],
        [x for x in a if lo<=word_count[x['sample_uid']]<=hi],meta,{**settings,'metrics':['spread','vendi_q1']},
        data['support_registry'],support_mode='length_overlap_q10_q90')
    data['length_sensitivity']=[r for r in data.get('length_sensitivity',[]) if r['condition']!='G-persona']+sensitivity
    data['persona_reference_reconciled']=True
    return data


def verify(config,prep,result):
    import numpy as np
    from .provenance import canonical_hash
    root=Path(__file__).resolve().parents[2]
    problems=[];counts=Counter()
    for name,digest in read(prep/'source_fingerprints.json').items():
        if hashlib.sha256((root/name).read_bytes()).hexdigest()!=digest:problems.append('Changed source: '+name)
    for cid in config['calls']:
        human_ids={r['proposal_uid'] for r in read(prep/cid/'proposal_measurements.json') if r['origin']=='human'}
        for encoder in config['encoders']:
            for kind in ['proposal','review']:
                path=prep/cid/encoder/(kind+'_embeddings.json')
                if not path.exists():problems.append('Missing embeddings: '+str(path));continue
                rows=read(path);seen=set()
                for row in rows:
                    identity=(row['sample_uid'],row['representation'],row['component'],row['stance'])
                    if identity in seen:problems.append('Duplicate source/view')
                    seen.add(identity)
                    if row['call_id']!=cid:problems.append('Mixed calls')
                    if kind=='review' and row['proposal_uid'] not in human_ids:problems.append('Nonhuman review target')
                    if row['vector'] is not None:
                        v=np.asarray(row['vector'])
                        if not np.isfinite(v).all() or abs(np.linalg.norm(v)-1)>1e-5:problems.append('Invalid vector')
                        if canonical_hash(row['vector'])!=row['provenance']['vector_hash']:problems.append('Vector hash mismatch')
                        counts[encoder+'_present_vectors']+=1
                    else:counts[encoder+'_missing_views']+=1
    summary=read(result/'synthesis.json')
    if len(summary['completed_call_encoder_pairs'])!=24:problems.append('Incomplete call/encoder analyses')
    if len([r for r in summary['summaries'] if r['primary']])!=3:problems.append('Primary family must contain three endpoints')
    coverage={r['call_id']:r for r in read(prep/'coverage.json')}
    for cid in config['calls']:
        for encoder in config['encoders']:
            artifact=result/'calls'/cid/encoder/'analysis.json'
            if not artifact.exists():continue
            analysis=read(artifact)
            if not analysis.get('persona_reference_reconciled'):problems.append('Persona reference not reconciled')
            for row in analysis['metric_rows']:
                if row['task']=='proposals' and row['component']=='whole' and row['stance']=='whole':
                    expected=coverage[cid]['G-persona'] if row['condition']=='G-persona' else coverage[cid]['human_proposals']
                    if row['human_native_n']!=expected:problems.append('Wrong proposal human reference denominator')
                if row.get('target_uid') is None and row.get('supported_target_ids'):
                    if len(row['supported_target_ids'])!=len(set(row['supported_target_ids'])):problems.append('Duplicate target in call effect')
    for row in summary['summaries']:
        if row['primary'] and row.get('calls')!=(9 if row['task']=='proposals' else 12):problems.append('Incorrect primary cohort size')
        if row.get('p_adjusted') is not None and not 0<=row['p_adjusted']<=1:problems.append('Invalid adjusted p value')
    report=dict(valid=not problems,issues=sorted(set(problems)),counts=dict(counts),api_calls=0,
                generation_inputs_unchanged=True if not any('Changed source' in p for p in problems) else False)
    write(result/'verification.json',report);return report


def run(action,config,prep,result):
    if action=='analyze':
        analyze(config,prep,result);synthesize(config,prep,result)
    elif action=='figures':
        from .cohort_figures import build
        build(config,prep,result)
    elif action=='synthesize':synthesize(config,prep,result)
    elif action=='verify':print(json.dumps(verify(config,prep,result),indent=2))
