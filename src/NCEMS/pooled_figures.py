"""Pooled-model NCEMS manuscript figures with archived exact sampling membership.

Proposal sets: uniform 1,000 without-replacement draws at human n.
Review panels: every combination at component/stance-specific human n, within
one target and condition. All encoders use identical source IDs and subsets.
"""
from __future__ import annotations
import csv
import hashlib
import itertools
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from .summary_figures import G, R, MODELS, COMPONENTS, COMPONENT_LABELS
from .manuscript_figures import HUMAN, AI, ENCODER_LABELS, _json, _write, _clean, _panel

SEED = 42
DRAWS = 1000
LABELS = ('Independent', 'Sequential', 'Persona')
REVIEW_LABELS = ('Independent', 'Focus-diverse', 'Persona')
ENCODERS = ('specter2', 'biolinkbert')


def _array_records(path):
    """Stream a JSON array, retaining at most one chunk plus one record."""
    decoder = json.JSONDecoder()
    with Path(path).open() as stream:
        buf = ''; eof = False
        while True:
            if not eof and len(buf) < 1048576:
                chunk = stream.read(1048576); buf += chunk; eof = not chunk
            buf = buf.lstrip(' \n\r\t[,')
            if buf.startswith(']') or not buf and eof:
                return
            try:
                value, end = decoder.raw_decode(buf)
            except json.JSONDecodeError:
                if eof: raise
                buf += stream.read(1048576)
                continue
            yield value
            buf = buf[end:]


def _rng(key):
    return random.Random(hashlib.sha256(json.dumps([SEED,key],sort_keys=True).encode()).hexdigest())


def _vectors(path, task):
    selected=[]
    for r in _array_records(path):
        if ((r.get('component') in ('whole', *COMPONENTS) and r.get('stance')=='whole')
            or (r.get('component')=='whole' and r.get('stance') in ('strength','weakness'))):
            keep={k:r.get(k) for k in ('sample_uid','origin','model','condition','target_uid','component','stance','region_id','vector','presence_state')}
            if keep['vector'] is not None:
                x=np.asarray(keep['vector'],dtype=float)
                assert np.isfinite(x).all() and np.linalg.norm(x)>0
                keep['vector']=x/np.linalg.norm(x)
                selected.append(keep)
    identities=[(r['sample_uid'],r['component'],r['stance']) for r in selected]
    assert len(identities)==len(set(identities)), 'Duplicate source/view'
    return selected


def _summary(values):
    x=np.asarray(values,dtype=float)
    return {'mean':float(x.mean()),'low':float(np.quantile(x,.025)),
            'high':float(np.quantile(x,.975)),'draws':x.tolist()}


def _vendi(gram):
    w=np.linalg.eigvalsh(gram/len(gram));w=w[w>1e-12]
    return float(np.exp(-np.sum(w*np.log(w))))


def _spread(gram):
    return float((1-np.clip(gram,-1,1))[np.triu_indices(len(gram),1)].mean())


def _region(ids, region):
    counts=np.asarray(list(Counter(region[i] for i in ids).values()))
    return float(1/np.sum((counts/counts.sum())**2))


def _exact_panels(h, a, key, registry):
    h=sorted(h,key=lambda r:r['sample_uid']);a=sorted(a,key=lambda r:r['sample_uid'])
    n=len(h)
    if n<2 or len(a)<n:return None
    combinations=np.asarray(list(itertools.combinations(range(len(a)),n)),dtype=int)
    identity={'human_ids':[r['sample_uid'] for r in h], 'ai_pool_ids':[r['sample_uid'] for r in a],
              'ai_panel_indices':combinations.tolist(),'matched_n':n,'enumeration':'all_without_replacement'}
    if key in registry:assert registry[key]==identity,'Encoder support mismatch'
    else:registry[key]=identity
    H=np.asarray([r['vector'] for r in h]);A=np.asarray([r['vector'] for r in a]);d=1-np.clip(A@A.T,-1,1)
    ii,jj=np.triu_indices(n,1)
    values=d[combinations[:,ii],combinations[:,jj]].mean(axis=1)
    # Exact expectation of random-subset mean pairwise spread equals pool spread.
    assert np.isclose(values.mean(),_spread(A@A.T),rtol=1e-9,atol=1e-12)
    hv=_spread(H@H.T);av=float(values.mean())
    return {'human_value':hv,'ai_value':av,'ratio':av/hv if hv>0 else None,'matched_n':n,
            'pool_n':len(a),'combinations':len(combinations),'ai_panel_range':np.quantile(values,[.025,.975]).tolist(),
            'support_key':key,'model_counts':dict(Counter(r['model'] for r in a))}


