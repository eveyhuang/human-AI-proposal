"""Post-hoc join of frozen pooled coverage targets to observed human scores.

Does not define scientific idea equivalence, refit embeddings, or change thresholds.
"""
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.stats import spearmanr


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result-dir',required=True)
    args=parser.parse_args()
    root=Path(__file__).resolve().parents[2];result=Path(args.result_dir).resolve()
    source=result/'main_figures_pooled/pooled_results.json';data=json.loads(source.read_text());meta=data['metadata']
    prepared=root/'data/NCEMS-data/prepared'/meta['analysis_version']/meta['run_id']/'biolinkbert'
    rp=prepared/'reviews/review_master.json';pp=prepared/'proposals/proposal_master.json'
    reviews=json.loads(rp.read_text());proposals=json.loads(pp.read_text())
    scores=defaultdict(list)
    for r in reviews:
        if r['origin']=='human' and r.get('score_eligible') is not False and r.get('overall_score') is not None:
            scores[r.get('target_uid') or r['proposal_uid']].append((r['sample_uid'],r['overall_score']))
    human={r['sample_uid']:r for r in proposals if r['origin']=='human'}
    means={uid:float(np.mean([v for _,v in rs])) for uid,rs in scores.items()}
    joined=[];summaries=[]
    for cov in data['coverage']:
        targets=sorted(cov['targets'],key=lambda t:t['peripherality'],reverse=True)
        for rank,t in enumerate(targets,1):
            uid=t['target_uid'];r=human[uid]
            joined.append({'encoder':cov['encoder_key'],'condition':cov['condition'],'target_uid':uid,'title':r['title'],
                           'peripherality_rank_among_9':rank,'peripherality':t['peripherality'],
                           'ai_miss_probability':t['ai_miss_probability'],'human_reference_miss':t['human_miss'],
                           'human_score_mean':means.get(uid),'human_score_n':len(scores.get(uid,[])),
                           'funding_status':r['raw_record'].get('proposal_status')})
        valid=[t for t in targets if t['target_uid'] in means]
        yy=[means[t['target_uid']] for t in valid]
        top=targets[:3];top_scored=[means[t['target_uid']] for t in top if t['target_uid'] in means]
        summaries.append({'encoder':cov['encoder_key'],'condition':cov['condition'],'held_out_targets':len(targets),
                          'scored_held_out_targets':len(valid),'held_out_mean_score':float(np.mean(yy)),
                          'peripherality_score_spearman':float(spearmanr([t['peripherality'] for t in valid],yy).statistic),
                          'ai_miss_probability_score_spearman':float(spearmanr([t['ai_miss_probability'] for t in valid],yy).statistic),
                          'expected_geometric_misses_out_of_9':cov['ai_miss_fraction']['mean']*len(targets),
                          'human_reference_misses_out_of_9':cov['human_miss_fraction']*len(targets),
                          'top_three_scored_n':len(top_scored),'top_three_mean_available_score':float(np.mean(top_scored)),
                          'top_three_funded_n':sum(human[t['target_uid']]['raw_record'].get('proposal_status')=='Accepted' for t in top),
                          'top_three_ids':[t['target_uid'] for t in top]})
    out=result/'reviewer_question_checks';out.mkdir(exist_ok=True)
    report={'status':'post_hoc_descriptive','metadata':meta,'scientific_idea_counts':'not_estimated',
            'score_scale':'1–5, higher favorable; arithmetic mean of observed human overall scores per proposal',
            'all_scored_human_targets':len(means),'all_scored_human_mean':float(np.mean(list(means.values()))),
            'score_review_ids':{k:[uid for uid,_ in v] for k,v in scores.items()},'summaries':summaries,
            'limitations':['Only nine frozen held-out targets, six with human scores.',
                           'Top three is an illustrative post-hoc rank grouping, not a prespecified quality test.',
                           'Edge means use available scores only; missing scores are never imputed.',
                           'Peripherality and AI miss probability are different measures and depend on encoder.',
                           'Funding is an institutional outcome, not independent scientific value.',
                           'No p-values, independent replications, or literal scientific idea counts.'],
            'input_sha256':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in (source,rp,pp)}}
    (out/'edge_score_summary.json').write_text(json.dumps(report,indent=2)+'\n')
    with (out/'edge_score_targets.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(joined[0]));w.writeheader();w.writerows(joined)
    lines=['# Reviewer questions: idea counts and edge scores','',
           'Literal counts of scientific ideas and their occurrence frequencies are not estimated by the current analysis. Vendi is effective semantic richness; geometric omission counts unmatched proposal representations under a threshold. Neither defines shared scientific idea identities across proposals.','',
           'This post-hoc check joins the existing nine held-out coverage targets to observed human scores. Six of nine have numeric scores. No new idea labels, embeddings, matching thresholds, or provider requests were introduced.','',
           '| Encoder | Human misses / 9 | Expected AI misses / 9 (independent) | Peripherality–score rank correlation (n=6) | Mean available score among top 3 peripheral targets (n=2) | Funded among top 3 |',
           '|---|---:|---:|---:|---:|---:|']
    for r in summaries:
        if r['condition']=='G-independent':lines.append(f'| {r["encoder"]} | {r["human_reference_misses_out_of_9"]:.0f} | {r["expected_geometric_misses_out_of_9"]:.3f} | {r["peripherality_score_spearman"]:.3f} | {r["top_three_mean_available_score"]:.3f} | {r["top_three_funded_n"]}/3 |')
    lines+=['',f'Mean score among all 14 scored human proposals: {report["all_scored_human_mean"]:.3f}/5. Among the six scored held-out targets: {summaries[0]["held_out_mean_score"]:.3f}/5. These different subsets should not be treated as exchangeable quality comparisons.','',
            'The transposable-elements proposal is the most peripheral held-out target under BioLinkBERT and second under SPECTER2. It was accepted but has no numeric human score in the supplied records. Thus the current evidence does not establish that distinctive human edges are consistently highly scored.','']
    (out/'findings.md').write_text('\n'.join(lines))
    print(json.dumps({'output_dir':str(out),'held_out_scored_n':summaries[0]['scored_held_out_targets'],'human_scored_n':len(means)},indent=2))


if __name__=='__main__':main()
