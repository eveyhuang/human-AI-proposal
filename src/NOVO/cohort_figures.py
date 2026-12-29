"""NCEMS-style scientific figures, adapted to NOVO call/family replication."""
from __future__ import annotations
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import numpy as np

COLORS=['#3269a8','#bc7330','#2b8a68']
G=['G-independent','G-sequential-different','G-persona']
R=['R-independent','R-focus-diverse']
COMPONENTS=['research_question','hypothesis','methods','datasets','contribution']
LABELS=['Question','Hypothesis','Methods','Datasets','Contribution']
CALLS={'5806408':'Ascending · 2019','5806409':'Distinguished · 2019','5830929':'Data emerging · 2020',
       '5830935':'Data distinguished · 2020','5842290':'RECRUIT · 2020','5842539':'Steno · 2020',
       '5857111':'Emerging · 2021','5857114':'Distinguished · 2021','5858051':'Care pathways · 2021',
       '5862459':'Data distinguished · 2021','5882141':'Nursing · 2021','5923474':'Young investigator · 2023'}


def read(path):return json.loads(Path(path).read_text())


def csvrows(path):
    csv.field_size_limit(100000000)
    def decode(v):
        if v=='':return None
        try:return json.loads(v)
        except (ValueError,TypeError):return v
    with Path(path).open() as f:return [{k:(v if k=='call_id' else decode(v)) for k,v in r.items()} for r in csv.DictReader(f)]