def compute(result_dir):
    from .paths import find_project_root
    from diversity_facets import ripley_K, ripley_excess_area, cosine_dist
    from NOVO.decision_outcome import auc
    root=find_project_root();result_dir=Path(result_dir).resolve()
    manifest=_json(result_dir/'synthesis/result_manifest.json');meta=manifest['metadata']
    assert not meta.get('fixture_only')
    prepared=root/'data/NCEMS-data/prepared'/meta['analysis_version']/meta['run_id']
    registry={};proposals=[];reviews=[];coverage=[];attention=[]
    reprs=_json(prepared/'biolinkbert/proposals/representations.json')
    texts={r['sample_uid']:r['text'] for r in reprs if r['component']=='whole'}
    tokens={uid:re.findall(r"[a-z0-9]+(?:'[a-z]+)?",t.lower())[:128] for uid,t in texts.items()}
    assert all(len(t)==128 for t in tokens.values())
    def lexical(ids):
        pairs=[p for uid in ids for p in zip(tokens[uid],tokens[uid][1:])]
        return len(set(pairs))/len(pairs)
    presence={c:{r['sample_uid'] for r in reprs if r['origin']=='human' and r['component']==c and r['component_status']=='present'} for c in COMPONENTS}
    old_coverage=_json(result_dir/'synthesis/coverage.json')
    for encoder in ENCODERS:
        print('Pooling proposal vectors: '+encoder,flush=True)
        records=_vectors(prepared/encoder/'proposals/embeddings.json','proposals')
        for component in ('whole',*COMPONENTS):
            view=[r for r in records if r['component']==component and r['stance']=='whole']
            h=sorted([r for r in view if r['origin']=='human'],key=lambda r:r['sample_uid'])
            H=np.asarray([r['vector'] for r in h]);hg=H@H.T;hs=_spread(hg);hv=_vendi(hg)
            for condition in G:
                a=sorted([r for r in view if r['origin']=='ai' and r['condition']==condition],key=lambda r:r['sample_uid'])
                assert len(a)>=len(h)>=2
                n=len(h);A=np.asarray([r['vector'] for r in a]);ag=A@A.T
                key='proposal|'+condition+'|'+component
                rng=_rng(key);draws=np.asarray([rng.sample(range(len(a)),n) for _ in range(DRAWS)])
                ident={'human_ids':[r['sample_uid'] for r in h],'ai_pool_ids':[r['sample_uid'] for r in a],
                       'ai_panel_indices':draws.tolist(),'matched_n':n,'draw_count':DRAWS}
                if key in registry:assert registry[key]==ident
                else:registry[key]=ident
                spreads=[];vendi=[]
                for ix in draws:
                    gram=ag[np.ix_(ix,ix)];spreads.append(_spread(gram));vendi.append(_vendi(gram))
                row={'encoder_key':encoder,'condition':condition,'component':component,'matched_n':n,'pool_n':len(a),
                     'model_counts':dict(Counter(r['model'] for r in a)),'human_spread':hs,'human_vendi':hv,
                     'spread':_summary(np.asarray(spreads)/hs),'vendi':_summary(np.asarray(vendi)/hv),'support_key':key}
                if component=='whole':
                    regions={r['sample_uid']:r['region_id'] for r in h+a};hids=ident['human_ids'];aids=ident['ai_pool_ids']
                    row['human_regions']=_region(hids,regions)
                    row['regions']=_summary([_region([aids[i] for i in ix],regions) for ix in draws])
                    row['lexical']=_summary([lexical([aids[i] for i in ix])/lexical(hids) for ix in draws])
                    pool=np.vstack((H,A));dist=cosine_dist(pool);lo,hi=np.quantile(dist[np.triu_indices(len(pool),1)],[.01,.5]);radii=np.linspace(lo,hi,32)
                    nrng=_rng(key+'|neighbor-null');null=np.mean([ripley_K(pool[nrng.sample(range(len(pool)),n)],radii) for _ in range(1000)],axis=0)
                    row['human_neighbor_excess']=float(ripley_excess_area(H,radii,null))
                    row['neighbor_excess']=_summary([ripley_excess_area(A[ix],radii,null) for ix in draws])
                    row['neighbor_reference']={'draws':1000,'radii':radii.tolist(),'null_mean':null.tolist(),'policy':'comparison_pooled_q01_q50'}
                    # Preserve the human-only calibrated C/H/T split and threshold.
                    old=next(r for r in old_coverage if r['encoder_key']==encoder and r['component']=='whole' and r.get('threshold') is not None)
                    part={k:old['partition'][k] for k in ('C','H','T')};idx={r['sample_uid']:r['vector'] for r in h}
                    T=np.asarray([idx[i] for i in part['T']]);C=np.asarray([idx[i] for i in part['C']]);HR=np.asarray([idx[i] for i in part['H']])
                    cut=old['threshold'];ad=cosine_dist(T,A);hd=cosine_dist(T,HR).min(axis=1);peri=cosine_dist(T,C).min(axis=1)
                    crng=_rng('coverage|'+condition);covix=np.asarray([crng.sample(range(len(a)),len(HR)) for _ in range(DRAWS)])
                    ck='coverage|'+condition;ci={'human_partition':part,'ai_pool_ids':aids,'ai_panel_indices':covix.tolist(),'matched_n':len(HR)}
                    if ck in registry:assert registry[ck]==ci
                    else:registry[ck]=ci
                    misses=np.asarray([(ad[:,ix].min(axis=1)>cut) for ix in covix]);hm=hd>cut
                    coverage.append({'encoder_key':encoder,'condition':condition,'threshold':cut,'threshold_provenance':old['threshold_provenance'],
                                     'partition':part,'support_key':ck,'human_miss_fraction':float(hm.mean()),'ai_miss_fraction':_summary(misses.mean(axis=1)),
                                     'targets':[{'target_uid':uid,'peripherality':float(peri[i]),'human_miss':bool(hm[i]),'ai_miss_probability':float(misses[:,i].mean())} for i,uid in enumerate(part['T'])]})
                proposals.append(row)
        del records
        print('Enumerating pooled review panels: '+encoder,flush=True)
        records=_vectors(prepared/encoder/'reviews/embeddings.json','reviews')
        for component,stance in [('whole','whole'),('whole','strength'),('whole','weakness')]+[(c,'whole') for c in COMPONENTS]:
            view=[r for r in records if r['component']==component and r['stance']==stance]
            human=defaultdict(list)
            for r in view:
                if r['origin']=='human':human[r['target_uid']].append(r)
            for condition in R:
                ai=defaultdict(list)
                for r in view:
                    if r['origin']=='ai' and r['condition']==condition:ai[r['target_uid']].append(r)
                targets=[];unsupported=[]
                for target,h in sorted(human.items()):
                    key='review|'+condition+'|'+component+'|'+stance+'|'+target
                    result=_exact_panels(h,ai[target],key,registry)
                    if result is not None:
                        targets.append({'target_uid':target,**result})
                    else:unsupported.append({'target_uid':target,'human_present_n':len(h),'ai_present_n':len(ai[target])})
                valid=[r['ratio'] for r in targets if r['ratio'] is not None and r['ratio']>0]
                reviews.append({'encoder_key':encoder,'condition':condition,'component':component,'stance':stance,
                                'ratio':float(np.exp(np.mean(np.log(valid)))) if valid else None,
                                'target_n':len(valid),'targets':targets,'unsupported':unsupported,
                                'aggregation':'exp(equal-target mean log(mean exact AI-panel spread / human spread))'})
        del records
    print('Pooling attention and scored panels...',flush=True)
    raw_attention=[r for r in _json(result_dir/'synthesis/attention.json') if r['encoder_key']=='biolinkbert' and r['stance']=='whole' and r['component'] in COMPONENTS]
    for condition in (None,*R):
        for component in COMPONENTS:
            groups=defaultdict(list)
            for r in raw_attention:
                if r.get('condition')==condition and r['component']==component and r['target_uid'] in presence[component]:groups[r['target_uid']].append(r)
            values=[];targets=[]
            for target,rs in sorted(groups.items()):
                present=sum(r['present'] for r in rs);resolved=sum(r['present']+r['absent'] for r in rs)
                if resolved:values.append(present/resolved)
                targets.append({'target_uid':target,'present':present,'resolved':resolved,'scheduled':sum(r['native_n'] for r in rs)})
            attention.append({'condition':condition,'component':component,'fraction':float(np.mean(values)) if values else None,'target_n':len(values),'eligible_target_n':len(presence[component]),'targets':targets})
    masters=_json(prepared/'biolinkbert/reviews/review_master.json')
    pm=_json(prepared/'biolinkbert/proposals/proposal_master.json')
    funding={r['sample_uid']:r['raw_record'].get('proposal_status')=='Accepted' for r in pm if r['origin']=='human' and r['raw_record'].get('proposal_status') in ('Accepted','Rejected')}
    assert len(funding)==23,'Missing funding labels'
    human=defaultdict(list);ai=defaultdict(lambda:defaultdict(list))
    for r in masters:
        if r.get('overall_score') is None or r.get('score_eligible') is False:continue
        uid=r['sample_uid'];target=r.get('target_uid') or r['proposal_uid'];score=r['overall_score']
        assert 1<=score<=5
        (human[target] if r['origin']=='human' else ai[r['condition']][target]).append((uid,score))
    scores=[]
    for condition in R:
        panels=[];hs=[];ys=[];combo_means=[]
        for target,h in sorted(human.items()):
            a=sorted(ai[condition][target]);h=sorted(h);n=len(h)
            if len(a)<n or target not in funding:continue
            combos=np.asarray(list(itertools.combinations(range(len(a)),n)))
            # Preserve mathematical ties between panel means despite float summation.
            # This does not re-round panel scores to the rubric's one decimal.
            values=np.round(np.asarray([v for _,v in a])[combos].mean(axis=1),12)
            hm=float(np.round(np.mean([v for _,v in h]),12));hs.append(hm);ys.append(funding[target]);combo_means.append(values)
            panels.append({'target_uid':target,'human_ids':[u for u,_ in h],'ai_pool_ids':[u for u,_ in a],
                           'matched_n':n,'human_score':hm,'funded':funding[target],'ai_panel_score_means':values.tolist(),'ai_panel_indices':combos.tolist()})
        rng=_rng('scores|'+condition);choices=np.asarray([[rng.randrange(len(v)) for v in combo_means] for _ in range(2000)])
        # Enumerated panel means plus sampled joint-panel indices fully reconstruct every AUC.
        values=[auc([float(combo_means[j][ix]) for j,ix in enumerate(draw)],ys)['auc'] for draw in choices]
        scores.append({'condition':condition,'target_n':len(hs),'positive_n':sum(ys),'negative_n':len(ys)-sum(ys),
                       'human_auc':auc(hs,ys)['auc'],'ai_auc':_summary(values),'panels':panels,'joint_panel_indices':choices.tolist(),
                       'interpretation':'mean AUC across 2000 joint matched-score-panel draws; range describes panel selection, not population uncertainty'})
    yields=_json(result_dir/'synthesis/yield.json')
    return {'schema_version':'ncems_pooled_main_figures_v1','metadata':meta,'seed':SEED,'proposal_draws':DRAWS,
            'pooling':'uniform over available outputs within condition (and target for reviews); no equal-model reweighting',
            'source_manifest_sha256':hashlib.sha256((result_dir/'synthesis/result_manifest.json').read_bytes()).hexdigest(),
            'proposals':proposals,'reviews':reviews,'attention':attention,'coverage':coverage,'scores':scores,'yield':yields,'sampling_registry':registry}


