"""Seeded size-matched secondary contrasts; never treat subsamples as calls."""
import math
import random
import statistics
from .panel_analysis import validate_embedding_records, PINNED
from .provenance import canonical_hash
from .diversity_inference import set_metrics

def compare_sequential(records, *, call_id, model, replicate_id, human_ids,
                       independent_ids, sequential_ids, dimension,
                       cap=None, draws=200, seed=20261120):
    """IDs include all scheduled slots; missing/failed representations stay visible."""
    if cap not in (None,20) or type(draws) is not int or draws<1:
        raise ValueError('Use native-size analysis or explicit historical cap=20; positive draw count required')
    native=len(human_ids)
    planned=native if cap is None else min(cap,native)
    if native<1 or len(independent_ids)!=native or len(sequential_ids)!=planned:
        raise ValueError('Require native scheduled IDs (or explicit historical cap=20 sequential IDs)')
    groups={'human':human_ids,'independent':independent_ids,'sequential':sequential_ids}
    flat=[uid for ids in groups.values() for uid in ids]
    if len(set(flat))!=len(flat):raise ValueError('Cohort IDs must be unique and disjoint')
    validate_embedding_records(records)
    lookup={r['sample_uid']:r for r in records if r['entity_kind']=='proposal'
            and (r['representation'],r['component'],r['stance'])==tuple(dimension)
            and r['sample_uid'] in flat}
    families=set();signatures=set();available={}
    for name,ids in groups.items():
        available[name]=[]
        for uid in sorted(ids):
            r=lookup.get(uid)
            if r is None:continue
            if r['call_id']!=call_id:raise ValueError('Cross-call cohort contamination')
            families.add(r['family_id']);signatures.add(tuple(r['provenance'][k] for k in PINNED))
            if name=='human':
                if r['origin']=='ai':raise ValueError('Human cohort contains AI')
            elif (r['origin']!='ai' or r['model']!=model or r['replicate_id']!=replicate_id
                  or r['condition']!=('G-independent' if name=='independent' else 'G-sequential-different')):
                raise ValueError('Model/condition/replicate contamination')
            if r['presence_status']=='present':available[name].append(uid)
    if len(families)>1 or len(signatures)>1:raise ValueError('Incompatible family or measurement provenance')
    m=min(planned,*(len(v) for v in available.values()))
    result={'call_id':call_id,'family_id':next(iter(families),None),'model':model,'replicate_id':replicate_id,
            'dimension':list(dimension),'native_human_size':native,'planned_sequential_size':len(sequential_ids),
            'analysis_cap':cap,
            'present_counts':{k:len(v) for k,v in available.items()},'matched_size':m,
            'missing_or_nonpresent_ids':{k:sorted(set(ids)-set(available[k])) for k,ids in groups.items()},
            'seed':seed,'draw_count':draws,'sampling':'without_replacement_within_draw; repeats_are_not_call_replicates',
            'cohort_hash':canonical_hash(groups),'status':'insufficient_support' if m<2 else 'available_support_secondary',
            'sequential_complete_representation':len(available['sequential'])==len(sequential_ids)}
    if m<2:return result
    rng=random.Random(canonical_hash([seed,call_id,model,replicate_id,dimension]))
    values={};selections=[]
    for _ in range(draws):
        chosen={k:rng.sample(v,m) for k,v in available.items()}
        metrics={k:set_metrics([lookup[uid]['vector'] for uid in ids]) for k,ids in chosen.items()}
        selections.append(chosen)
        for metric in ['spread','vendi_q1']:
            for label,a,b in [('sequential_minus_independent','sequential','independent'),
                              ('sequential_minus_human','sequential','human'),('independent_minus_human','independent','human')]:
                x,y=metrics[a][metric],metrics[b][metric]
                values.setdefault(metric+':'+label,[]).append(x-y)
                values.setdefault(metric+':'+label+':log_ratio',[]).append(math.log(x/y) if x>0 and y>0 else None)
    result['call_effects']={k:{'mean':statistics.mean(v) if all(x is not None for x in v) else None,
                              'valid_draws':sum(x is not None for x in v)} for k,v in values.items()}
    result['selected_ids_by_draw']=selections
    return result