def build(config,prep,result):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import TwoSlopeNorm
    from matplotlib.lines import Line2D
    from matplotlib.backends.backend_pdf import PdfPages
    from .cohort_analysis import write
    data=read(result/'synthesis.json');rows=csvrows(result/'tables/call_effects.csv')
    summaries=data['summaries'];out=result/'figures';out.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':12,
                         'axes.spines.top':False,'axes.spines.right':False,'savefig.dpi':180})
    manifest=[];pdf=PdfPages(out/'NOVO_12_calls_figures.pdf')
    def finish(fig,name,caption):
        fig.text(.02,.012,caption,fontsize=8,color='#444444',va='bottom')
        fig.savefig(out/(name+'.png'),bbox_inches='tight');fig.savefig(out/(name+'.pdf'),bbox_inches='tight');pdf.savefig(fig,bbox_inches='tight')
        manifest.append({'name':name,'caption':caption,'png':str(out/(name+'.png')),'pdf':str(out/(name+'.pdf'))})
        plt.close(fig)
    def summary(encoder,task,condition,metric='spread',component='whole',stance='whole',scope='matched_available'):
        return next((r for r in summaries if all(r.get(k)==v for k,v in dict(encoder_key=encoder,task=task,condition=condition,metric=metric,component=component,stance=stance,scope=scope).items())),{})
    def clean(ax):ax.grid(axis='x',alpha=.15);ax.set_axisbelow(True)
    def ci(ax,row,y,color):
        if row.get('estimate') is None:return
        x=math.exp(row['estimate']);lo,hi=[math.exp(v) for v in row['interval']]
        ax.errorbar(x,y,xerr=[[x-lo],[hi-x]],fmt='o',color=color,capsize=3,ms=6)
        ax.annotate(f'{x:.2f}',(hi,y),xytext=(6,0),textcoords='offset points',va='center',fontsize=9)
    fig,axes=plt.subplots(2,3,figsize=(13,7.4))
    for ei,encoder in enumerate(config['encoders']):
        for j,(task,metric,title) in enumerate([('proposals','spread','Proposal spread'),('proposals','vendi_q1','Proposal effective richness'),('reviews','spread','Review appraisal spread')]):
            ax=axes[ei,j];conditions=G if task=='proposals' else R
            for k,c in enumerate(conditions):ci(ax,summary(encoder,task,c,metric),k,COLORS[k])
            ax.set_yticks(range(len(conditions)),['Independent','Sequential','Persona'] if task=='proposals' else ['Independent','Focus-diverse'])
            ax.invert_yaxis();ax.axvline(1,color='#555',ls='--',lw=1);clean(ax)
            ax.set_title(title+'\n'+('BioLinkBERT' if ei==0 else 'SPECTER2'));ax.set_xlabel('AI / human ratio');ax.margins(x=.3,y=.3)
    fig.suptitle('NOVO · diversity across 12 calls',fontsize=17,y=1.01)
    fig.tight_layout(rect=[0,.07,1,.98])
    finish(fig,'01_overall_diversity','Equal-call mean log ratios, exponentiated. Bars: 95% call-family bootstrap intervals (7 program families). Persona uses eligible human sources.\nAll-call matched-available estimates; selected complete-P03 cohort. Intervals do not include between-run generation uncertainty.')
    fig,axes=plt.subplots(1,3,figsize=(14,8.5),sharey=True)
    for ax,(task,metric,title) in zip(axes,[('proposals','spread','Proposal spread'),('proposals','vendi_q1','Proposal richness'),('reviews','spread','Review spread')]):
        conditions=G if task=='proposals' else R
        for i,cid in enumerate(config['calls']):
            for j,c in enumerate(conditions):
                row=next((r for r in rows if r['call_id']==cid and r['encoder_key']=='biolinkbert' and r['task']==task and r['metric']==metric and r['condition']==c and r['component']=='whole' and r['stance']=='whole'),{})
                if row.get('effect') is not None:ax.scatter(math.exp(row['effect']),i+(j-1)*.19,color=COLORS[j],s=27)
        ax.axvline(1,color='#555',ls='--',lw=1);ax.set_title(title);ax.set_xlabel('AI / human ratio');clean(ax)
        ax.set_yticks(range(12),[cid+'  '+CALLS[cid] for cid in config['calls']]);ax.set_ylim(11.5,-.6)
    fig.legend(handles=[Line2D([],[],color=c,marker='o',ls='',label=l) for c,l in zip(COLORS,['Independent','Sequential / focus-diverse','Persona'])],loc='upper center',bbox_to_anchor=(.6,1.01),ncol=3,frameon=False)
    fig.tight_layout(rect=[0,.07,1,.96])
    finish(fig,'02_call_effects','BioLinkBERT; points are call effects, not individual proposals or reviews. Reviews target human proposals only.\nHuman counts by call range from 11 to 91. Missing P01/persona slots remain in coverage records; available sets are size matched.')
    fig,axes=plt.subplots(2,2,figsize=(12,8))
    norm=TwoSlopeNorm(vmin=0,vcenter=1,vmax=2)
    for ei,encoder in enumerate(config['encoders']):
        for ti,task in enumerate(['proposals','reviews']):
            conditions=G if task=='proposals' else R;ax=axes[ei,ti]
            values=np.full((len(conditions),5),np.nan)
            for i,c in enumerate(conditions):
                for j,component in enumerate(COMPONENTS):
                    row=summary(encoder,task,c,component=component)
                    if row.get('estimate') is not None:values[i,j]=math.exp(row['estimate'])
            im=ax.imshow(np.ma.masked_invalid(values),cmap='RdBu_r',norm=norm,aspect='auto')
            for i in range(len(conditions)):
                for j in range(5):ax.text(j,i,f'{values[i,j]:.2f}' if np.isfinite(values[i,j]) else 'NA',ha='center',va='center',fontsize=10)
            ax.set_xticks(range(5),LABELS,rotation=25,ha='right');ax.set_yticks(range(len(conditions)),['Independent','Sequential','Persona'] if task=='proposals' else ['Independent','Focus-diverse'])
            ax.set_title(('BioLinkBERT' if ei==0 else 'SPECTER2')+' · '+task)
    fig.subplots_adjust(left=.12,bottom=.16,hspace=.5,wspace=.42,right=.88);fig.colorbar(im,cax=fig.add_axes([.92,.22,.015,.55]),label='Spread: AI / human')
    finish(fig,'03_component_diversity','Conditional on component presence; equal-call summaries. Blue < 1, white = 1, red > 1. Missing cells are unavailable.\nThese component estimates do not measure how often a component is mentioned; presence is reported separately.')
    fig,axes=plt.subplots(1,3,figsize=(13,5))
    comparisons=[('proposals','G-sequential-different','Sequential − independent'),('proposals','G-persona','Persona − independent'),('reviews','R-focus-diverse','Focus-diverse − independent')]
    for ax,(task,condition,title) in zip(axes,comparisons):
        for ei,encoder in enumerate(config['encoders']):
            for mi,metric in enumerate(['spread','vendi_q1']):
                candidates=[r for r in data['contrasts'] if r['encoder_key']==encoder and r['task']==task and r['condition']==condition and r['contrast_axis']=='condition' and r['metric']==metric and (r.get('component')=='whole' or r.get('left_view')==['appraisal_provisional','whole','whole'])]
                if candidates and candidates[0].get('estimate') is not None:
                    r=candidates[0];x=r['estimate'];lo,hi=r['interval'];y=ei*2+mi
                    ax.errorbar(x,y,xerr=[[x-lo],[hi-x]],fmt='o',color=COLORS[ei],capsize=3)
        ax.axvline(0,color='#555',ls='--');ax.set_yticks(range(4),['BioLink · spread','BioLink · richness','SPECTER2 · spread','SPECTER2 · richness']);ax.set_ylim(3.6,-.6);ax.set_title(title);ax.set_xlabel('Difference in log diversity ratios');clean(ax)
    fig.tight_layout(rect=[0,.15,1,1])
    finish(fig,'04_intervention_effects','Positive values indicate greater diversity under the intervention; bars are 95% family-bootstrap intervals.\nPaired call contrasts use common support. Persona comparisons retain the persona-eligible human reference. Diversity is not quality.')
    fig,axes=plt.subplots(1,2,figsize=(11,5),sharey=True)
    for ax,encoder in zip(axes,config['encoders']):
        for i,c in enumerate(R):
            for j,stance in enumerate(['strength','weakness']):ci(ax,summary(encoder,'reviews',c,stance=stance),i+(j-.5)*.25,['#2b8a68','#ce3654'][j])
        ax.set_yticks(range(2),['Independent','Focus-diverse']);ax.set_ylim(1.5,-.5);ax.axvline(1,color='#555',ls='--');ax.set_title(encoder);ax.set_xlabel('Appraisal spread: AI / human');clean(ax)
    fig.legend(handles=[Line2D([],[],color=c,marker='o',ls='',label=l) for c,l in zip(['#2b8a68','#ce3654'],['Strength','Weakness'])],loc='upper center',ncol=2,frameon=False)
    fig.tight_layout(rect=[0,.15,1,.93])
    finish(fig,'05_review_stance','Stance-specific estimates condition on sufficient present reviews; eligible targets can differ between these displayed estimates.\nH5 is tested separately as a direct weakness-minus-strength contrast on common target and review support.')
    presence=csvrows(result/'tables/component_presence_review_attention.csv')
    fig,axes=plt.subplots(1,2,figsize=(12,5))
    for ax,task,conditions in zip(axes,['proposals','reviews'],[['human',*G],['human',*R]]):
        for ci,c in enumerate(conditions):
            means=[]
            for component in COMPONENTS:
                selected=[r for r in presence if r['encoder_key']=='biolinkbert' and r['task']==task and r['component']==component and r['stance']=='whole' and (r.get('condition')==c or c=='human' and r['origin']=='human')]
                bycall=defaultdict(list)
                for r in selected:
                    if r.get('present_fraction_eligible') is not None:bycall[r['call_id']].append(r['present_fraction_eligible'])
                means.append(np.mean([np.mean(v) for v in bycall.values()]) if bycall else np.nan)
            ax.plot(range(5),means,marker='o',color=['#ce3654',*COLORS][ci],label=c.replace('G-','').replace('R-',''))
        ax.set_xticks(range(5),LABELS,rotation=25,ha='right');ax.set_ylim(0,1.05);ax.set_ylabel('Fraction of available sources with component');ax.set_title(task.capitalize());ax.legend(fontsize=8,frameon=False);ax.grid(alpha=.15)
    fig.tight_layout(rect=[0,.15,1,1])
    finish(fig,'06_component_presence_attention','Proposal presence and review attention use accepted source denominators, with review targets averaged within calls before equal-call means.\nGeneration failures and missing personas are shown in the separate coverage table; an absent component is not an extraction failure.')
    curves=csvrows(result/'tables/accumulation_curves.csv')
    for encoder in config['encoders']:
        fig,axes=plt.subplots(3,4,figsize=(14,10))
        for ax,cid in zip(axes.flat,config['calls']):
            for c,color in zip(['human',*G],['#ce3654',*COLORS]):
                vals=sorted([r for r in curves if r['call_id']==cid and r['encoder_key']==encoder and r['condition']==c],key=lambda r:r['m'])
                if vals:ax.plot([v['m'] for v in vals],[v['vendi_q1'] for v in vals],color=color,lw=1.4)
            ax.set_title(cid+' · '+CALLS[cid],fontsize=9);ax.set_xlabel('Number of proposals');ax.set_ylabel('Vendi q=1');ax.grid(alpha=.15)
        fig.legend(handles=[Line2D([],[],color=c,label=l) for c,l in zip(['#ce3654',*COLORS],['Human rarefaction','Independent rarefaction','Sequential prefixes','Persona rarefaction'])],loc='upper center',ncol=4,frameon=False)
        fig.tight_layout(rect=[0,.075,1,.96])
        finish(fig,'07_accumulation_'+encoder,'Vendi is effective semantic richness, not a literal number of scientific ideas. Sequential curves follow observed chronological prefixes.\nOther curves average random subsets; there is one generation chain per call, no between-chain uncertainty, and no extrapolation beyond observed output.')
    # Supplemental property heatmap retains the NCEMS formula definitions.
    metrics=['nearest_neighbor','ripley_excess','coverage','density','mmd2','wasserstein','participation_ratio','effective_rank','simpson_similarity']
    fig,axes=plt.subplots(2,1,figsize=(13,7))
    for ax,encoder in zip(axes,config['encoders']):
        values=np.full((3,len(metrics)),np.nan)
        for i,c in enumerate(G):
            for j,m in enumerate(metrics):
                row=summary(encoder,'proposals',c,m)
                if row.get('estimate') is not None:values[i,j]=row['estimate']
        ax.set_xlim(-.5,len(metrics)-.5);ax.set_ylim(2.5,-.5);ax.set_xticks(range(len(metrics)),[m.replace('_','\n') for m in metrics],fontsize=9);ax.set_yticks(range(3),['Independent','Sequential','Persona']);ax.set_title(encoder)
        for i in range(3):
            for j in range(len(metrics)):
                ax.text(j,i,f'{values[i,j]:.3f}' if np.isfinite(values[i,j]) else 'NA',ha='center',va='center',fontsize=10)
                ax.add_patch(plt.Rectangle((j-.5,i-.5),1,1,facecolor='#f1f4f7' if i%2==0 else 'white',edgecolor='white',zorder=-1))
    fig.tight_layout(rect=[0,.12,1,1])
    finish(fig,'08_supplementary_properties','Whole-proposal properties use the same NCEMS formulas. Columns have different scales: most are AI−human differences; density is AI/reference density,\nMMD² and Wasserstein are displacements. Larger displacement is not greater diversity. Values are equal-call means; no cross-column color scale.')
    fig,axes=plt.subplots(2,1,figsize=(13,6.5))
    for ax,encoder in zip(axes,config['encoders']):
        ax.set_xlim(-.5,len(metrics)-.5);ax.set_ylim(1.5,-.5)
        ax.set_xticks(range(len(metrics)),[m.replace('_','\n') for m in metrics],fontsize=9)
        ax.set_yticks(range(2),['Independent','Focus-diverse']);ax.set_title(encoder+' · review panels')
        for i,c in enumerate(R):
            for j,m in enumerate(metrics):
                row=summary(encoder,'reviews',c,m)
                value=(f"{row['estimate']:.3f}\n{row.get('calls',0)} calls" if row.get('estimate') is not None else 'Unavailable')
                ax.text(j,i,value,ha='center',va='center',fontsize=9)
                ax.add_patch(plt.Rectangle((j-.5,i-.5),1,1,facecolor='#f1f4f7' if i%2==0 else 'white',edgecolor='white',zorder=-1))
    fig.tight_layout(rect=[0,.14,1,1])
    finish(fig,'09_review_properties','Same NCEMS formulas, calculated within human-proposal review panels and averaged within calls before synthesis. Minimum panel sizes differ by metric.\nCounts show supported calls; unsupported small panels are not assigned zero. Density/displacement columns are not signed diversity differences.')
    pdf.close();write(out/'manifest.json',manifest)
    print('Saved',len(manifest),'figure groups to',out,flush=True)
    return manifest