def render(data,out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.colors import TwoSlopeNorm
    from matplotlib.lines import Line2D
    from matplotlib.patches import FancyBboxPatch
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.labelsize':10,'pdf.fonttype':42,'svg.fonttype':'none'})
    artifacts=[];packets={e:PdfPages(out/('NCEMS_main_figures_'+e+'.pdf')) for e in ENCODERS}
    def save(fig,name,caption,encoder=None,include_in_packet=True):
        paths=[]
        for ext in ('png','pdf','svg'):
            p=out/(name+'.'+ext);fig.savefig(p,dpi=300,bbox_inches='tight',facecolor='white');paths.append(str(p.resolve()))
        for e,pdf in packets.items():
            if include_in_packet and (encoder is None or e==encoder):pdf.savefig(fig,bbox_inches='tight')
        role='shared' if encoder is None else ('primary' if encoder==data['reporting']['primary_encoder'] else 'robustness')
        if not include_in_packet:role+=' supplement'
        plt.close(fig);artifacts.append({'name':name,'caption':caption,'files':paths,'encoder':encoder,'reporting_role':role});print('Rendered '+name,flush=True)
    def proposal(e,c,component='whole'):return next(r for r in data['proposals'] if (r['encoder_key'],r['condition'],r['component'])==(e,c,component))
    def review(e,c,component='whole',stance='whole'):return next(r for r in data['reviews'] if (r['encoder_key'],r['condition'],r['component'],r['stance'])==(e,c,component,stance))
    def ranges(ax,x,s,color,offset=0,marker='o',label=None):
        ax.plot([s['low'],s['high']],[x+offset]*2,color=color,lw=2)
        ax.scatter(s['mean'],x+offset,color=color,marker=marker,s=45,zorder=3,label=label)
    def rows(ax,labels=LABELS):
        ax.set_yticks(range(3),labels);ax.set_ylim(2.65,-.65);_clean(ax)
    # Updated pooled design schematic, shared by both encoder packets.
    fig,ax=plt.subplots(figsize=(11,6.5));ax.axis('off');ax.set(xlim=(0,1),ylim=(0,1))
    def box(x,y,w,h,title,text,color):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.012',ec=color,fc=color+'10',lw=1.5))
        ax.text(x+.02,y+h-.035,title,color=color,weight='bold',va='top',fontsize=12)
        ax.text(x+.02,y+h-.095,text,va='top',fontsize=10,linespacing=1.55)
    ax.text(.25,.97,'GENERATION',ha='center',weight='bold',fontsize=15);ax.text(.76,.97,'REVIEW / GATEKEEPING',ha='center',weight='bold',fontsize=15)
    box(.03,.66,.41,.24,'Human proposals','23 proposals · one pooled call\nTwo cohorts; identical call instructions',HUMAN)
    box(.56,.66,.41,.24,'Human review panels','85 reviews of the same 23 human proposals\n2–5 reviews per target; scores kept separate',HUMAN)
    box(.03,.29,.41,.29,'Pooled AI proposals','GPT + Claude + Gemini within each condition\nIndependent: 68 · Sequential: 50 · Persona: 60\n1,000 draws of 23 proposals per condition\nNo replacement within a draw',AI)
    box(.56,.29,.41,.29,'Pooled AI reviews','Pool models within each target and condition\nIndependent · Focus-diverse · Persona\nEnumerate every human-size AI panel\nAverage within target, then compare targets',AI)
    ax.annotate('',xy=(.55,.78),xytext=(.455,.78),arrowprops={'arrowstyle':'->','color':HUMAN,'lw':1.5})
    ax.annotate('',xy=(.55,.54),xytext=(.455,.68),arrowprops={'arrowstyle':'->','color':HUMAN,'lw':1.5})
    box(.03,.015,.94,.205,'Shared measurement','Scientific abstracts, proposal components, and substantive review appraisals.\nSPECTER2 primary; BioLinkBERT robustness. Same sampled IDs across encoders.\nArchived literature-region labels; encoder-specific nearest-article retrieval.','#555555')
    save(fig,'Fig1_pooled_design','Pooled-model design. Reviews evaluate human proposals, not generated proposals. Main figures combine model outputs within each condition; they do not average model-level diversity estimates. Pool composition is documented in pool_composition.csv. Direct, complete-proposal generation and the current dependent sequential/focus-diverse policies are retained.')
    for encoder in ENCODERS:
        name=ENCODER_LABELS[encoder]+(' · primary' if encoder==data['reporting']['primary_encoder'] else ' · robustness')
        # Figure 2, original wide A over B/C grammar.
        fig=plt.figure(figsize=(10.5,7.5),layout='constrained');gs=fig.add_gridspec(2,2);a=fig.add_subplot(gs[0,:]);b=fig.add_subplot(gs[1,0]);c=fig.add_subplot(gs[1,1])
        for i,condition in enumerate(G):
            r=proposal(encoder,condition)
            ranges(a,i,r['spread'],AI,-.13,label='Spread' if i==0 else None)
            ranges(a,i,r['vendi'],'#8bbbd8',.13,'s',label='Vendi richness' if i==0 else None)
            b.barh(i-.15,r['human_neighbor_excess'],height=.26,color=HUMAN,label='Human' if i==0 else None)
            b.barh(i+.15,r['neighbor_excess']['mean'],height=.26,color=AI,label='Pooled AI' if i==0 else None)
            b.plot([r['neighbor_excess']['low'],r['neighbor_excess']['high']],[i+.15]*2,color='#1d4e74',lw=1)
        rows(a,[f'{l}  (pool={proposal(encoder,cond)["pool_n"]}; n=23)' for l,cond in zip(LABELS,G)])
        a.axvline(1,color='#555555',ls='--');a.set_xlim(0,max(1.2,a.get_xlim()[1]));a.set_xlabel('AI / human ratio · 1,000 matched-size draws');a.legend(frameon=False,loc='lower left',ncol=2);_panel(a,'A','Proposal diversity at matched size')
        rows(b);b.axvline(0,color='#555555',lw=1);b.set_xlabel('Integrated neighbor excess');b.legend(frameon=False,loc='lower right',fontsize=9);_panel(b,'B','Local concentration')
        for metric,color,marker,label in [('lexical','#8b59a0','o','Wording (distinct-2)'),('vendi',AI,'s','Semantic richness')]:
            v=[proposal(encoder,cond)[metric] for cond in G];means=[r['mean'] for r in v]
            c.plot(range(3),means,marker=marker,color=color,label=label)
            c.fill_between(range(3),[r['low'] for r in v],[r['high'] for r in v],color=color,alpha=.10)
        c.axhline(1,color='#555555',ls='--');c.set_xticks(range(3),LABELS,fontsize=9);c.set_ylabel('AI / human ratio');c.legend(frameon=False,fontsize=8,loc='lower right');_clean(c);_panel(c,'C','Wording and semantic richness')
        fig.suptitle('Figure 2 · Pooled AI proposal diversity · '+name,fontsize=15,weight='bold')
        save(fig,'Fig2_pooled_proposals_'+encoder,'A: combine models within each condition and draw 23 distinct AI proposals uniformly without replacement, 1,000 times. Points are arithmetic mean AI/human metric ratios; bars are 2.5th–97.5th percentiles of subsample values, not population confidence intervals. The same source IDs are used by both encoders. B: matched-n integrated neighbor excess with a separately calibrated comparison-specific radius range and 1,000 pooled null-reference draws; bars show mean excess, with AI subsampling ranges. C: fixed-128-word-token distinct-bigram ratios on P05 scientific abstracts and Vendi q=1 using the same samples. Shading shows subsampling ranges. Pools contain 68 independent, 50 sequential, and 60 persona proposals; model shares differ because of missing generations. No significance tests or independent-chain replication are implied.',encoder)
        # Figure 3: effective regions, miss probability, and matched calibrated omission.
        fig,axes=plt.subplots(1,3,figsize=(13,4.4),layout='constrained');a,b,c=axes
        for i,condition in enumerate(G):
            r=proposal(encoder,condition);v=r['regions']['draws']
            a.boxplot([v],positions=[i],widths=.42,patch_artist=True,showfliers=False,boxprops={'facecolor':'#d8e9f4','edgecolor':AI},medianprops={'color':AI})
            a.scatter(i,r['human_regions'],color=HUMAN,marker='D',s=45,zorder=4)
            cov=next(r for r in data['coverage'] if (r['encoder_key'],r['condition'])==(encoder,condition))
            ranges(c,i,cov['ai_miss_fraction'],AI,.10,label='Pooled AI' if i==0 else None)
            c.scatter(cov['human_miss_fraction'],i-.1,color=HUMAN,s=40,label='Human' if i==0 else None)
            if i==0:
                b.scatter([t['peripherality'] for t in cov['targets']],[t['ai_miss_probability'] for t in cov['targets']],color=AI,s=40,label='AI miss probability')
                b.scatter([t['peripherality'] for t in cov['targets']],[int(t['human_miss']) for t in cov['targets']],color=HUMAN,marker='x',s=35,label='Human miss indicator')
        a.set_xticks(range(3),LABELS,fontsize=9);a.set_ylabel('Effective occupied literature regions');a.legend(handles=[Line2D([],[],marker='D',ls='',color=HUMAN,label='Human')],frameon=False,fontsize=9);_clean(a);_panel(a,'A','Literature-region breadth')
        b.set_ylim(-.05,1.1);b.set_xlabel('Target distance from calibration set');b.set_ylabel('Geometric miss probability / indicator');b.legend(frameon=False,fontsize=8,loc='best');_clean(b);_panel(b,'B','Held-out targets · independent')
        rows(c);c.set_xlim(-.03,1.03);c.set_xlabel('Fraction of held-out targets missed');c.legend(frameon=False,fontsize=8,loc='lower left');_panel(c,'C','Calibrated geometric omission')
        fig.suptitle('Supplement · Held-out coverage · '+name,fontsize=15,weight='bold')
        save(fig,'FigS1_heldout_coverage_'+encoder,'A uses archived BERTopic article labels transferred by PMID to current encoder-specific nearest articles. B/C retain the disjoint C=6/H=8/T=9 geometry and human-only threshold. AI references are size eight, sampled 1,000 times. This is a secondary finite-reference comparison, distinct from main Figure 3, which evaluates all 23 humans. Ranges are subsampling ranges, not confidence intervals; matching is unvalidated geometry.',encoder,include_in_packet=False)
        # Main Figure 3 restores the original all-23 core/edge question.
        core=data['all23_core_edge'][encoder]
        fig,axes=plt.subplots(2,2,figsize=(12,8),layout='constrained');a,b,c,d=axes.ravel()
        for i,condition in enumerate(G):
            r=proposal(encoder,condition)
            a.boxplot([r['regions']['draws']],positions=[i],widths=.45,patch_artist=True,showfliers=False,boxprops={'facecolor':'#d8e9f4','edgecolor':AI},medianprops={'color':AI})
            a.scatter(i,r['human_regions'],color=HUMAN,marker='D',s=45,zorder=4)
        a.axhline(r['human_regions'],color=HUMAN,ls='--',lw=1,label=f"Human = {r['human_regions']:.2f}")
        a.set_xticks(range(3),LABELS);a.set_ylabel('Effective occupied literature regions');a.legend(frameon=False);_panel(a,'A','Breadth · archived literature labels')
        x=np.asarray(core['centroid_distance']);y=np.asarray(core['mean_miss_probability'])*100
        b.scatter(x,y,color=AI,s=35);xx=np.linspace(x.min(),x.max(),50)
        b.plot(xx,np.polyval(np.polyfit(x,y,1),xx),color='#555555',ls='--')
        b.set(xlabel='Distance from human centroid',ylabel='AI samples missing human proposal (%)',ylim=(-4,104))
        _panel(b,'B',f"All 23 targets · Spearman ρ = {core['rho_centroid']:.2f}")
        values=np.asarray(core['tertile_miss_fraction'])*100
        c.bar(range(3),values,color=['#bdd7e7','#6baed6','#2171b5'])
        for i,v in enumerate(values):c.text(i,v+2,f'{v:.1f}%',ha='center')
        c.set(xticks=range(3),xticklabels=['Core (8)','Middle (8)','Edge (7)'],ylabel='Mean missed (%)',ylim=(0,105));_panel(c,'C','Human local-density groups')
        for shift,key,color,label in [(-.18,'human_only_fraction',HUMAN,'Human without AI'),(.18,'ai_only_fraction',AI,'AI without human')]:
            values=[core['conditions'][g][key]*100 for g in G]
            d.bar(np.arange(3)+shift,values,.36,color=color,label=label)
            for i,v in enumerate(values):d.text(i+shift,v+1.5,f'{v:.1f}',ha='center',fontsize=8)
        d.set(xticks=range(3),xticklabels=LABELS,ylabel='Unmatched proposals (%)',ylim=(0,105));d.legend(frameon=False,fontsize=9);_panel(d,'D','Unmatched in both directions')
        for ax in axes.ravel():_clean(ax)
        fig.suptitle('Figure 3 · Literature breadth and all-23 core–edge coverage · '+name,fontsize=14,weight='bold')
        save(fig,'Fig3_pooled_coverage_'+encoder,'A: inverse Simpson effective occupied regions using archived BERTopic article labels, joined by PMID to each current encoder’s nearest literature article. Same 1,000 size-23 samples as Figure 2; human set fixed at 23. B–D: all-23 descriptive core–edge reproduction; cutoff is the human q90 leave-one-out nearest-neighbor cosine distance. B: distance from the normalized human-vector centroid versus miss probability, averaged equally over the three conditions. C: density tertiles contain 8/8/7 humans; SPECTER2 ties cross group boundaries, so the nonmonotonic middle/core pattern is grouping-sensitive. D: mean human-without-AI and AI-without-human proportions for each condition. These are geometric counterparts, not validated idea identities; no inferential p-values or universal chance line. The disjoint nine-target endpoint is retained as FigS1. The direct full-space literature partition remains a sensitivity analysis.',encoder)
        # Figure 4: original raw within-panel distribution, stance effects, matched AUC.
        fig=plt.figure(figsize=(10.5,7.5),layout='constrained');gs=fig.add_gridspec(2,2);a=fig.add_subplot(gs[0,:]);b=fig.add_subplot(gs[1,0]);c=fig.add_subplot(gs[1,1])
        rr=[review(encoder,cond) for cond in R];common=set.intersection(*[{t['target_uid'] for t in r['targets']} for r in rr])
        assert len(common)==23
        human={t['target_uid']:t['human_value'] for t in rr[0]['targets']}
        series=[[human[t] for t in sorted(common)]]+[[next(t['ai_value'] for t in r['targets'] if t['target_uid']==uid) for uid in sorted(common)] for r in rr]
        for i,vs in enumerate(series):
            color=HUMAN if i==0 else AI
            a.boxplot([vs],positions=[i],widths=.45,patch_artist=True,showfliers=False,boxprops={'facecolor':color+'22','edgecolor':color},medianprops={'color':color})
            a.scatter(i+np.linspace(-.14,.14,len(vs)),vs,color=color,s=15,alpha=.65)
        a.set_xticks(range(4),('Human',*REVIEW_LABELS));a.set_ylabel('Within-panel mean cosine distance');_clean(a);_panel(a,'A','Appraisal diversity within the same 23 targets')
        for i,condition in enumerate(R):
            for si,(stance,color) in enumerate(zip(('whole','strength','weakness'),('#79549c','#2b8a68','#c4514b'))):
                r=review(encoder,condition,stance=stance);b.scatter(r['ratio'],i+(si-1)*.18,color=color,s=40,label=stance.title() if i==0 else None)
            r=next(r for r in data['scores'] if r['condition']==condition)
            ranges(c,i,r['ai_auc'],AI,.12,label='Pooled AI' if i==0 else None);c.scatter(r['human_auc'],i-.12,color=HUMAN,s=40,label='Human' if i==0 else None)
        rows(b,REVIEW_LABELS);b.axvline(1,color='#555555',ls='--');b.set_xlim(0,max(1.15,b.get_xlim()[1]));b.set_xlabel('AI / human spread · equal target weight');b.legend(frameon=False,loc='lower left',fontsize=8);_panel(b,'B','Strengths and weaknesses')
        rows(c,REVIEW_LABELS);c.axvline(.5,color='#888888',ls=':');c.set_xlim(0,1);c.set_xlabel('Funding AUC · same 14 scored targets');c.legend(frameon=False,loc='lower left',fontsize=8);_panel(c,'C','Scores and observed funding')
        fig.suptitle('Figure 4 · Pooled AI reviews and scores · '+name,fontsize=15,weight='bold')
        save(fig,'Fig4_pooled_reviews_'+encoder,'A: each dot is one target proposal (23 in every condition). Human values use the actual panel; each AI value averages spread over every possible same-size panel from the pooled model reviews of that target. Boxes describe heterogeneity across targets, not independent resampling replicates. B: exp(equal-target mean log ratio) of expected exact-size AI-panel spread to human-panel spread; all/strength/weakness supports are stored separately. C: sample 2,000 joint panels across the same 14 human-scored targets (8 funded, 6 not), with each AI panel matching its target’s human scored-review count. Blue points are mean AUC over joint-panel draws and bars their 95% subsampling ranges; red points are fixed human AUC. These are panel-selection ranges, not population confidence intervals. Scores retain the NCEMS rubric and are excluded from semantic vectors. Focus-diverse source reviews retain their sequential dependence; no new independent review chains are implied.',encoder)
        # Figure 5: only three pooled rows, with one extra human attention row.
        fig,axes=plt.subplots(1,3,figsize=(14,4.4),layout='constrained')
        for side,task in [(0,'proposal'),(2,'review')]:
            ax=axes[side];conditions=G if side==0 else R
            values=np.zeros((3,5));ns=np.zeros((3,5),int)
            for i,cond in enumerate(conditions):
                for j,comp in enumerate(COMPONENTS):
                    r=proposal(encoder,cond,comp) if side==0 else review(encoder,cond,comp)
                    values[i,j]=r['spread']['mean'] if side==0 else r['ratio'];ns[i,j]=r['matched_n'] if side==0 else r['target_n']
            im=ax.imshow(values,cmap='RdBu_r',norm=TwoSlopeNorm(vmin=0,vcenter=1,vmax=2),aspect='auto')
            for i in range(3):
                for j in range(5):ax.text(j,i,f'{values[i,j]:.2f}\n{("n" if side==0 else "T")}={ns[i,j]}',ha='center',va='center',fontsize=9,color='white' if values[i,j]<.35 else '#222222')
            ax.set_yticks(range(3),LABELS if side==0 else REVIEW_LABELS);ax.set_xticks(range(5),COMPONENT_LABELS,fontsize=8)
            _panel(ax,'A' if side==0 else 'C','Proposal component spread' if side==0 else 'Component appraisal spread')
            fig.colorbar(im,ax=ax,orientation='horizontal',pad=.12,shrink=.85,label='AI / human spread',ticks=[0,.5,1,1.5,2])
        ax=axes[1];v=np.zeros((4,5));n=np.zeros((4,5),int)
        for i,cond in enumerate((None,*R)):
            for j,comp in enumerate(COMPONENTS):
                r=next(r for r in data['attention'] if r['condition']==cond and r['component']==comp);v[i,j]=r['fraction'];n[i,j]=r['target_n']
        im=ax.imshow(v,cmap='YlGnBu',vmin=0,vmax=1,aspect='auto')
        for i in range(4):
            for j in range(5):ax.text(j,i,f'{v[i,j]:.0%}\nT={n[i,j]}',ha='center',va='center',fontsize=9,color='white' if v[i,j]>.6 else '#222222')
        ax.set_yticks(range(4),('Human',*REVIEW_LABELS));ax.set_xticks(range(5),COMPONENT_LABELS,fontsize=8);_panel(ax,'B','Attention | component present')
        fig.colorbar(im,ax=ax,orientation='horizontal',pad=.12,shrink=.85,label='Fraction of reviews discussing component',ticks=[0,.5,1])
        fig.suptitle('Figure 5 · Pooled component compression and attention · '+name,fontsize=15,weight='bold')
        save(fig,'Fig5_pooled_components_'+encoder,'A: component-present proposal sets; 1,000 pooled AI samples match the human component count (hypothesis n=16; other primary components n=23). Numbers are mean AI/human spread ratios. B: pool resolved applicable reviews within target and condition, measure the fraction substantively discussing a component present in the human proposal, then average targets equally. This fraction equals the expected fraction in a uniformly sampled same-size panel; it measures attention, not validated recognition or correctness. T counts supported targets and missing requests are excluded, with scheduled counts retained in the table. C: enumerate pooled review panels at the number of human reviews containing the component, then compare spread within target and average log ratios equally over supported targets. Different component supports are labeled; cell differences are not significance tests. AI proposals in A are not the targets reviewed in B/C. Attention is encoder-independent and repeated in the robustness version.',encoder)
    for packet in packets.values():packet.close()
    return artifacts


def build(result_dir,output_dir=None,*,reuse_cached=False):
    result_dir=Path(result_dir).resolve();out=Path(output_dir or result_dir/'main_figures_pooled').resolve();out.mkdir(parents=True,exist_ok=True)
    from .paths import find_project_root
    from .reporting import apply_policy
    import shutil
    if reuse_cached:
        data=_json(out/'pooled_results.json');registry=_json(out/'sampling_registry.json')
        assert data['source_manifest_sha256']==hashlib.sha256((result_dir/'synthesis/result_manifest.json').read_bytes()).hexdigest()
    else:
        data=compute(result_dir)
        registry=data.pop('sampling_registry');_write(out/'sampling_registry.json',registry)
    assignments=apply_policy(data,registry,find_project_root())
    with (out/'reported_literature_assignments.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(assignments[0]));writer.writeheader();writer.writerows(assignments)
    _write(out/'pooled_results.json',data)
    artifacts=render(data,out)
    shutil.copy2(out/'NCEMS_main_figures_specter2.pdf',out/'NCEMS_main_figures.pdf')
    shutil.copy2(out/'NCEMS_main_figures_biolinkbert.pdf',out/'NCEMS_robustness_biolinkbert.pdf')
    for number,stem in [(1,'Fig1_pooled_design'),(2,'Fig2_pooled_proposals_specter2'),(3,'Fig3_pooled_coverage_specter2'),(4,'Fig4_pooled_reviews_specter2'),(5,'Fig5_pooled_components_specter2')]:
        for ext in ('png','pdf','svg'):shutil.copy2(out/f'{stem}.{ext}',out/f'Fig{number}.{ext}')
    with (out/'pool_composition.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=['task','condition','model','accepted_n','scheduled_n']);w.writeheader()
        for r in data['yield']:w.writerow({k:r[k] for k in w.fieldnames})
    lines=['# Pooled NCEMS main figures','',f'Analysis: `{data["metadata"]["analysis_version"]}`. Seed: {SEED}.','',
           '**Reporting decision, December 9, 2026: SPECTER2 is primary; BioLinkBERT is robustness. Main literature results use archived BERTopic article labels with current encoder-specific retrieval. This retrospective user decision leaves frozen execution provenance and descriptive inference unchanged.**','',
           'Start with [main SPECTER2 packet](NCEMS_main_figures.pdf) and [BioLinkBERT robustness packet](NCEMS_robustness_biolinkbert.pdf). Unsuffixed Fig1–Fig5 are the main figures. Main Figure 3 includes all 23 human targets; FigS1 retains the held-out analysis.','',
           'These pooled main figures supersede the model-separated manuscript figures for presentation. Existing per-model results remain unchanged as supplements. Pooling means uniform selection of available outputs, not equal-model weighting. Proposal pools are 68/50/60; sequential contains only four GPT outputs. The analysis describes the observed mixture, and condition differences also reflect differing model shares.','',
           'All intervals are 95% subsampling ranges conditional on observed outputs. No population confidence intervals or p-values are introduced. Repeated sets and panels do not constitute independent experiments. All metric calculations use full-space embeddings.','']
    for a in artifacts:lines+=['## '+a['name'],'',a['caption'],'',f'![{a["name"]}]({a["name"]}.png)','']
    lines+=['## Compact pooled results','','| Encoder | Condition | Proposal spread AI/H | Vendi AI/H | Review spread AI/H |','|---|---|---:|---:|---:|']
    for e in ENCODERS:
        for g,r,label in zip(G,R,LABELS):
            p=next(x for x in data['proposals'] if (x['encoder_key'],x['condition'],x['component'])==(e,g,'whole'))
            v=next(x for x in data['reviews'] if (x['encoder_key'],x['condition'],x['component'],x['stance'])==(e,r,'whole','whole'))
            lines.append(f'| {ENCODER_LABELS[e]} | {label} | {p["spread"]["mean"]:.3f} | {p["vendi"]["mean"]:.3f} | {v["ratio"]:.3f} |')
    lines+=['','## Main literature-region results','','| Encoder / role | Human | Independent AI | Sequential AI | Persona AI |','|---|---:|---:|---:|---:|']
    for e in ENCODERS:
        ps=[next(x for x in data['proposals'] if (x['encoder_key'],x['condition'],x['component'])==(e,g,'whole')) for g in G]
        role='primary' if e=='specter2' else 'robustness'
        lines.append(f'| {ENCODER_LABELS[e]} / {role} | {ps[0]["human_regions"]:.3f} | '+' | '.join(f'{p["regions"]["mean"]:.3f}' for p in ps)+' |')
    (out/'captions_and_results.md').write_text('\n'.join(lines)+'\n')
    _write(out/'figure_manifest.json',{'metadata':data['metadata'],'reporting':data['reporting'],'artifacts':artifacts,'pooling':data['pooling'],
           'source_manifest_sha256':data['source_manifest_sha256'],'code_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           'sampling_registry_sha256':hashlib.sha256((out/'sampling_registry.json').read_bytes()).hexdigest()})
    (out/'README.md').write_text('# Current NCEMS production figures\n\nSPECTER2 is primary; BioLinkBERT is robustness (user decision, December 9, 2026).\n\n- [Main SPECTER2 packet](NCEMS_main_figures.pdf) — Fig1–Fig5, also available as unsuffixed PNG/PDF/SVG files.\n- [BioLinkBERT robustness packet](NCEMS_robustness_biolinkbert.pdf).\n- [Full captions and tables](captions_and_results.md).\n- FigS1 contains held-out coverage; main Figure 3 uses all 23 humans and archived literature labels.\n- `fig3_regions_map_sensitivity` preserves the alternative full-space partition comparison.\n\nEncoder-suffixed filenames remain available for compatibility. Pre-update production files are archived under `../../archive/figures/production_before_reporting_20261209/`.\n')
    return {'output_dir':str(out),'figure_count':len(artifacts),'primary_pdf':str(out/'NCEMS_main_figures.pdf'),
            'robustness_pdf':str(out/'NCEMS_robustness_biolinkbert.pdf'),'proposal_draws':DRAWS,'review_panel_policy':'all exact-size combinations within target'}
