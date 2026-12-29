"""Secondary comparison of review pools spanning all matched proposal targets in each call."""
import argparse
from collections import defaultdict
import math

import numpy as np

import analyze_56_calls as run
from NOVO.cohort_analysis import R, infer, table
from NOVO.diversity_inference import adjust_pvalues


def metrics(h, a, k):
    """Compare equal-sized, normalized human and AI vector matrices."""
    n=len(h)
    kh=h@h.T
    ka=a@a.T
    upper=np.triu_indices(n,1)
    out={}
    for key, kernel in [('human',kh),('ai',ka)]:
        w=np.clip(np.linalg.eigvalsh(kernel/n),0,None)
        positive=w[w>1e-12]
        out[key]={'spread':float((1-np.clip(kernel[upper],-1,1)).mean()),
                  'vendi_q1':float(np.exp(-np.sum(positive*np.log(positive))))}
    if n>=k+2:
        same=1-np.clip(kh,-1,1)
        np.fill_diagonal(same,np.inf)
        radii=np.partition(same,(k-1,k),axis=1)
        # For target i, a neighbor j's radius after excluding i expands to
        # the original (k+1)th distance exactly when i is inside that cutoff.
        out['human']['coverage']=float((same<radii[:,k,None]).any(axis=0).mean())
        cross=1-np.clip(h@a.T,-1,1)
        out['ai']['coverage']=float((cross<radii[:,k-1,None]).any(axis=1).mean())
    return out


def build():
    config=run.read(run.CONFIG)
    old=set(run.read(run.initial.CONFIG)['calls'])
    rows=[]
    sources={}
    for encoder in config['encoders']:
        for cid in config['calls']:
            prep=run.initial.PREP if cid in old else run.reviews.PREP
            source=prep/cid/encoder/'review_embeddings.json'
            sources[str(source.relative_to(run.ROOT))]=run.sha(source)
            buckets=defaultdict(lambda:defaultdict(list))
            for r in run.read(source):
                if r['component']==r['stance']=='whole' and r['vector'] is not None:
                    buckets[r['condition']][r['proposal_uid']].append((r['sample_uid'],r['vector']))
            human=buckets['human']
            for condition in R:
                ai=buckets[condition]
                targets=sorted(human.keys()&ai.keys())
                sizes=[min(len(human[t]),len(ai[t])) for t in targets]
                n=sum(sizes)
                if n<2:continue
                n_draws=config['facet_matching_draws'] if any(len(human[t])!=len(ai[t]) for t in targets) else 1
                rng=np.random.default_rng(config['seed'])
                pools=[[np.asarray([v for _,v in sorted(b[t])]) for t in targets] for b in [human,ai]]
                samples=[]
                for _ in range(n_draws):
                    h,a=[np.vstack([v if len(v)==s else v[rng.choice(len(v),s,replace=False)] for v,s in zip(pool,sizes)]) for pool in pools]
                    h=h/np.linalg.norm(h,axis=1,keepdims=True)
                    a=a/np.linalg.norm(a,axis=1,keepdims=True)
                    samples.append(metrics(h,a,config['neighborhood_k']))
                for metric in samples[0]['human']:
                    hv=[d['human'][metric] for d in samples]; av=[d['ai'][metric] for d in samples]
                    differences=[math.log(a/h) if a>0 and h>0 else None for h,a in zip(hv,av)] if metric!='coverage' else [a-h for h,a in zip(hv,av)]
                    rows.append(dict(call_id=cid,encoder_key=encoder,family_id=config['call_families'][cid],
                                     condition=condition,metric=metric,matched_n=n,target_n=len(targets),
                                     draws=n_draws,human_value=float(np.mean(hv)),ai_value=float(np.mean(av)),
                                     effect=float(np.mean(differences)) if all(x is not None for x in differences) else None))
            print(encoder,cid,flush=True)
    summaries=[]
    for encoder in config['encoders']:
        for condition in R:
            for metric in ('spread','vendi_q1','coverage'):
                supported=[r for r in rows if (r['encoder_key'],r['condition'],r['metric'])==(encoder,condition,metric) and r['effect'] is not None]
                linked=[{**r,'family_id':config['review_linked_call_families'][r['call_id']]} for r in supported]
                fit=infer(linked,config)
                out=dict(encoder_key=encoder,condition=condition,metric=metric,task='reviews',
                         sample_n=sum(r['matched_n'] for r in supported),target_n=sum(r['target_n'] for r in supported),
                         human_value=float(np.mean([r['human_value'] for r in supported])),
                         ai_value=float(np.mean([r['ai_value'] for r in supported])),**fit)
                if metric!='coverage':
                    out.update(ratio=math.exp(out['estimate']),ratio_interval=[math.exp(v) for v in out['interval']])
                summaries.append(out)
    for row,p in zip(summaries,adjust_pvalues([r['p'] for r in summaries],method='bh')):
        row['p_adjusted']=p
    assert len(summaries)==12 and all(r['calls']==56 for r in summaries)
    result=run.RESULT/'tables'
    run.write(run.RESULT/'pooled_review_sensitivity.json',dict(
        interpretation='Within each call, pool whole P10 reviews across human targets after matching review counts separately within target. This includes variation between proposals. Bootstrap clusters share reviewers.',
        inputs=sources,summaries=summaries))
    table(result/'pooled_review_call_effects.csv',rows)
    table(result/'pooled_review_summary.csv',summaries)


if __name__=='__main__':
    build()
