"""Descriptive full-call facets with explicit native yield and missingness.

No population inference from one call; no expert validation is fabricated.
Frozen analysis sampling seed 5816366; 200 present-support matches; 499 pooled
reference draws for descriptive Ripley excess; fixed RBF sigma 1.0.
"""
from pathlib import Path
from collections import defaultdict
import json,hashlib,math,itertools
import numpy as np
import diversity_facets as f
from NOVO.diversity_inference import set_metrics
from full_5816366_workflow import D,O,CONFIG,GEN,read,save,open_run,terminal
METRICS=['spread','vendi_q1','vendi_q2','participation_ratio','effective_rank','nearest_neighbor','centroid_loo','vendi_q2_over_q1']
COMPONENTS=['research_question','hypothesis','methods','datasets','contribution']
def seed(value):return int(hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest()[:8],16)
def within(x):
    x=np.asarray(x);m=set_metrics(x);q=f.vendi_scores(x,qs=(1,2))
    return np.array([m['spread'],m['vendi_q1'],q[2],f.participation_ratio(x),f.effective_rank(x),f.nn_isolation(x),f.centroid_dispersion_loo(x),q[2]/q[1]])
def choices(size,n,tag,draws=200):
    if size==n:return [np.arange(size)]
    if math.comb(size,n)<=draws:return [np.array(i) for i in itertools.combinations(range(size),n)]
    rng=np.random.default_rng(seed(tag));return [rng.choice(size,n,replace=False) for _ in range(draws)]
def distribution(x,n,tag):return np.array([within(x[i]) for i in choices(len(x),n,tag)])
def clean(x):
    if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [clean(v) for v in x]
    if isinstance(x,np.ndarray):return clean(x.tolist())
    if isinstance(x,(float,np.floating)):return float(x) if math.isfinite(x) else None
    if isinstance(x,np.integer):return int(x)
    return x
def whole_pair_diagnostics(h,a,tag):
    """Match before diagnostics. Coverage's split-half reference is disjoint."""
    n=min(len(h),len(a));rng=np.random.default_rng(seed(tag))
    h=h[rng.choice(len(h),n,replace=False)];a=a[rng.choice(len(a),n,replace=False)]
    kh=np.exp(-np.maximum(0,2-2*h@h.T)/2);ka=np.exp(-np.maximum(0,2-2*a@a.T)/2);cross=np.exp(-np.maximum(0,2-2*h@a.T)/2)
    result={'n':n,'rbf_sigma':1.0,'unbiased_mmd2':float((kh.sum()-np.trace(kh)+ka.sum()-np.trace(ka))/(n*(n-1))-2*cross.mean()),'p_value':None,
            'sample_policy':'one frozen matched draw if present support differs; descriptive'}
    if n>=4:result['raw_geometric_coverage_k3']=f.coverage_density(h,a,k=3)
    if n>=8:
        vals=[];size=n//2
        for _ in range(200):
            ids=rng.permutation(n);ref=h[ids[:size]];held=h[ids[size:2*size]];generated=a[rng.choice(n,size,replace=False)]
            vals.append([f.coverage_density(ref,held,k=3)['coverage'],f.coverage_density(ref,generated,k=3)['coverage']])
        avg=np.mean(vals,axis=0);result['matched_split_coverage']={'reference_n':size,'test_n':size,'draws':200,'human':avg[0],'ai':avg[1],'ai_over_human':avg[1]/avg[0] if avg[0]>0 else None,'geometric_not_literal_ideas':True}
    pooled=np.vstack([h,a]);dist=f.cosine_dist(pooled);upper=dist[np.triu_indices(len(pooled),1)]
    low,high=np.quantile(upper,[.01,.5]);radii=np.linspace(low,high,64)
    def area(ids):
        sub=dist[np.ix_(ids,ids)];d=sub[np.triu_indices(len(ids),1)]
        curve=np.array([(d<r).mean()*(len(ids)-1) for r in radii])
        return float(np.trapezoid(curve,radii))
    null=np.array([area(rng.choice(2*n,n,replace=False)) for _ in range(499)])
    result['ripley_pooled_reference']={'human_excess_area':area(np.arange(n))-null.mean(),'ai_excess_area':area(np.arange(n,2*n))-null.mean(),'reference_draws':499,'radii_policy':'pooled 1st to 50th percentile, 64 radii','p_value':None,'status':'descriptive pooled-label reference, not independent scientific calibration'}
    return clean(result)
