"""Draft-style figures from frozen NCEMS tables, without provider calls.

Called by notebook 05. No manuscript numbers, legacy bootstrap intervals, or
pooled-model effects are reused. CSV streaming avoids loading 2 GB synthesis.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
from .summary_figures import MODELS, MODEL_LABELS, G, R, COMPONENTS, COMPONENT_LABELS

HUMAN = '#ce3654'
AI = '#357bbb'
COLORS = ('#3269a8', '#bc7330', '#2b8a68')
ENCODERS = ('biolinkbert', 'specter2')
ENCODER_LABELS = {'biolinkbert': 'BioLinkBERT', 'specter2': 'SPECTER2'}


def _json(path):
    return json.loads(Path(path).read_text())


def _write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def _decode(value):
    if value == '':
        return None
    try:
        return json.loads(value)
    except (ValueError, TypeError):
        return value


def _ratio(row):
    effect = row.get('effect')
    return math.exp(effect) if effect is not None else np.nan


def _labels(task):
    conditions = ('Ind.', 'Seq.', 'Persona') if task == 'proposals' else ('Ind.', 'Focus', 'Persona')
    return [f'{m} · {c}' for m in MODEL_LABELS for c in conditions]


def _clean(ax):
    ax.spines[['top', 'right']].set_visible(False)
    ax.grid(axis='x', alpha=.12)
    ax.set_axisbelow(True)


def _rows(ax, labels):
    ax.set_yticks(range(len(labels)), labels, fontsize=9)
    ax.set_ylim(len(labels)-.45, -.6)
    for y in (2.5, 5.5):
        ax.axhline(y, color='#dddddd', lw=.7)
    _clean(ax)


def _panel(ax, letter, title):
    ax.set_title(f'{letter}   {title}', loc='left', fontsize=12, fontweight='bold', pad=14)


def _selected_metrics(path):
    csv.field_size_limit(10_000_000)
    result = []
    with Path(path).open() as stream:
        for row in csv.DictReader(stream):
            if (not row['target_uid'] and row['component'] in ('whole', *COMPONENTS)
                    and row['stance'] in ('whole', 'strength', 'weakness')
                    and row['metric'] in ('spread', 'vendi_q1', 'ripley_excess')):
                result.append({k: _decode(v) for k, v in row.items()})
    return result


def _diagnostics(vectors, literature):
    from scipy.spatial.distance import pdist, squareform
    from scipy.stats import spearmanr
    result, distances, neighbors = {}, {}, {}
    ids = sorted(r['sample_uid'] for r in vectors['biolinkbert'])
    for encoder in ENCODERS:
        rows = {r['sample_uid']: r for r in vectors[encoder]}
        assert sorted(rows) == ids
        x = np.asarray([rows[uid]['vector'] for uid in ids], dtype=float)
        assert np.allclose(np.linalg.norm(x, axis=1), 1, atol=1e-5)
        manifest = _json(literature[encoder]['manifest_path'])
        pc = np.load(manifest['files']['pca_components.npy'])
        center = np.load(manifest['files']['pca_mean.npy'])
        xy = (x-center) @ pc.T
        centered = x-x.mean(axis=0)
        full = pdist(x, 'cosine')
        projected = pdist(xy, 'euclidean')
        distances[encoder] = full
        dm = squareform(full); np.fill_diagonal(dm, np.inf)
        neighbors[encoder] = np.argsort(dm, axis=1)[:, :5]
        result[encoder] = {
            'n_proposals': len(ids), 'embedding_dimensions': x.shape[1],
            'literature_pc1_pc2_variance': manifest['pca_explained_variance_ratio'][:2],
            'proposal_variance_in_literature_2d': float(np.sum((centered @ pc.T)**2)/np.sum(centered**2)),
            'full_cosine_vs_2d_euclidean_spearman': float(spearmanr(full, projected).statistic),
            'descriptor': rows[ids[0]]['provenance']['encoder_descriptor'],
            'map_hash': manifest['map_hash'],
        }
    result['cross_encoder'] = {
        'n_proposals': len(ids), 'n_pairs': len(distances['biolinkbert']),
        'full_cosine_distance_spearman': float(spearmanr(*distances.values()).statistic),
        'mean_top5_neighbor_overlap': float(np.mean([len(set(a)&set(b))/5 for a,b in zip(*neighbors.values())])),
        'interpretation': 'Descriptive geometry agreement; not an embedding-quality benchmark.',
    }
    return result


def build(result_dir, output_dir=None):
    """Render five manuscript figures, encoder supplements, and a PCA diagnostic."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.colors import TwoSlopeNorm
    from matplotlib.lines import Line2D
    from matplotlib.patches import FancyBboxPatch
    from .paths import find_project_root

    root = find_project_root()
    result_dir = Path(result_dir).resolve()
    out = Path(output_dir or result_dir/'manuscript_figures').resolve()
    out.mkdir(parents=True, exist_ok=True)
    synthesis = result_dir/'synthesis'
    manifest = _json(synthesis/'result_manifest.json')
    meta = manifest['metadata']
    if meta.get('fixture_only'):
        raise ValueError('Manuscript figures require experimental results, not fixtures')
    prepared = root/'data/NCEMS-data/prepared'/meta['analysis_version']/meta['run_id']
    literature = _json(result_dir/'analysis_config.json')['settings']['analysis']['literature_compatibility']
    print('Reading frozen figure inputs...', flush=True)
    metrics = _selected_metrics(synthesis/'metric_rows.csv')
    lookup = {(r['task'],r['encoder_key'],r['model'],r['condition'],r['component'],r['stance'],r['metric']):r for r in metrics}
    assert len(lookup) == len(metrics), 'Duplicate aggregate rows'
    def row(task, encoder, model, condition, component='whole', stance='whole', metric='spread'):
        return lookup.get((task,encoder,model,condition,component,stance,metric), {})
    support = _json(synthesis/'support_registry.json')
    coverage = [r for r in _json(synthesis/'coverage.json') if r['component']=='whole']
    attention = [r for r in _json(synthesis/'attention.json') if r['encoder_key']=='biolinkbert' and r['stance']=='whole' and r['component'] in COMPONENTS]
    outcomes = _json(synthesis/'outcome_summary.json')
    yields = _json(synthesis/'yield.json')
    representations = _json(prepared/'biolinkbert/proposals/representations.json')
    vectors = {e:[r for r in _json(prepared/e/'proposals/embeddings.json') if r['component']=='whole' and r.get('vector') is not None] for e in ENCODERS}
    diagnostics = _diagnostics(vectors, literature)
    _write(out/'embedding_geometry_diagnostics.json', diagnostics)
    _write(out/'plotted_metric_rows.json', metrics)

    # Presence-conditioned attention: missing requests never become content absence.
    present = {c:{r['sample_uid'] for r in representations if r['origin']=='human' and r['component']==c and r['component_status']=='present'} for c in COMPONENTS}
    attention_summary = []
    pairs = [(None,None)]+[(m,c) for m in MODELS for c in R]
    for model, condition in pairs:
        for component in COMPONENTS:
            eligible = [r for r in attention if r.get('model')==model and r.get('condition')==condition and r['component']==component and r['target_uid'] in present[component]]
            resolved = [r for r in eligible if r['present']+r['absent'] > 0]
            attention_summary.append({
                'model':model, 'condition':condition, 'component':component,
                'fraction':float(np.mean([r['present']/(r['present']+r['absent']) for r in resolved])) if resolved else None,
                'target_n':len(resolved), 'eligible_target_n':len(present[component]),
                'present_reviews':sum(r['present'] for r in resolved),
                'resolved_applicable_reviews':sum(r['present']+r['absent'] for r in resolved),
                'scheduled_reviews':sum(r['native_n'] for r in eligible),
                'panel_no_attention_fraction':float(np.mean([r['present']==0 for r in resolved])) if resolved else None,
                'target_ids':[r['target_uid'] for r in resolved],
                'denominator':'equal target mean; resolved applicable reviews; human proposal component present',
            })
    _write(out/'conditional_component_attention.json', attention_summary)

    # Exploratory wording and literature breadth diagnostics, using saved exact draws.
    abstracts = {r['sample_uid']:r['text'] for r in representations if r['component']=='whole'}
    tokens = {k:re.findall(r"[a-z0-9]+(?:'[a-z]+)?", v.lower())[:128] for k,v in abstracts.items()}
    assert all(len(t)==128 for t in tokens.values())
    def distinct(ids):
        bigrams = [pair for uid in ids for pair in zip(tokens[uid],tokens[uid][1:])]
        return len(set(bigrams))/len(bigrams)
    extra = []
    for encoder in ENCODERS:
        regions = {r['sample_uid']:r['region_id'] for r in vectors[encoder]}
        def richness(ids):
            _, counts = np.unique([regions[uid] for uid in ids], return_counts=True)
            p = counts/counts.sum()
            return float(1/np.sum(p*p))
        for model in MODELS:
            for condition in G:
                metric = row('proposals',encoder,model,condition)
                draws = support[metric['support_hash']]['draws']
                assert all(len(d['human'])==len(d['ai'])==metric['matched_n'] for d in draws)
                extra.append({'encoder_key':encoder,'model':model,'condition':condition,
                              'matched_n':metric['matched_n'],'support_hash':metric['support_hash'],
                              'lexical_distinct2_ratio':float(np.exp(np.mean([np.log(distinct(d['ai'])/distinct(d['human'])) for d in draws]))),
                              'human_effective_regions':[richness(d['human']) for d in draws],
                              'ai_effective_regions':[richness(d['ai']) for d in draws]})
    _write(out/'lexical_and_region_diagnostics.json', extra)
    extras = {(r['encoder_key'],r['model'],r['condition']):r for r in extra}
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':12,
                         'pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none',
                         'axes.labelsize':10,'figure.facecolor':'white','savefig.facecolor':'white'})
    artifacts = []
    packet = PdfPages(out/'NCEMS_updated_manuscript_figures.pdf')

    def finish(fig, name, caption, status='supported', input_rows=None):
        if name == 'literature_proposal_projection':
            fig.tight_layout(rect=(0, 0, 1, .98))
        files = []
        for ext in ('png','pdf','svg'):
            path=out/f'{name}.{ext}'
            fig.savefig(path,dpi=240,bbox_inches='tight')
            files.append(str(path))
        packet.savefig(fig,bbox_inches='tight')
        plt.close(fig)
        artifacts.append({'name':name,'caption':caption,'files':files,'status':status})
        print('Rendered '+name,flush=True)

    # Figure 1: the draft's generation / gatekeeping schematic, with current design.
    fig,ax=plt.subplots(figsize=(12,7.5));ax.set(xlim=(0,1),ylim=(0,1));ax.axis('off')
    def box(x,y,w,h,title,text,color):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.012',ec=color,fc=color+'12',lw=1.4))
        ax.text(x+.02,y+h-.045,title,ha='left',va='top',color=color,weight='bold',fontsize=12)
        ax.text(x+.02,y+h-.095,text,ha='left',va='top',fontsize=10,linespacing=1.6)
    ax.text(.23,.97,'GENERATION',ha='center',fontsize=15,weight='bold')
    ax.text(.76,.97,'REVIEW / GATEKEEPING',ha='center',fontsize=15,weight='bold')
    box(.03,.68,.40,.23,'Human proposals','23 proposals · one pooled call\nTwo source cohorts; identical call instructions\nFull scientific proposals',HUMAN)
    box(.56,.68,.41,.23,'Human expert panels','85 reviews of the 23 human proposals\nNative panel size retained for each target\nScientific appraisals + separate scores',HUMAN)
    ax.annotate('',xy=(.55,.80),xytext=(.45,.80),arrowprops={'arrowstyle':'->','color':HUMAN,'lw':1.8})
    box(.03,.30,.40,.31,'AI proposals · 178 / 207 outputs','GPT-5.6 · Claude Opus 5.5 · Gemini 4\nIndependent: one complete proposal / request\nSequential: prior proposals + differentiation\nPersona: one complete proposal / persona',AI)
    box(.56,.30,.41,.31,'AI review panels · 646 / 765 outputs','Same three models; same human targets\nIndependent: separate review requests\nFocus-diverse: prior reviews + distinct focus\nPersona: assigned reviewer perspective\nEach panel scheduled at its human size',AI)
    ax.annotate('',xy=(.555,.58),xytext=(.435,.70),arrowprops={'arrowstyle':'->','color':HUMAN,'lw':1.5})
    box(.03,.015,.94,.235,'Shared measurement and comparison','P05: scientific abstracts and proposal components.  P10: substantive review appraisals and components.\nSPECTER2 primary; BioLinkBERT robustness.  Matched sizes; review targets weighted equally.\nScores remain separate.  Missing generations remain missing.  Descriptive results from one pooled call.','#555555')
    finish(fig,'fig1_study_design','Updated version of draft Figure 1. Human proposals are the targets of both human and AI review panels; generated proposals are not the review targets. All proposal conditions generate complete proposals directly. Independent and persona requests use batch generation; sequential proposals and focus-diverse review chains use dependent standard requests. Observed proposal yield is 178/207 and review yield 646/765. Measurements are accepted, unverified; scientific audits are not an analysis gate.')

    for encoder in ENCODERS:
        label=ENCODER_LABELS[encoder]
        # Figure 2: diversity, local concentration, and fixed-length wording diagnostic.
        fig=plt.figure(figsize=(14,10),layout='constrained');gs=fig.add_gridspec(2,2,height_ratios=[1,1.05])
        a=fig.add_subplot(gs[0,:]);b=fig.add_subplot(gs[1,0]);c=fig.add_subplot(gs[1,1])
        labels=[]
        for i,(model,condition) in enumerate((m,c) for m in MODELS for c in G):
            s=row('proposals',encoder,model,condition);v=row('proposals',encoder,model,condition,metric='vendi_q1')
            labels.append(f'{_labels("proposals")[i]}  (n={s["matched_n"]})')
            a.scatter(_ratio(s),i-.12,color=AI,s=45,label='Semantic spread' if i==0 else None)
            a.scatter(_ratio(v),i+.12,color='#88bad5',marker='s',s=38,label='Effective richness (Vendi)' if i==0 else None)
            for rr, yy in ((s,i-.12),(v,i+.12)):
                a.text(_ratio(rr)+.015,yy,f'{_ratio(rr):.2f}',va='center',fontsize=8)
            rip=row('proposals',encoder,model,condition,metric='ripley_excess')
            b.barh(i-.17,rip['human_value'],height=.31,color=HUMAN,label='Human' if i==0 else None)
            b.barh(i+.17,rip['ai_value'],height=.31,color=AI,label='AI' if i==0 else None)
        _rows(a,labels);a.set_xlim(0,1.42);a.axvline(1,color='#555555',ls='--');a.set_xlabel('AI / human ratio · matched proposal sets');a.legend(loc='lower right',frameon=False,fontsize=9)
        _panel(a,'A','Proposal diversity relative to humans')
        _rows(b,_labels('proposals'));b.axvline(0,color='#555555',lw=1);b.set_xlabel('Integrated neighbor excess');b.legend(frameon=False,loc='lower right');_panel(b,'B','Local concentration within each comparison')
        for mi,model in enumerate(MODELS):
            xx=np.arange(3)+(mi-1)*.06
            lexical=[extras[encoder,model,cond]['lexical_distinct2_ratio'] for cond in G]
            vendi=[_ratio(row('proposals',encoder,model,cond,metric='vendi_q1')) for cond in G]
            c.plot(xx,lexical,'o--',color=COLORS[mi],lw=1.4)
            c.plot(xx,vendi,'s-',color=COLORS[mi],lw=1.4,label=MODEL_LABELS[mi])
        c.axhline(1,color='#555555',ls='--',lw=1);c.set_xticks(range(3),['Independent','Sequential','Persona']);c.set_ylabel('AI / human ratio');_clean(c)
        c.set_ylim(c.get_ylim()[0]-.09,c.get_ylim()[1]);c.legend(frameon=False,loc='lower right',fontsize=8);c.text(.03,.04,'○ dashed: wording (distinct-2)\n□ solid: semantic richness',transform=c.transAxes,fontsize=9)
        _panel(c,'C','Wording and semantic richness')
        fig.suptitle('Figure 2 · Proposal diversity · '+label,fontsize=16,weight='bold')
        finish(fig,'fig2_proposal_diversity_'+encoder,
               'Updated draft Figure 2. A: matched-set mean pairwise cosine spread and Vendi q=1, expressed as AI/human ratios (1 = parity). B: integrated neighbor excess relative to a pooled same-size reference; its radius range and null are calibrated separately for each comparison, so bars are not on a universal clustering scale. C: exploratory wording diagnostic: pooled distinct bigrams within the first 128 lowercase regex word tokens of each P05 scientific abstract, with no cross-document bigrams; identical saved size-matching draws to A. This measures wording in reframed abstracts, not the original generated prose. Different models remain separate. Incomplete GPT sequential uses only four proposals; Claude independent has 22 and persona 14. No confidence intervals or significance tests are shown.')

        # Figure 3: literature breadth and calibrated omission, not old edge claims.
        fig,axes=plt.subplots(1,3,figsize=(16,6.2),layout='constrained',gridspec_kw={'width_ratios':[1.05,1,1.15]})
        a,b,c=axes
        for i,(model,condition) in enumerate((m,c) for m in MODELS for c in G):
            d=extras[encoder,model,condition]
            for key,color,dy in [('human_effective_regions',HUMAN,-.13),('ai_effective_regions',AI,.13)]:
                values=d[key];v=float(np.mean(values));a.plot([min(values),max(values)],[i+dy]*2,color=color,lw=1)
                a.scatter(v,i+dy,color=color,s=30,label=('Human' if color==HUMAN else 'AI') if i==0 else None)
            cov=[r for r in coverage if r['encoder_key']==encoder and r['model']==model and r['condition']==condition and r.get('excess_omission') is not None]
            if cov:
                av=np.mean([r['ai_miss'] for r in cov]);hv=np.mean([r['human_miss'] for r in cov]);c.plot([hv,av],[i,i],color='#aaaaaa',lw=1)
                c.scatter(hv,i,color=HUMAN,s=35);c.scatter(av,i,color=AI,s=35)
                c.text(1.02,i,f'{sum(r["ai_miss"] for r in cov)}/{len(cov)}',va='center',fontsize=8)
            else:c.text(.03,i,'Unavailable: n < 8',va='center',fontsize=8,color='#777777')
        _rows(a,_labels('proposals'));a.set_xlabel('Effective occupied regions (inverse Simpson)');a.set_xlim(left=0);a.legend(frameon=False);_panel(a,'A','Literature-region breadth')
        for mi,model in enumerate(MODELS):
            cov=[r for r in coverage if r['encoder_key']==encoder and r['model']==model and r['condition']==G[0] and r.get('excess_omission') is not None]
            b.scatter([r['peripherality'] for r in cov],[r['excess_omission']+(mi-1)*.05 for r in cov],color=COLORS[mi],s=35,alpha=.8,label=MODEL_LABELS[mi])
        b.set_xlabel('Target distance from calibration set');b.set_ylabel('AI miss − human miss (binary difference)');b.set_yticks([-1,0,1]);b.set_ylim(-1.2,1.2);b.legend(frameon=False,fontsize=8);_clean(b);_panel(b,'B','Held-out targets · independent')
        _rows(c,_labels('proposals'));c.set_xlim(-.04,1.15);c.set_xticks([0,.25,.5,.75,1]);c.set_xlabel('Fraction of 9 held-out targets missed');_panel(c,'C','Geometric omission · AI vs human')
        fig.suptitle('Figure 3 · Literature breadth and geometric coverage · '+label,fontsize=15,weight='bold')
        finish(fig,'fig3_literature_coverage_'+encoder,
               'Updated draft Figure 3. A: inverse Simpson effective number of occupied regions from the encoder-specific 12-region map of 39,538 articles; proposal regions are assigned using the nearest literature article. Points average the exact saved size-matching draws; thin ranges, when visible, show matching sensitivity, not uncertainty intervals. Red = human, blue = AI. B: the same nine held-out targets for each model; vertical offsets only separate overlapping binary markers. No regression or p-value treats these repeated targets as independent observations. C: misses using a disjoint human split C=6 (calibration), H=8 (reference), T=9 (test), an eight-proposal AI reference, and the 90th percentile C-to-H nearest-neighbor distance threshold. Right labels are AI miss counts. GPT sequential has fewer than eight outputs and is unsupported. The split and threshold are fixed; this geometric screen does not establish scientific equivalence. The sign of excess omission changes across encoders, so the old manuscript claim that AI misses the scientific periphery is not retained.')

        # Figure 4: within-target appraisal spread, stances, and matched funding AUC.
        fig=plt.figure(figsize=(15,11),layout='constrained');gs=fig.add_gridspec(2,2,height_ratios=[1,1.05])
        a=fig.add_subplot(gs[0,:]);b=fig.add_subplot(gs[1,0]);c=fig.add_subplot(gs[1,1])
        reviewlabels=[]
        for i,(model,condition) in enumerate((m,c) for m in MODELS for c in R):
            rr=row('reviews',encoder,model,condition);values=[math.exp(v['effect']) for v in rr.get('target_effects',[])]
            assert len(values)==rr.get('target_n',0)
            reviewlabels.append(f'{_labels("reviews")[i]}  (T={len(values)})')
            if values:
                a.boxplot([values],positions=[i],vert=False,widths=.42,showfliers=False,patch_artist=True,
                          boxprops={'facecolor':'#d9e9f4','edgecolor':AI},medianprops={'color':AI},whiskerprops={'color':AI},capprops={'color':AI})
                a.scatter(values,i+np.linspace(-.13,.13,len(values)),s=12,color=AI,alpha=.5)
                a.scatter(_ratio(rr),i,marker='D',color='#182a3b',s=22,zorder=5)
            for si,(stance,color) in enumerate(zip(('whole','strength','weakness'),('#79549c','#2b8a68','#c4514b'))):
                sr=row('reviews',encoder,model,condition,stance=stance)
                if sr.get('effect') is not None:
                    b.scatter(_ratio(sr),i+(si-1)*.20,color=color,s=25,label=stance.title() if i==0 else None)
            score=next(r for r in outcomes if r['model']==model and r['condition']==condition)
            if score.get('ai_auc') is not None and score.get('human_auc') is not None:
                c.plot([score['human_auc'],score['ai_auc']],[i,i],color='#bbbbbb',lw=1)
                c.scatter(score['human_auc'],i,color=HUMAN,s=33);c.scatter(score['ai_auc'],i,color=AI,s=33)
                c.text(1.025,i,f'T={score["n"]}',va='center',fontsize=8)
            else:c.text(.02,i,f'Unavailable: T={score["n"]}, one outcome class',fontsize=8,va='center')
        _rows(a,reviewlabels);a.axvline(1,color='#555555',ls='--');a.set_xlabel('Within-panel spread: AI / human · each dot is a target');_panel(a,'A','Diversity of appraisals within matched panels')
        for axis in (b,c):_rows(axis,_labels('reviews'))
        b.axvline(1,color='#555555',ls='--');b.set_xlim(0,max(1.2,b.get_xlim()[1]));b.set_xlabel('AI / human spread');b.legend(frameon=False,fontsize=8,loc='lower right');_panel(b,'B','Whole, strength and weakness appraisals')
        c.axvline(.5,color='#888888',ls=':',lw=1);c.set_xlim(0,1.16);c.set_xticks([0,.25,.5,.75,1]);c.set_xlabel('Funding AUC · matched eligible target set');c.legend(handles=[Line2D([],[],marker='o',ls='',color=HUMAN,label='Human'),Line2D([],[],marker='o',ls='',color=AI,label='AI')],frameon=False,loc='lower left');_panel(c,'C','Scores and observed funding')
        fig.suptitle('Figure 4 · Review diversity and score alignment · '+label,fontsize=16,weight='bold')
        finish(fig,'fig4_reviews_scores_'+encoder,
               'Updated draft Figure 4. A: target-level matched AI/human appraisal-spread ratios. Boxes show target quartiles and 1.5-IQR whiskers; dots include every supported target, and black diamonds are exp(mean log ratio), with targets weighted equally. These boxes describe target heterogeneity, not confidence intervals. B: corresponding aggregate ratios for all substantive appraisals, strengths, and weaknesses; stance supports can differ (exact target IDs and counts in plotted_metric_rows.json), so this is not a paired stance-effect test. C: human and AI funding AUC computed on the same eligible targets in each row; target sets differ across rows. Gemini focus-diverse has two scored targets, both funded, so AUC is undefined. Structured scores are excluded from semantic embeddings. No significance claims or legacy AUC intervals are reused.')

        # Figure 5: proposal compression, conditional attention, appraisal compression.
        fig,axes=plt.subplots(1,3,figsize=(18,7.2),layout='constrained',gridspec_kw={'width_ratios':[1,1.04,1]})
        for ti,task in enumerate(('proposals','reviews')):
            ax=axes[0 if ti==0 else 2];conditions=G if ti==0 else R
            data=np.full((9,5),np.nan);ns=np.zeros((9,5),int)
            for i,(model,condition) in enumerate((m,c) for m in MODELS for c in conditions):
                for j,component in enumerate(COMPONENTS):
                    rr=row(task,encoder,model,condition,component=component);data[i,j]=_ratio(rr);ns[i,j]=rr.get('matched_n' if ti==0 else 'target_n') or 0
            im=ax.imshow(np.ma.masked_invalid(data),cmap='RdBu_r',norm=TwoSlopeNorm(vmin=0,vcenter=1,vmax=2),aspect='auto')
            for i in range(9):
                for j in range(5):
                    v=data[i,j];ax.text(j,i,f'{v:.2f}\n{("n" if ti==0 else "T")}={ns[i,j]}' if np.isfinite(v) else '—',ha='center',va='center',fontsize=8,color='white' if v<.35 or v>1.65 else '#222222')
            ax.set_yticks(range(9),_labels(task),fontsize=9);ax.set_xticks(range(5),COMPONENT_LABELS,fontsize=9)
            for y in (2.5,5.5):ax.axhline(y,color='white',lw=2)
            _panel(ax,'A' if ti==0 else 'C','Proposal component spread' if ti==0 else 'Component appraisal spread')
            fig.colorbar(im,ax=ax,orientation='horizontal',shrink=.75,pad=.08,label='AI / human spread · blue < 1',ticks=[0,.5,1,1.5,2])
        a=axes[1];data=np.full((10,5),np.nan);ns=np.zeros((10,5),int)
        for i,(model,condition) in enumerate(pairs):
            for j,component in enumerate(COMPONENTS):
                rr=next(r for r in attention_summary if (r['model'],r['condition'],r['component'])==(model,condition,component))
                data[i,j]=rr['fraction'] if rr['fraction'] is not None else np.nan;ns[i,j]=rr['target_n']
        im=a.imshow(np.ma.masked_invalid(data),cmap='YlGnBu',vmin=0,vmax=1,aspect='auto')
        for i in range(10):
            for j in range(5):
                v=data[i,j];a.text(j,i,f'{v:.0%}\nT={ns[i,j]}' if np.isfinite(v) else '—',ha='center',va='center',fontsize=8,color='white' if v>.6 else '#222222')
        a.set_yticks(range(10),['Human']+_labels('reviews'),fontsize=9);a.set_xticks(range(5),COMPONENT_LABELS,fontsize=9)
        for y in (.5,3.5,6.5):a.axhline(y,color='white',lw=2)
        _panel(a,'B','Review attention | component present')
        fig.colorbar(im,ax=a,orientation='horizontal',shrink=.75,pad=.08,label='Reviews substantively discussing component',ticks=[0,.5,1])
        fig.suptitle('Figure 5 · Component compression and reviewer attention · '+label,fontsize=16,weight='bold')
        finish(fig,'fig5_components_attention_'+encoder,
               'New component panel. A: AI/human proposal spread conditional on the component being present, with matched proposal count n. B: reviewers substantively discussing each component among resolved applicable reviews of human proposals where P05 records that component as present; fractions are first computed within target and then averaged equally across available targets. T is the number of targets in each cell. Hypotheses are present in 16/23 human proposals; the other four components are present in all 23, and all five occur in every returned AI proposal. Missing requests and unresolved extractions are excluded from this conditional attention denominator, and scheduled/observed counts are saved in conditional_component_attention.json. Attention denotes a component-level substantive appraisal, not proof of accurate recognition, item recovery, or correctness. C: within-target AI/human appraisal spread conditional on the review component being present, averaged over supported targets T. Supports differ across components; colors do not establish significant differences between components. The generated AI proposals in A are not the proposals reviewed in B/C, so these panels do not estimate a causal pathway from generated-proposal compression to review attention. B is encoder-independent; it is repeated in both encoder versions for reading convenience.')

    # Reuse the production notebook's exact six-panel projection implementation.
    from .literature_figures import build as build_projection
    build_projection({'manifest':manifest},finish)
    fig,axes=plt.subplots(1,3,figsize=(13,4.4),layout='constrained')
    for i,(key,title,ylabel) in enumerate([
            ('literature','Literature variance retained','Variance in first two PCs'),
            ('proposal_variance_in_literature_2d','Proposal variance retained','Proposal variance in literature PC1–2'),
            ('full_cosine_vs_2d_euclidean_spearman','Projection fidelity','Spearman: full distances vs 2D')]):
        vals=[sum(diagnostics[e]['literature_pc1_pc2_variance']) if key=='literature' else diagnostics[e][key] for e in ENCODERS]
        axes[i].bar(['BioLinkBERT','SPECTER2'],vals,color=[AI,'#b47738'],width=.55)
        for j,v in enumerate(vals):axes[i].text(j,v+.025,f'{v:.1%}' if i<2 else f'{v:.3f}',ha='center')
        axes[i].set_ylim(0,1);axes[i].set_ylabel(ylabel);_panel(axes[i],chr(65+i),title);_clean(axes[i])
    finish(fig,'supplement_projection_diagnostics','Geometry diagnostics on the same 201 proposal abstracts. A: variance explained by the literature-only PCA in its own 39,538-article fitting corpus. B: fraction of centered NCEMS proposal variance retained by those same two axes. C: descriptive rank correlation across all proposal pairs between full-space cosine distance and projected Euclidean distance. Pair distances are dependent; no significance test is used. None of these quantities validates scientific similarity or establishes encoder superiority.')
    packet.close()
    captions=['# Updated NCEMS manuscript figures','',f'Run: `{meta["run_id"]}`. Analysis: `{meta["analysis_version"]}`.','',
              'Figures 1–4 follow the draft’s structure; Figure 5 adds component compression and review attention. SPECTER2 is primary for reporting; BioLinkBERT provides robustness. These model-resolved figures are supplements to the pooled main packet. The original Word document and comments are unchanged.','',
              'All results are descriptive for observed outputs from one pooled call. No scientific audit was required; accepted measurements remain unverified. Missing generations are not interpreted as absent scientific components.','']
    for a in artifacts:
        captions.extend(['## '+a['name'],'',a['caption'],'',f'![{a["name"]}]({a["name"]}.png)',''])
    captions += ['## Embedding interpretation','',
                 'The two six-panel rows use different literature-fitted PCA bases and different learned geometries. Axes, scales, signs, and cluster boundaries are not interchangeable. The full-space metrics, rather than overlap on a 2D projection, determine the compression comparisons.','',
                 'SPECTER2 was trained for scientific-document representations with citation-based training and task-specific adapters; this run uses its proximity adapter. BioLinkBERT was pretrained on linked PubMed documents, and here uses mean-pooled hidden states. Objective, training domain, dimension, and pooling all differ. Our complete-content weighted chunk pooling also extends SPECTER2 beyond its standard title-and-abstract example. A clearer-looking plot is not evidence that one encoder recovers scientific similarity more accurately.','',
                 'Sources: [SPECTER2 model card](https://huggingface.co/allenai/specter2); [SciRepEval paper](https://arxiv.org/abs/2211.13308); [BioLinkBERT model card](https://huggingface.co/michiyasunaga/BioLinkBERT-large).','',
                 'Diagnostics are saved in embedding_geometry_diagnostics.json. Compare the two encoders as a sensitivity analysis; neither these plots nor their agreement substitute for a task-specific similarity benchmark.','']
    (out/'captions_and_methods.md').write_text('\n'.join(captions))
    _write(out/'figure_manifest.json',{'schema_version':'ncems_manuscript_figures_v1','metadata':meta,
           'source_manifest_sha256':hashlib.sha256((synthesis/'result_manifest.json').read_bytes()).hexdigest(),
           'source_table_hashes':manifest['tables'],'artifacts':artifacts,'diagnostics':diagnostics,
           'yield':yields,'packet':str(out/'NCEMS_updated_manuscript_figures.pdf')})
    return {'output_dir':str(out),'figure_count':len(artifacts),'packet':str(out/'NCEMS_updated_manuscript_figures.pdf'),
            'diagnostics':diagnostics,'artifacts':[a['name'] for a in artifacts]}
