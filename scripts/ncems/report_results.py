"""Create compact descriptive tables from an explicit NCEMS synthesis artifact."""
import argparse,json,math,sys
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from NCEMS.summary_figures import MODELS,MODEL_LABELS,G,R,COMPONENTS


def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','|'+'|'.join(['---']*len(headers))+'|']+['| '+' | '.join(map(str,row))+' |' for row in rows])+'\n'


def build(directory):
    s=json.loads((directory/'synthesis/synthesis.json').read_text())
    metrics=[r for r in s['metric_rows'] if not r.get('target_uid')]
    lookup={(r['task'],r['encoder_key'],r['model'],r['condition'],r['component'],r['stance'],r['metric']):r for r in metrics}
    def row(task,encoder,model,condition,component='whole',metric='spread',stance='whole'):
        return lookup.get((task,encoder,model,condition,component,stance,metric),{})
    def ratio(r):return f"{math.exp(r['effect']):.3f}" if r.get('effect') is not None else 'Unavailable'
    def num(x):return 'Unavailable' if x is None else f'{x:.3f}'
    sections={}
    for encoder in ('biolinkbert','specter2'):
        proposal=[];review=[]
        for model,label in zip(MODELS,MODEL_LABELS):
            p=[];r=[]
            for condition in G:
                a=row('proposals',encoder,model,condition);b=row('proposals',encoder,model,condition,metric='vendi_q1')
                p.append(f"{ratio(a)} / {ratio(b)} (n={a.get('matched_n',0)})")
            for condition in R:
                a=row('reviews',encoder,model,condition)
                r.append(f"{ratio(a)} ({a.get('target_n',0)}/23 targets)")
            proposal.append([label,*p]);review.append([label,*r])
        sections[encoder+'_proposals']=table(['Model','Independent','Sequential','Persona'],proposal)
        sections[encoder+'_reviews']=table(['Model','Independent','Focus-diverse','Persona'],review)
        for task,conditions in (('proposals',G),('reviews',R)):
            component_rows=[]
            for model,label in zip(MODELS,MODEL_LABELS):
                for condition in conditions:
                    values=[]
                    for component in COMPONENTS:
                        a=row(task,encoder,model,condition,component)
                        support=f"n={a.get('matched_n',0)}" if task=='proposals' else f"t={a.get('target_n',0)}"
                        values.append(f'{ratio(a)} ({support})')
                    component_rows.append([label,condition,*values])
            sections[encoder+'_'+task+'_components']=table(['Model','Condition','Research question','Hypothesis','Methods','Datasets/materials','Contribution'],component_rows)
    yield_rows=[]
    for task in ('proposal','review'):
        conditions=G if task=='proposal' else R
        for model,label in zip(MODELS,MODEL_LABELS):
            cells=[]
            for condition in conditions:
                rr=next((r for r in s['yield'] if (r.get('task'),r.get('model'),r.get('condition'))==(task,model,condition)),{})
                cells.append(f"{rr.get('accepted_n','?')}/{rr.get('scheduled_n','?')}")
            yield_rows.append([task,label,*cells])
    sections['yield']=table(['Task','Model','Independent','Sequential / focus-diverse','Persona'],yield_rows)
    score_rows=[]
    for model,label in zip(MODELS,MODEL_LABELS):
        for condition in R:
            rr=next((r for r in s['outcome_summary'] if r.get('model')==model and r.get('condition')==condition),{})
            score_rows.append([label,condition,rr.get('n',0),f"{rr.get('positive_n',0)}/{rr.get('negative_n',0)}",num(rr.get('human_auc')),num(rr.get('ai_auc')),num(rr.get('rank_spearman'))])
    sections['scores']=table(['Model','Condition','Targets','Funded / not','Human AUC','AI AUC','Rank Spearman'],score_rows)
    cov=[]
    for encoder in ('biolinkbert','specter2'):
        for model,label in zip(MODELS,MODEL_LABELS):
            for condition in G:
                rows=[r for r in s['coverage'] if r.get('encoder_key')==encoder and r.get('component')=='whole' and r.get('model')==model and r.get('condition')==condition and r.get('excess_omission') is not None]
                if rows:
                    cov.append([encoder,label,condition,len(rows),sum(r['human_miss'] for r in rows),sum(r['ai_miss'] for r in rows),num(sum(r['excess_omission'] for r in rows)/len(rows)),num(rows[0]['threshold'])])
                else:cov.append([encoder,label,condition,0,'—','—','Unavailable','—'])
    sections['coverage']=table(['Encoder','Model','Condition','Held-out targets','Human misses','AI misses','Excess omission','Cutoff'],cov)
    contrasts=[]
    for encoder in ('biolinkbert','specter2'):
        for task,conditions in (('proposals',G),('reviews',R)):
            for model,label in zip(MODELS,MODEL_LABELS):
                for condition in conditions[1:]:
                    rr=next((r for r in s['contrasts'] if r.get('encoder_key')==encoder and r.get('task')==task and r.get('model')==model and r.get('condition')==condition and r.get('contrast_axis')=='condition' and not r.get('target_uid') and r.get('left_view',[None,None,None])[1:] == ['whole','whole'] and r.get('metric')=='spread'),{})
                    contrasts.append([encoder,task,label,condition,ratio(rr),rr.get('matched_n') if task=='proposals' else rr.get('target_n',0)])
    sections['condition_contrasts']=table(['Encoder','Task','Model','Condition minus independent','Ratio of spread ratios','Matched n / targets'],contrasts)
    text=['# NCEMS observed-output analysis — November 24, 2026','',
        'Run: `'+s['manifest']['metadata']['run_id']+'`; analysis: `'+s['manifest']['metadata']['analysis_version']+'`.',
        'All estimates are descriptive. Spread/richness entries are AI/human ratios; 1 means equal geometry. Proposal entries show spread / Vendi q=1 and matched proposal n. Review ratios exponentiate equal-target mean log effects. None is a count of scientific ideas, a significance test, or a quality judgment.','',
        '## Generation yield','',sections['yield'],
        'The original schedules remain in the denominators. Failures and unattempted slots are not zero-diversity proposals or reviews.','']
    for encoder,label in (('biolinkbert','BioLinkBERT'),('specter2','SPECTER2')):
        text.extend([f'## {label}: whole proposals','',sections[encoder+'_proposals'],f'## {label}: whole appraisals','',sections[encoder+'_reviews']])
        for task in ('proposals','reviews'):
            text.extend([f'## {label}: {task} component spread','',sections[encoder+'_'+task+'_components']])
    text.extend(['## Direct condition contrasts','',sections['condition_contrasts'],
        'Contrasts use common human support and matched generated slots (and common review targets), so they need not equal subtraction of independently supported summary cells. Values above 1 indicate greater spread relative to independent on that common support.','',
        '## Exploratory scores and funding','',sections['scores'],
        'Scores are matched within target. AUC comparisons require both funding classes; different rows may use different targets. Funding depends partly on human review and is not independent scientific truth.','',
        '## Calibrated geometric omission','',sections['coverage'],
        'One disjoint human split; C=6, H=8, T=9 and AI reference size 8. Cutoff is the C-to-H nearest-distance 90th percentile. Positive excess omission means more held-out human abstracts missed by AI at that geometric cutoff. It does not establish a missing scientific discovery.','',
        '## Full outputs','',
        '- [All metric rows](synthesis/metric_rows.csv), [presence](synthesis/presence.csv), [attention](synthesis/attention.csv), [contrasts](synthesis/contrasts.csv), [encoder robustness](synthesis/encoder_robustness.csv).',
        '- [Measurement diagnostics](measurement_diagnostics.json), [notebook execution](notebook_execution.json), [figure manifest](figures/figure_manifest.json).',''])
    (directory/'compact_results.md').write_text('\n'.join(text))
    (directory/'compact_tables.json').write_text(json.dumps(sections,indent=2)+'\n')
    return sections


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);p.add_argument('--analysis',required=True);a=p.parse_args()
    directory=ROOT/'results/NCEMS'/a.run/a.analysis
    sections=build(directory);print(json.dumps({'report':str(directory/'compact_results.md'),'sections':list(sections)}))


if __name__=='__main__':main()