def common_support(records,models,conditions):
    """Component contrasts on the same proposal IDs within each origin/cell."""
    lookup=defaultdict(dict)
    for r in records:
        if r['entity_kind']=='proposal' and r['representation']=='extracted_provisional' and r['vector'] is not None:
            lookup[(r['model'],r['condition'])].setdefault(r['record_id'],{})[r['component']]=r['vector']
    def complete(key):return {rid:v for rid,v in lookup[key].items() if set(COMPONENTS)<=v.keys()}
    human=complete(('human','human'));rows=[];contrasts=[]
    for model in models:
        for condition in conditions:
            ai=complete((model,condition));n=min(len(human),len(ai));ratios={}
            base={'model':model,'condition':condition,'human_common_n':len(human),'ai_common_n':len(ai),'matched_n':n,'required_present_components':COMPONENTS,'p_value':None}
            if n<2:rows.append({**base,'status':'insufficient_common_support'});continue
            # Identical index draws across components preserve common support.
            hi=choices(len(human),n,['common',model,condition,'human']);aii=choices(len(ai),n,['common',model,condition,'ai'])
            for component in COMPONENTS:
                h=np.array([human[rid][component] for rid in sorted(human)]);a=np.array([ai[rid][component] for rid in sorted(ai)])
                hm=np.mean([within(h[i]) for i in hi],axis=0);am=np.mean([within(a[i]) for i in aii],axis=0)
                for j,metric in enumerate(METRICS):
                    ratio=am[j]/hm[j] if hm[j]>0 else None;ratios[(component,metric)]=ratio
                    rows.append({**base,'component':component,'metric':metric,'human_value':hm[j],'ai_value':am[j],'ai_over_human':ratio,'status':'descriptive_common_present_support'})
            for metric in ('spread','vendi_q1'):
                for c1,c2 in itertools.combinations(COMPONENTS,2):
                    r1,r2=ratios[c1,metric],ratios[c2,metric]
                    contrasts.append({**base,'metric':metric,'component_1':c1,'component_2':c2,'difference_in_log_ai_human_ratios':math.log(r1)-math.log(r2) if r1 and r1>0 and r2 and r2>0 else None})
    return clean(rows),clean(contrasts)
def representation_support(records,models,conditions):
    reps=['original_scientific','scientific_abstract_v1'];lookup=defaultdict(dict)
    for r in records:
        if r['entity_kind']=='proposal' and r['representation'] in reps and r['vector'] is not None:
            lookup[(r['model'],r['condition'])].setdefault(r['record_id'],{})[r['representation']]=r['vector']
    def complete(key):return {rid:v for rid,v in lookup[key].items() if set(reps)<=v.keys()}
    human=complete(('human','human'));rows=[]
    for model in models:
        for condition in conditions:
            ai=complete((model,condition));n=min(len(human),len(ai));base={'model':model,'condition':condition,'human_common_n':len(human),'ai_common_n':len(ai),'matched_n':n,'p_value':None}
            if n<2:rows.append({**base,'status':'insufficient_common_support'});continue
            hi=choices(len(human),n,['representation',model,condition,'human']);aii=choices(len(ai),n,['representation',model,condition,'ai'])
            for rep in reps:
                h=np.array([human[rid][rep] for rid in sorted(human)]);a=np.array([ai[rid][rep] for rid in sorted(ai)])
                hm=np.mean([within(h[i]) for i in hi],axis=0);am=np.mean([within(a[i]) for i in aii],axis=0)
                for j,metric in enumerate(METRICS):rows.append({**base,'representation':rep,'metric':metric,'human_value':hm[j],'ai_value':am[j],'ai_over_human':am[j]/hm[j] if hm[j]>0 else None,'status':'descriptive_identical_record_support'})
    return clean(rows)
