"""Compact views of real synthesis tables; all missing cells stay visible."""
import math
import numpy as np

MODELS=('gpt-5.6-sol','claude-opus-5-5','gemini-4-carbon')
MODEL_LABELS=('GPT-5.6','Claude Opus 5.5','Gemini 4')
G=('G-independent','G-sequential-different','G-persona')
R=('R-independent','R-focus-diverse','R-persona')
COMPONENTS=('research_question','hypothesis','methods','datasets','contribution')
COMPONENT_LABELS=('Research\nquestion','Hypothesis','Methods','Datasets /\nmaterials','Contribution')


def proposal_encoder_comparison(rows,finish):
    """Compare the same proposal conditions in each encoder's own geometry."""
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    selected=[r for r in rows if r.get('task')=='proposals' and
              not r.get('target_uid') and r.get('component')=='whole' and
              r.get('stance')=='whole' and r.get('metric')=='spread']
    colors=('#3269a8','#d17b35','#8655a0')
    fig,axes=plt.subplots(1,2,figsize=(12,5.4),sharey=True)
    for ax,encoder,label in zip(axes,('biolinkbert','specter2'),('BioLinkBERT','SPECTER2')):
        for mi,model in enumerate(MODELS):
            for ci,condition in enumerate(G):
                row=next((r for r in selected if (r.get('encoder_key'),r.get('model'),r.get('condition'))==(encoder,model,condition)),{})
                y=mi+(ci-1)*.23
                if row.get('effect') is None:
                    ax.text(.02,y,'Unavailable',color=colors[ci],fontsize=9,va='center')
                    continue
                ratio=math.exp(row['effect']);n=row.get('matched_n',0)
                ax.scatter(ratio,y,color=colors[ci],s=48,zorder=3)
                ax.annotate(f'{ratio:.3f}  (n={n})',(ratio,y),xytext=(7,0),textcoords='offset points',fontsize=9,va='center')
        ax.axvline(1,color='#555555',ls='--',lw=1)
        ax.set_xlim(0,1.25);ax.set_ylim(2.55,-.55)
        ax.set_yticks(range(3),MODEL_LABELS);ax.set_title(label,fontsize=14)
        ax.set_xlabel('Whole-proposal spread: AI / human (human = 1)')
        ax.grid(axis='x',alpha=.15);ax.spines[['top','right','left']].set_visible(False)
    fig.legend(handles=[Line2D([],[],marker='o',ls='',color=c,label=l) for c,l in zip(colors,('Independent','Sequential','Persona'))],
               loc='upper center',bbox_to_anchor=(.5,1.04),ncol=3,frameon=False)
    finish(fig,'proposal_encoder_comparison',
           'Matched-size comparisons of reframed abstracts; n is the matched proposal count. All 23 Gemini sequential proposals are included.\n'
           'GPT sequential contains only a four-proposal prefix. Descriptive estimates; each encoder defines its own distance scale.',
           'supported',selected)


