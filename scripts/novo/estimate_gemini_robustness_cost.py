"""Offline costs for optional ten-call cross-model checks; selects no study cohort."""
import json
import random
import statistics
from estimate_full_dataset_cost import ROOT, SOURCE, PILOT, read, calibration, project


def main():
    docs=[read(p) for p in sorted(SOURCE.glob('*.json'))]
    cal,measurement=calibration()
    eligible=sorted((d for d in docs if str(d['call']['call_id'])!=PILOT),key=lambda d:(len(d['proposals']),str(d['call']['call_id'])))
    # Fixed size strata for a cost sensitivity exercise, not the frozen cohort.
    strata=[eligible[:19],eligible[19:38],eligible[38:]]
    rng=random.Random(20261120)
    samples=[]
    for _ in range(1000):
        samples.append([str(d['call']['call_id']) for group,n in zip(strata,[3,4,3]) for d in rng.sample(group,n)])
    results={}
    for matched in [False,True]:
        base=project(docs,cal,measurement,matched_length=matched,stop_pattern=False,active_models=[])
        baseline={r['call_id']:r['incremental_usd'] for r in base['per_call']}
        for scope in ['independent_only','all_four_conditions']:
            extra={} if scope=='all_four_conditions' else {'proposal_conditions_override':['G-independent'],'review_conditions_override':['R-independent']}
            projected=project(docs,cal,measurement,matched_length=matched,stop_pattern=False,active_models=['gpt-5.6-sol','claude-opus-5-5'],**extra)
            increments={r['call_id']:r['incremental_usd']-baseline[r['call_id']] for r in projected['per_call']}
            values=sorted(sum(increments[c] for c in ids) for ids in samples)
            key=('longer' if matched else 'pilot_length')+'_'+scope
            results[key]={'median_additional_usd':statistics.median(values),'p10_additional_usd':values[99],'p90_additional_usd':values[899],
                          'per_call_additional_usd':increments}
    out={'status':'proposal_cost_sensitivity_not_selected_cohort','date':'2026-11-20','n_new_calls':10,
         'simulation':{'draws':1000,'seed':20261120,'call_size_strata_sizes':[19,19,18],'calls_drawn_per_stratum':[3,4,3]},
         'assumptions':['Each added model generates N proposals and R reviews in selected conditions, not ten individual outputs.',
                        'OpenAI/Opus use standard pricing as in the previous estimator; no unimplemented Batch discount assumed.',
                        'Includes Flash Batch extraction of additional AI content; existing human extraction is not charged twice.',
                        'Preserves current pilot; illustrative ten-call samples drawn from the remaining 56.',
                        'All-slot cost sensitivity; no claim of adequate statistical power or generalization.',
                        '10th–90th percentiles reflect call-subset selection only, not uncertainty in prices, lengths, reasoning, or failures.'],
         'results':results}
    (ROOT/'docs/plans/NOVO_gemini_robustness_cost.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps({k:{a:round(b) for a,b in v.items() if a!='per_call_additional_usd'} for k,v in results.items()},indent=2))


if __name__=='__main__':main()