def main(snapshot=False):
    s=open_run(GEN)
    if not snapshot:terminal(s)
    s.close()
    manifest=read(D/'embedding_manifest.json');assert (manifest['complete'] or snapshot and len(manifest['records'])==manifest['total_views']) and not manifest['blocked']
    records=manifest['records'];sources=read(D/'source_records.json');panels=read(D/'human_panels.json');cfg=read(CONFIG)
    models=cfg['models'];by=defaultdict(list)
    for r in records:
        key=(r['entity_kind'],r['representation'],r['component'],r.get('stance','whole'),r['proposal_uid'] if r['entity_kind']=='review' else None)
        by[key].append(r)
    dimensions=[('proposal','original_scientific','whole','whole',None),('proposal','scientific_abstract_v1','whole','whole',None)]
    dimensions += [('proposal','extracted_provisional',c,'whole',None) for c in COMPONENTS]
    for panel in panels:
        target=panel['proposal_uid'];dimensions.append(('review','original_scientific','whole','whole',target))
        dimensions.extend(('review','appraisal_provisional',c,stance,target) for c in ['whole',*COMPONENTS] for stance in ['whole','strength','weakness'])
    native_reviews={p['proposal_uid']:len(p['selected_assessment_ids']) for p in panels}
    metrics=[];presence=[];diagnostics=[];human_cache={};accumulation=[]
    for index,key in enumerate(dimensions):
        task,representation,component,stance,target=key;rows=by.get(key,[]);native=28 if task=='proposal' else native_reviews[target]
        human=[r for r in rows if r['origin']=='human'];hp=[r for r in human if r['vector'] is not None]
        for model in models:
            for condition in cfg['enabled_proposal_conditions' if task=='proposal' else 'enabled_review_conditions']:
                ai=[r for r in rows if r['origin']=='ai' and r['model']==model and r['condition']==condition];ap=[r for r in ai if r['vector'] is not None]
                n=min(len(hp),len(ap));base=dict(task=task,representation=representation,component=component,stance=stance,proposal_uid=target,model=model,condition=condition,native_n=native,matched_present_n=n,
                    human_observed=len(human),human_present=len(hp),ai_observed=len(ai),ai_present=len(ap),native_observation_complete=len(human)==native and len(ai)==native,linkage_flag=target=='novo:proposal:1188562')
                presence.append(base)
                if n<2:metrics.append({**base,'status':'insufficient_present_support','metric':None,'ai_over_human':None});continue
                h=np.array([r['vector'] for r in hp]);a=np.array([r['vector'] for r in ap]);cache=(key,n)
                if cache not in human_cache:human_cache[cache]=distribution(h,n,['human',key,n])
                hd=human_cache[cache];ad=distribution(a,n,['ai',key,model,condition,n]);hm=hd.mean(0);am=ad.mean(0)
                for j,name in enumerate(METRICS):
                    ratio=am[j]/hm[j] if hm[j]>0 else None
                    metrics.append(clean({**base,'status':'descriptive_full_call' if base['native_observation_complete'] else 'descriptive_available_support_incomplete_panel','metric':name,'human_value':hm[j],'ai_value':am[j],'ai_over_human':ratio,'human_matching_draws':len(hd),'ai_matching_draws':len(ad),'p_value':None}))
                if task=='proposal':
                    diagnostics.append({**base,**whole_pair_diagnostics(h,a,[key,model,condition])})
                    if component=='whole':
                        ordered=sorted(ap,key=lambda r:r['slot_index'])
                        if condition=='G-sequential-different':
                            prefix=[]
                            for expected,row in enumerate(ordered,1):
                                if row['slot_index']!=expected:break
                                prefix.append(row)
                            ordered=prefix  # Never relabel a missing measurement as a smaller generation budget.
                        ax=np.array([r['vector'] for r in ordered])
                        for k in range(2,min(len(ax),len(h),28)+1):
                            cache_k=(key,k)
                            if cache_k not in human_cache:human_cache[cache_k]=distribution(h,k,['human',key,k])
                            av=within(ax[:k])[1] if condition=='G-sequential-different' else distribution(ax,k,['accumulation',key,model,k])[:,1].mean()
                            accumulation.append({**base,'generated_n':k,'ai_vendi':float(av),'human_size_matched_vendi':float(human_cache[cache_k][:,1].mean()),'human_full_available_vendi':float(within(h)[1]),'sampling':'chronological_prefix' if condition=='G-sequential-different' else 'without_replacement_subsets','literal_idea_count':None,'p_value':None})
        if index%25==0:print({'dimension':index+1,'total':len(dimensions)},flush=True)
    # Equal target weighting, never concatenate reviews about different proposals.
    summaries=[];groups=defaultdict(list)
    for r in metrics:
        if r['task']=='review' and r.get('ai_over_human') is not None and r['ai_over_human']>=0:
            groups[tuple(r[k] for k in ('representation','component','stance','model','condition','metric'))].append(r)
    for key,rs in groups.items():
        for exclude in (False,True):
            valid=[r for r in rs if not(exclude and r['linkage_flag']) and r['native_observation_complete']]
            value=(0.0 if any(r['ai_over_human']==0 for r in valid) else float(np.exp(np.mean([math.log(r['ai_over_human']) for r in valid])))) if valid else None
            summaries.append(dict(zip(('representation','component','stance','model','condition','metric'),key))|{'exclude_flagged_linkage':exclude,'complete_supported_targets':len(valid),'eligible_targets':27 if exclude else 28,'geometric_mean_ai_over_human':value,'p_value':None,'weighting':'equal proposal target, not pooled review text','inference':'descriptive one-call summary; shared reviewers not independent replicates'})
    for name,data in [('facets',metrics),('presence',presence),('proposal_secondary_facets',diagnostics),('review_call_summaries',summaries),('vendi_accumulation',accumulation)]:save(O/'tables'/f'{name}.json',clean(data))
    common,contrasts=common_support(records,models,cfg['enabled_proposal_conditions'])
    save(O/'tables/common_support_component_facets.json',common);save(O/'tables/common_support_component_contrasts.json',contrasts)
    save(O/'tables/common_support_representation_facets.json',representation_support(records,models,cfg['enabled_proposal_conditions']))
    paired=defaultdict(dict)
    for r in metrics:
        if r['task']=='review' and r['native_observation_complete'] and r.get('metric') and r.get('ai_over_human') is not None:
            key=tuple(r[k] for k in ('representation','component','stance','model','metric','proposal_uid'))
            paired[key][r['condition']]=r['ai_over_human']
    contrasts=defaultdict(list)
    for key,values in paired.items():
        if not {'R-independent','R-focus-diverse'}<=values.keys():continue
        a,b=values['R-independent'],values['R-focus-diverse']
        for exclude in (False,True):
            if exclude and key[-1]=='novo:proposal:1188562':continue
            contrasts[key[:-1]+(exclude,)].append(math.log(b)-math.log(a) if a>0 and b>0 else None)
    contrast_rows=[]
    for key,values in contrasts.items():
        finite=[v for v in values if v is not None]
        contrast_rows.append(dict(zip(('representation','component','stance','model','metric','exclude_flagged_linkage'),key))|{'paired_complete_targets':len(values),'positive_metric_pairs':len(finite),'undefined_log_pairs':len(values)-len(finite),'focus_over_independent_geometric_mean':math.exp(float(np.mean(finite))) if finite else None,'p_value':None,'status':'descriptive paired-target intervention contrast'})
    save(O/'tables/review_focus_contrasts.json',clean(contrast_rows))
    save(O/'audits/analysis_scope.json',{'calls':1,'family_inference':'unsupported','scientific_validation':'not externally validated','matching_draws':200,'ripley_reference_draws':499,'rbf_sigma':1.0,'seed':5816366,'unavailable':{'literal_idea_census':'requires expert incidence/codebook','review_recognition_accuracy':'requires expert opportunity set and issue matching','quality_and_human_edges':'requires blinded ratings and expert matches','funding_auc':'unverified AI score anchors; scores null','PubMed_literature_novelty':'corpus/time cutoff and compatible embeddings not supplied','NCEMS_abstract_replication':'historical NCEMS lacks this new P05 representation; old audited branch comparison is contextual only'}})
    print({'metric_rows':len(metrics),'review_summaries':len(summaries)})
if __name__=='__main__':main()
