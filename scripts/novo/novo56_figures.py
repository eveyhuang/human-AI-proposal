"""Publication figures for the 56-call NOVO analysis, with metric-specific support."""
from collections import defaultdict
import math
from statistics import mean

import numpy as np

from NOVO.cohort_analysis import COMPONENTS, G, R, read, write
from NOVO.cohort_figures import csvrows

COLORS = dict(zip(['human',*G,*R],['#545e66','#25639a','#b96b26','#238365','#25639a','#b96b26']))
NAMES = dict(zip(['human',*G,*R],['Human','Independent','Sequential','Persona','Independent','Focus-diverse']))
VIEWS = ['Question','Hypothesis','Methods','Datasets','Contribution']
ENCODERS = {'biolinkbert':'BioLinkBERT','specter2':'SPECTER2'}


def build(config, prep, result):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.colors import TwoSlopeNorm
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    from matplotlib.ticker import PercentFormatter

    data=read(result/'synthesis.json')
    assert len(data['completed_call_encoder_pairs'])==112
    table=result/'tables'; out=result/'figures_revised_20261201'; out.mkdir(parents=True,exist_ok=True)
    summaries={(r['encoder_key'],r['task'],r['condition'],r['metric'],r['component'],r['stance']):r
               for r in data['summaries'] if r['scope']=='matched_available'}
    effects=csvrows(table/'call_effects.csv')
    facets={(r['call_id'],r['encoder_key'],r['task'],r['condition'],r['metric'],r['component'],r['stance']):r for r in effects}
    pdf=PdfPages(out/'NOVO_56_calls_figures.pdf')
    manifest=[]
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.titlesize':12,'axes.spines.top':False,
                         'axes.spines.right':False,'savefig.dpi':155,'axes.labelcolor':'#243442','text.color':'#182733'})

    def finish(fig,name,caption,group=None):
        fig.text(.02,.012,caption,fontsize=8.5,color='#374956',va='bottom')
        for suffix in ('png','pdf'):fig.savefig(out/f'{name}.{suffix}',bbox_inches='tight',facecolor='white')
        pdf.savefig(fig,bbox_inches='tight',facecolor='white')
        manifest.append(dict(name=name,group=group or name,caption=caption,png=f'{name}.png',pdf=f'{name}.pdf'))
        plt.close(fig)

    def get(enc,task,condition,metric='spread',component='whole',stance='whole'):
        return summaries.get((enc,task,condition,metric,component,stance),{})

    def text_n(row):
        return f"n = {row.get('calls') or 0} calls"

    def forest(ax, series, *, ratio=True, reference=1, xlabel='AI / human ratio',
               reference_label='1 = human parity', show_samples=True, digits=3):
        ax.axvline(reference,color='#70818d',ls='--',lw=1,zorder=0)
        ax.grid(axis='x',color='#e5ebef');ax.set_axisbelow(True)
        ax.set_yticks(list(range(len(series))),[name for name,_,_ in series]);ax.invert_yaxis()
        ax.set_xlabel(f'{xlabel}\n– –  {reference_label}',fontsize=9)
        bounds=[reference]
        for y,(_,row,color) in enumerate(series):
            if row.get('estimate') is None:
                ax.text(.98,y,'Unavailable · '+text_n(row),transform=ax.get_yaxis_transform(),ha='right',va='center',fontsize=8)
                continue
            est=row['estimate'];lo,hi=row['interval']
            if ratio:est,lo,hi=map(math.exp,(est,lo,hi))
            bounds.extend((lo,hi))
            ax.hlines(y,lo,hi,color=color,lw=1.8);ax.scatter(est,y,color=color,s=37,zorder=3)
            label=f'{est:.{digits}f}  ·  {text_n(row)}'
            if show_samples and row.get('sample_n') is not None:
                unit=row.get('sample_unit_short','targets' if row.get('task')=='reviews' else 'per group')
                label+=f"\n{row['sample_n']:,} {unit}"
            ax.text(.98,y,label,transform=ax.get_yaxis_transform(),ha='right',va='center',fontsize=8.2,color='#213442')
        lo,hi=min(bounds),max(bounds); span=max(hi-lo,.04)
        ax.set_xlim(lo-.09*span,hi+.62*span)
        ax.set_ylim(len(series)-.55,-.55)

    overall=[('proposals','spread','Proposal spread',G),('proposals','vendi_q1','Proposal effective richness',G),
             ('reviews','spread','Review appraisal spread',R),('reviews','vendi_q1','Review effective richness',R)]
    fig,axes=plt.subplots(2,4,figsize=(18,7.2),layout='constrained')
    for enc,line in zip(config['encoders'],axes):
        for ax,(task,metric,title,conditions) in zip(line,overall):
            forest(ax,[(NAMES[c],get(enc,task,c,metric),COLORS[c]) for c in conditions])
            ax.set_title(f'{title}\n{ENCODERS[enc]}')
    fig.get_layout_engine().set(rect=(0,.085,1,.86))
    fig.suptitle('NOVO · semantic diversity across 56 calls',fontsize=20,y=.98)
    finish(fig,'01_overall_diversity','Points give the exponentiated mean of call log ratios. Bars show 95% program-family bootstrap intervals. n counts contributing calls.\nProposal totals sum the matched size per source across calls. Review targets are human proposals with usable matched panels. The sequential row uses observed prefixes.')

    fig,axes=plt.subplots(1,2,figsize=(12.8,4.3),sharex=True,layout='constrained')
    for ax,(task,metric,title,conditions) in zip(axes,[overall[0],overall[2]]):
        ax.axvline(1,color='#70818d',ls='--',lw=1);ax.grid(axis='x',color='#e5ebef');ax.set_axisbelow(True)
        rng=np.random.default_rng(config['seed'])
        for y,c in enumerate(conditions):
            rows=[facets.get((cid,'biolinkbert',task,c,metric,'whole','whole'),{}) for cid in config['calls']]
            x=[math.exp(r['effect']) for r in rows if r.get('effect') is not None]
            ax.scatter(x,y+rng.uniform(-.14,.14,len(x)),s=22,color=COLORS[c],alpha=.60)
            ax.text(1.15,y,f'{sum(v<1 for v in x)} / {len(x)} below parity',fontsize=9,va='center')
        ax.set(title=title,xlabel='AI / human ratio\n– –  1 = human parity',xlim=(.10,1.48),
               yticks=range(len(conditions)),yticklabels=[NAMES[c] for c in conditions],ylim=(len(conditions)-.5,-.5))
    fig.get_layout_engine().set(rect=(0,.15,1,.84))
    fig.suptitle('How consistently does spread fall below human parity?',fontsize=16)
    finish(fig,'02_call_consistency','Each dot is a contributing call under BioLinkBERT. Vertical jitter only separates overlapping points.\nThe text counts calls below human parity out of the calls analyzed. Call identifiers and matched sizes are in the per-call effects table.')

    fig,axes=plt.subplots(2,2,figsize=(13.5,8.5),layout='constrained')
    norm=TwoSlopeNorm(vmin=0,vcenter=1,vmax=2)
    for i,enc in enumerate(config['encoders']):
        for j,(task,conditions) in enumerate([('proposals',G),('reviews',R)]):
            ax=axes[i,j]
            rows=[[get(enc,task,c,component=k) for k in COMPONENTS] for c in conditions]
            colors=np.array([[r.get('ratio',np.nan) for r in row] for row in rows],float)
            im=ax.imshow(np.ma.masked_invalid(colors),aspect='auto',cmap='RdBu_r',norm=norm)
            for y,row in enumerate(rows):
                for x,r in enumerate(row):
                    val=r.get('ratio')
                    lightness=np.dot(im.cmap(norm(val))[:3],[.2126,.7152,.0722]) if val is not None else 1
                    unit='targets' if task=='reviews' else 'per group'
                    sample=r.get('sample_n')
                    detail=f'\n{sample:,} {unit}' if sample is not None else ''
                    ax.text(x,y,f'{val:.2f}\n{text_n(r)}{detail}' if val is not None else 'Unavailable\nn = 0 calls',
                            ha='center',va='center',color='white' if lightness<.47 else '#102435',fontsize=8.5)
            ax.set_xticks(range(len(COMPONENTS)),VIEWS);ax.set_yticks(range(len(conditions)),[NAMES[c] for c in conditions]);ax.set_title(f'{ENCODERS[enc]} · {task}')
    fig.colorbar(im,ax=axes,shrink=.9,label='Spread ratio · AI / human')
    fig.get_layout_engine().set(rect=(.005,.075,.985,.9));fig.suptitle('Component-specific semantic spread',fontsize=17)
    finish(fig,'03_component_diversity','A spread ratio of 1 means human parity. Calls are equally weighted. Per group counts matched proposals on each side across calls.\nOn the right, targets counts human proposals with enough reviews addressing that component. Only substantive component text contributes.')

    contrast={(r['encoder_key'],r['condition'],r['metric']):r for r in data['contrasts'] if r['contrast_axis']=='condition' and
              (r.get('component')=='whole' or (r.get('left_view') or [None,None,None])[1:]==['whole','whole'])}
    fig,axes=plt.subplots(2,2,figsize=(13.5,7.4),layout='constrained')
    for enc,line in zip(config['encoders'],axes):
        for ax,metric,title in zip(line,['spread','vendi_q1'],['Spread','Effective richness']):
            conditions=[G[1],G[2],R[1]]
            forest(ax,[(NAMES[c],contrast.get((enc,c,metric),{}),COLORS[c]) for c in conditions],xlabel='Intervention / independent AI ratio',
                   reference_label='1 = same as independent AI')
            ax.set_title(f'{title} · {ENCODERS[enc]}')
    fig.get_layout_engine().set(rect=(0,.08,1,.88));fig.suptitle('Paired effects of sequential, persona and review-focus interventions',fontsize=16)
    finish(fig,'04_intervention_effects','Comparisons pair effects within the same call and use shared support. Focus-diverse review contrasts also pair target and slot availability.\nThe null effect ratio is 1. n counts calls. Proposal sample counts sum the size per matched group; review sample counts sum paired human-proposal targets.')

    fig,axes=plt.subplots(2,2,figsize=(13.2,7.2),layout='constrained')
    for enc,line in zip(config['encoders'],axes):
        forest(line[0],[(NAMES[c]+' · '+stance,get(enc,'reviews',c,stance=stance),COLORS[c]) for c in R for stance in ('strength','weakness')])
        line[0].set_title(f'{ENCODERS[enc]} · review spread by stance')
        hs={r['condition']:r for r in data['contrasts'] if r['encoder_key']==enc and r['contrast_axis']=='stance' and r['metric']=='spread' and
            (r.get('left_view') or [None,None,None])[1]=='whole'}
        forest(line[1],[(NAMES[c],hs.get(c,{}),COLORS[c]) for c in R],ratio=False,reference=0,
               xlabel='Weakness − strength in log(AI / human spread)',reference_label='0 = equal compression for strengths and weaknesses')
        line[1].set_title(f'{ENCODERS[enc]} · paired stance contrast')
    fig.get_layout_engine().set(rect=(0,.09,1,.88));fig.suptitle('Reviewer strengths and weaknesses',fontsize=17)
    finish(fig,'05_review_stance','Left panels show AI/human spread by stance on available panels. Right panels compare the two stance effects on shared reviews and targets.\nA positive contrast indicates less AI/human compression for weaknesses. Bars show 95% program-family bootstrap intervals.')

    presence=csvrows(table/'component_presence_review_attention.csv')
    attention=csvrows(table/'review_attention_call_means.csv')
    fig,axes=plt.subplots(1,2,figsize=(14,6.1),layout='constrained')
    for ax,task,conditions,rows,value in [(axes[0],'proposals',['human',*G],presence,'present_fraction_eligible'),
                                         (axes[1],'reviews',['human',*R],attention,'mean_attention_fraction')]:
        width=.19 if task=='proposals' else .24
        handles=[]
        for i,c in enumerate(conditions):
            ns=[]
            for j,k in enumerate(COMPONENTS):
                vals=[r[value] for r in rows if r['encoder_key']=='biolinkbert' and r.get('task',task)==task and r['component']==k and r['stance']=='whole' and
                      (r.get('condition')==c or c=='human' and r.get('origin')=='human') and r.get(value) is not None]
                if not vals:continue
                y=j+(i-(len(conditions)-1)/2)*width
                val=mean(vals);ns.append(len(vals))
                ax.barh(y,val,width*.89,color=COLORS[c])
                ax.text(val+.015,y,f'{val:.0%}',fontsize=8,ha='left',va='center')
            lo,hi=min(ns),max(ns)
            tag=str(lo) if lo==hi else f'{lo}–{hi}'
            handles.append(Patch(facecolor=COLORS[c],label=f'{NAMES[c]} · n = {tag} calls'))
        ax.set(yticks=range(5),yticklabels=VIEWS,xlim=(0,1.14),ylim=(4.55,-.55),xlabel='Mean share of records')
        ax.xaxis.set_major_formatter(PercentFormatter(1))
        ax.set_xticks(np.arange(0,1.01,.25));ax.grid(axis='x',color='#e5ebef');ax.set_axisbelow(True)
        ax.legend(handles=handles,loc='lower center',bbox_to_anchor=(.5,1.02),frameon=False,ncol=2,fontsize=8)
        ax.set_title('What proposals contain' if task=='proposals' else 'What reviewers address',loc='left',pad=48)
    fig.get_layout_engine().set(rect=(0,.085,1,.86));fig.suptitle('Component presence and attention',fontsize=17)
    finish(fig,'06_component_presence_attention','Percentages average calls equally. Review percentages first average within human proposal targets. The legend shows contributing calls.\nA review can address several components. Available-proposal denominators vary across generation conditions.')

    curves=csvrows(table/'accumulation_curves.csv')
    by_curve=defaultdict(list)
    for r in curves:by_curve[r['encoder_key'],r['call_id'],r['condition']].append(r)
    common=[cid for cid in config['calls'] if all(by_curve[enc,cid,c] for enc in config['encoders'] for c in ['human',*G])]
    grid=np.linspace(0,1,21)
    curve_rows=[]
    fig,axes=plt.subplots(1,2,figsize=(13.5,5.2),sharey=True,layout='constrained')
    for ax,enc in zip(axes,config['encoders']):
        ax.axhline(1,color='#70818d',ls='--',lw=1)
        for c in ['human',*G]:
            sub=[]
            for cid in common:
                vs=sorted(by_curve[enc,cid,c],key=lambda r:r['m'])
                n=vs[-1]['m']
                x=[(r['m']-2)/(n-2) if n>2 else 0 for r in vs]
                y=[r['vendi_q1']/r['human_full_vendi'] for r in vs]
                sub.append(np.interp(grid,x,y))
            y=np.mean(sub,axis=0)
            ax.plot(grid,y,color=COLORS[c],lw=2.0)
            ax.text(1.048 if c!='human' else 1.035,y[-1]+({'G-persona':.008,'G-sequential-different':-.008}.get(c,0)),
                    f'{y[-1]:.0%}',color=COLORS[c],fontsize=8.5,va='center')
            for f,v in zip(grid,y):curve_rows.append(dict(encoder_key=enc,condition=c,call_n=len(common),progress=float(f),mean_vendi_over_full_human=float(v)))
        ax.set(title=ENCODERS[enc],xlabel='Progress through available outputs\n0% = two proposals · 100% = all available proposals',xlim=(0,1.15))
        ax.xaxis.set_major_formatter(PercentFormatter(1))
        ax.set_xticks(np.linspace(0,1,5));ax.grid(alpha=.16);ax.set_axisbelow(True)
    axes[0].set_ylabel('Vendi as a share of the full human set')
    axes[0].yaxis.set_major_formatter(PercentFormatter(1))
    fig.get_layout_engine().set(rect=(0,.115,1,.72))
    fig.suptitle(f'How much proposal richness accumulates? · n = {len(common)} shared calls',fontsize=17,y=.99)
    fig.legend(handles=[Line2D([],[],color=COLORS[c],label=NAMES[c]) for c in ['human',*G]]+
               [Line2D([],[],color='#70818d',ls='--',label='100% = full human richness')],loc='upper center',bbox_to_anchor=(.5,.925),ncol=5,frameon=False)
    finish(fig,'07_volume_average','All four curves use the same calls, weighted equally. Each call is scaled to its own full human richness and available output count.\nSequential curves follow observed prefixes. Lines interpolate saved checkpoints. At a given percentage, conditions can have different absolute proposal counts.')
    from NOVO.cohort_analysis import table as write_table
    write_table(table/'average_volume_checkpoints.csv',curve_rows)

    def scaled(row, multiplier):
        if row.get('estimate') is None:return row
        return {**row,'estimate':row['estimate']*multiplier,'interval':sorted(x*multiplier for x in row['interval'])}

    for task,conditions,suffix in [('proposals',G,'proposals'),('reviews',R,'reviews')]:
        fig,axes=plt.subplots(2,2,figsize=(13.6,7),layout='constrained')
        for line,enc in zip(axes,config['encoders']):
            entries=[(NAMES[c],scaled(get(enc,task,c,'ripley_excess'),-1),COLORS[c]) for c in conditions]
            forest(line[0],entries,ratio=False,reference=0,
                   xlabel='Evenness difference · farther left means more AI clustering',reference_label='0 = same clustering as humans',show_samples=False)
            line[0].set_title(f'{ENCODERS[enc]} · Evenness')
            entries=[(NAMES[c],scaled(get(enc,task,c,'coverage'),100),COLORS[c]) for c in conditions]
            forest(line[1],entries,ratio=False,reference=0,xlabel='AI reach − human reach (percentage points)',
                   reference_label='0 = same reach as human benchmark',digits=1)
            line[1].set_title(f'{ENCODERS[enc]} · Neighborhood reach')
        fig.get_layout_engine().set(rect=(0,.105,1,.87));fig.suptitle(f'How evenly {task} are distributed and how far they reach',fontsize=17)
        caption='For all panels, farther right means greater evenness or reach for AI. Evenness flips the sign of AI−human Ripley excess.\nNeighborhood reach compares AI coverage of human items with a human leave-one-out benchmark. Error bars are 95% family-bootstrap intervals.'
        if task=='reviews':
            caption='Evenness uses within-proposal review panels from all calls. Neighborhood reach uses only 81 targets in 5 calls with large panels.\nThe small-family exact sensitivity gives p = 0.125 for review reach. Error bars are 95% family-bootstrap intervals.'
        finish(fig,f'08_properties_{suffix}',caption)

    fig,axes=plt.subplots(1,2,figsize=(12.8,4.6),layout='constrained')
    for ax,enc in zip(axes,config['encoders']):
        by={r['condition']:scaled(r,-100) for r in data['geometric_screening_summary'] if r['encoder_key']==enc}
        forest(ax,[(NAMES[c],by.get(c,{}),COLORS[c]) for c in G],ratio=False,reference=0,
               xlabel='AI hit rate − human hit rate (percentage points)',
               reference_label='0 = both references reach the same share',show_samples=False,digits=1)
        ax.set_title(ENCODERS[enc])
    fig.get_layout_engine().set(rect=(0,.14,1,.88));fig.suptitle('How closely do AI references reach held-out human proposals?',fontsize=16)
    finish(fig,'09_geometric_screen','Farther left means the AI reference reaches fewer held-out human proposals. Each reference has equal size.\nA hit means a close neighbor under a threshold calibrated on separate human data. Bars show 95% program-family bootstrap intervals.')

    pooled_path=result/'pooled_review_sensitivity.json'
    if pooled_path.exists():
        pooled={(r['encoder_key'],r['condition'],r['metric']):r for r in read(pooled_path)['summaries']}
        fig,axes=plt.subplots(2,3,figsize=(15,7),layout='constrained')
        for enc,line in zip(config['encoders'],axes):
            for ax,metric,title in zip(line,['spread','vendi_q1','coverage'],['Spread','Effective richness','Neighborhood reach']):
                is_coverage=metric=='coverage'
                series=[]
                for c in R:
                    row={**pooled[enc,c,metric],'sample_unit_short':'reviews per group'}
                    series.append((NAMES[c],scaled(row,100) if is_coverage else row,COLORS[c]))
                forest(ax,series,ratio=not is_coverage,reference=0 if is_coverage else 1,
                       xlabel='AI reach − human reach (percentage points)' if is_coverage else 'AI / human ratio',
                       reference_label='0 = same reach as human benchmark' if is_coverage else '1 = human parity',
                       digits=1 if is_coverage else 3)
                ax.set_title(f'{title} · {ENCODERS[enc]}')
        fig.get_layout_engine().set(rect=(0,.085,1,.88));fig.suptitle('Review diversity across proposals within each call',fontsize=17)
        finish(fig,'12_pooled_reviews','Within each call, human and AI review pools cover the same proposals with equal review counts per proposal.\nVariation between proposals contributes to this result. Intervals resample program families linked by reviewer overlap.')

    fig,ax=plt.subplots(figsize=(10.2,4.2),layout='constrained')
    primary_labels={('proposals','spread'):'Independent proposal spread',
                    ('proposals','vendi_q1'):'Independent proposal Vendi',
                    ('reviews','spread'):'Independent review spread'}
    primary=[(primary_labels[(r['task'],r['metric'])],r,'#25639a') for r in data['summaries'] if r['primary']]
    forest(ax,primary)
    ax.set_title('BioLinkBERT · primary tests on their eligible populations')
    fig.get_layout_engine().set(rect=(0,.13,1,.84))
    finish(fig,'10_primary_endpoints','Proposal tests use the native-complete P01 calls with whole abstracts. Review spread uses matched, available panels within the human targets.\nThe three-test Holm correction and reviewer-overlap sensitivity are reported in the primary-test table.')

    complete={(r['encoder_key'],r['metric']):r for r in data['p03_complete_chain_sensitivity']}
    fig,axes=plt.subplots(2,2,figsize=(12.8,6.6),layout='constrained')
    for enc,line in zip(config['encoders'],axes):
        for ax,metric,title in zip(line,['spread','vendi_q1'],['Spread','Effective richness']):
            forest(ax,[('All supported prefixes',get(enc,'proposals','G-sequential-different',metric),'#b96b26'),
                       ('Complete chains',complete[enc,metric],'#745496')])
            ax.set_title(f'{title} · {ENCODERS[enc]}')
    fig.get_layout_engine().set(rect=(0,.085,1,.87));fig.suptitle('Sequential generation · availability sensitivity',fontsize=16)
    finish(fig,'11_sequential_support','Both rows use within-call matching against human proposals. The complete-chain row selects calls with all planned P03 proposals available.\nEach row shows its own contributing-call and matched-proposal counts.')

    pdf.close();write(out/'manifest.json',manifest)
    print(f'Saved {len(manifest)} pages of NOVO figures',flush=True)