def build(source,finish):
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm
    rows=[r for r in source.get('metric_rows',[]) if not r.get('target_uid')]
    proposal_encoder_comparison(rows,finish)
    encoders=('biolinkbert','specter2')
    lookup={(r.get('task'),r.get('encoder_key'),r.get('model'),r.get('condition'),r.get('component'),r.get('stance'),r.get('metric')):r for r in rows}
    colors=('#3269a8','#d17b35','#8655a0')
    fig,axes=plt.subplots(2,3,figsize=(13.5,7.5),sharex=False)
    for ei,encoder in enumerate(encoders):
        for col,(task,metric,title) in enumerate((('proposals','spread','Proposal spread'),('proposals','vendi_q1','Proposal richness'),('reviews','spread','Review appraisal spread'))):
            ax=axes[ei,col];conditions=G if task=='proposals' else R
            for mi,model in enumerate(MODELS):
                for ci,condition in enumerate(conditions):
                    row=lookup.get((task,encoder,model,condition,'whole','whole',metric),{})
                    y=mi+(ci-1)*.21;effect=row.get('effect')
                    if effect is not None:
                        ratio=math.exp(effect);ax.scatter(ratio,y,color=colors[ci],s=38,zorder=3)
                        ax.annotate(f'{ratio:.2f}',(ratio,y),xytext=(6,0),textcoords='offset points',va='center',fontsize=8)
                    else:ax.text(.02,y,'unavailable',va='center',fontsize=7,color=colors[ci])
            ax.axvline(1,color='#555555',ls='--',lw=1)
            ax.set_yticks(range(3),MODEL_LABELS if col==0 else ['']*3)
            ax.set_ylim(2.55,-.55);ax.set_xlim(left=0)
            right=max(1.22,ax.get_xlim()[1]*1.2);ax.set_xlim(0,right)
            ax.set_title(title+' · '+('BioLinkBERT' if ei==0 else 'SPECTER2'),fontsize=11)
            ax.spines[['top','right','left']].set_visible(False)
            ax.grid(axis='x',alpha=.15);ax.set_xlabel('AI / human ratio (human = 1)')
    from matplotlib.lines import Line2D
    handles=[Line2D([],[],marker='o',ls='',color=c,label=l) for c,l in zip(colors,('Independent','Sequential proposals / focus-diverse reviews','Persona'))]
    fig.legend(handles=handles,loc='upper center',bbox_to_anchor=(.5,1.045),ncol=3,frameon=False)
    finish(fig,'compact_primary_results','Matched sizes; review effects average equally across supported targets. Ratios are exponentiated mean log effects.\nObserved outputs only; descriptive single-call estimates, not confidence intervals or tests of significance.','supported',rows)

    fig,axes=plt.subplots(2,2,figsize=(13,11))
    norm=TwoSlopeNorm(vmin=0,vcenter=1,vmax=2)
    for ei,encoder in enumerate(encoders):
        for ti,task in enumerate(('proposals','reviews')):
            ax=axes[ei,ti];conditions=G if task=='proposals' else R
            pairs=[(model,condition) for model in MODELS for condition in conditions]
            data=np.full((9,5),np.nan)
            for i,(model,condition) in enumerate(pairs):
                for j,component in enumerate(COMPONENTS):
                    row=lookup.get((task,encoder,model,condition,component,'whole','spread'),{})
                    if row.get('effect') is not None:data[i,j]=math.exp(row['effect'])
            ax.imshow(np.ma.masked_invalid(data),cmap='RdBu_r',norm=norm,aspect='auto')
            for i in range(9):
                for j in range(5):
                    value=data[i,j]
                    ax.text(j,i,f'{value:.2f}' if np.isfinite(value) else '—',ha='center',va='center',fontsize=9,
                            color='white' if np.isfinite(value) and (value<.35 or value>1.65) else '#222222')
            ax.set_xticks(range(5),COMPONENT_LABELS,fontsize=9)
            short=('Ind.','Seq.' if task=='proposals' else 'Focus','Persona')
            ax.set_yticks(range(9),[MODEL_LABELS[i//3]+' · '+short[i%3] for i in range(9)],fontsize=9)
            ax.set_title(task.title()+' · '+('BioLinkBERT' if ei==0 else 'SPECTER2'))
            for line in (2.5,5.5):ax.axhline(line,color='white',lw=2)
    finish(fig,'compact_component_spread','AI / human conditional spread: blue < 1, white = 1, red > 1. Color scale spans 0–2; numbers give exact ratios.\nPresence-conditioned matched sets/panels; dashes mean unsupported. Different components may use different support.','supported',rows)

    fig,axes=plt.subplots(1,2,figsize=(13,6.5))
    for ti,(task,table,value) in enumerate((('proposals','presence','present_fraction_eligible'),('reviews','attention','attention_fraction'))):
        ax=axes[ti];conditions=G if task=='proposals' else R
        pairs=[(None,None)]+[(model,condition) for model in MODELS for condition in conditions]
        data=np.full((10,5),np.nan)
        selected=[r for r in source.get(table,[]) if r.get('task')==task and r.get('encoder_key')=='biolinkbert' and r.get('stance')=='whole']
        for i,(model,condition) in enumerate(pairs):
            for j,component in enumerate(COMPONENTS):
                candidates=[r[value] for r in selected if r.get('model')==model and r.get('condition')==condition and r.get('component')==component and r.get(value) is not None]
                if candidates:data[i,j]=np.mean(candidates)
        ax.imshow(np.ma.masked_invalid(data),cmap='YlGnBu',vmin=0,vmax=1,aspect='auto')
        for i in range(10):
            for j in range(5):
                v=data[i,j];ax.text(j,i,f'{v:.0%}' if np.isfinite(v) else '—',ha='center',va='center',fontsize=9,color='white' if v>.6 else '#222222')
        short=('Ind.','Seq.' if task=='proposals' else 'Focus','Persona')
        ax.set_yticks(range(10),['Human']+[MODEL_LABELS[i//3]+' · '+short[i%3] for i in range(9)],fontsize=9)
        ax.set_xticks(range(5),COMPONENT_LABELS,fontsize=9)
        ax.set_title('Proposal component presence' if task=='proposals' else 'Review component attention')
        for line in (.5,3.5,6.5):ax.axhline(line,color='white',lw=2)
    finish(fig,'compact_presence_attention','Fraction of all eligible/scheduled sources with a substantive component or appraisal; unavailable outputs stay in the denominator.\nReview fractions average equally over targets. These measure presence/attention, not scientific correctness.','supported',source.get('presence',[])+source.get('attention',[]))

    fig,axes=plt.subplots(2,3,figsize=(12,6.5),sharex=True,sharey=True)
    coverage=[r for r in source.get('coverage',[]) if r.get('component')=='whole']
    for ei,encoder in enumerate(encoders):
        for mi,model in enumerate(MODELS):
            ax=axes[ei,mi]
            for ci,condition in enumerate(G):
                available=[r for r in coverage if r.get('encoder_key')==encoder and r.get('model')==model and r.get('condition')==condition and r.get('excess_omission') is not None]
                if available:
                    h=sum(r['human_miss'] for r in available);a=sum(r['ai_miss'] for r in available);n=len(available)
                    effect=(a-h)/n
                    ax.barh(ci,effect,color=colors[ci],height=.48)
                    ax.text(.98,ci,f'AI {a}/{n}; H {h}/{n}',ha='right',va='center',fontsize=8,transform=ax.get_yaxis_transform())
                else:ax.text(.98,ci,'Unavailable',ha='right',va='center',fontsize=8,transform=ax.get_yaxis_transform())
            ax.axvline(0,color='#444444',lw=1);ax.set_xlim(-1,1);ax.set_ylim(2.5,-.5)
            ax.set_yticks(range(3),('Independent','Sequential','Persona'))
            ax.set_title(MODEL_LABELS[mi]+' · '+('BioLinkBERT' if ei==0 else 'SPECTER2'),fontsize=10)
            ax.set_xlabel('AI minus human miss fraction');ax.spines[['top','right']].set_visible(False)
    finish(fig,'compact_geometric_omission','Whole abstracts; one disjoint split (C=6, H=8, T=9), AI reference size 8; thresholds calibrated separately from C against H.\nPositive values indicate more geometric misses by AI. Encoder-sensitive screening; no scientific-equivalence claim or confidence interval.','supported' if coverage else 'pending',coverage)
