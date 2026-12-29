"""Readable full-call report built solely from saved outputs and metric tables."""
from pathlib import Path
from collections import Counter,defaultdict
import json,csv,hashlib
import numpy as np
from full_5816366_workflow import ROOT,D,E,O,read,save,GEN,RUNS,open_run,stage_run_ids,export,BRANCH,NAME
def fmt(x):return 'NA' if x is None else f'{x:.3f}'
def short(m):return {'gpt-6.2-astra':'GPT','gemini-4-carbon':'Gemini','claude-opus-5-5':'Opus'}.get(m,m)
def table(head,rows):return '\n'.join(['| '+' | '.join(head)+' |','|'+'|'.join(['---']*len(head))+'|']+['| '+' | '.join(map(str,r))+' |' for r in rows])
def main(snapshot=False):
    if not snapshot:export()
    store=open_run(GEN);token_rows=[]
    for row in store.connection.execute("SELECT a.*,json_extract(j.spec_json,'$.model') model,json_extract(j.spec_json,'$.condition') condition,json_extract(j.spec_json,'$.slot_index') slot_index FROM attempts a JOIN jobs j USING(job_id)"):
        a=dict(row);usage=json.loads(a['usage_json']) if a['usage_json'] else {}
        token_rows.append({k:a[k] for k in ('attempt_id','job_id','number','model','condition','slot_index','status','error_class','error_message')}|{'input_tokens':usage.get('input_tokens'),'output_including_reasoning':usage.get('output_tokens'),'reasoning_tokens':usage.get('reasoning_tokens'),'truncated':str(a.get('error_message') or '').startswith('Truncated output:')})
    store.close();save(O/'audits/generation_token_usage.json',token_rows)
    truncation_counts=Counter((a['model'],a['condition']) for a in token_rows if a['truncated'])
    truncation_rows=[[short(m),c,n] for (m,c),n in sorted(truncation_counts.items())]
    facets=read(O/'tables/facets.json');summaries=read(O/'tables/review_call_summaries.json');presence=read(O/'tables/presence.json')
    generation=read(O/'audits/generation_yield.json');components=read(D/'component_records.json');claims=read(D/'review_claim_records.json')
    measurement_rows=[]
    for stage in RUNS:
        counts=Counter()
        for run in stage_run_ids(stage):
            store=open_run(run);counts.update(j['status'] for j in store.jobs());store.close()
        measurement_rows += [[stage,status,n] for status,n in sorted(counts.items())]
    measurement_blocks=read(O/'audits/review_claim_input_blocks.json')
    focus_rows=[[short(r['model']),r['metric'],r['paired_complete_targets'],r['positive_metric_pairs'],fmt(r['focus_over_independent_geometric_mean'])] for r in read(O/'tables/review_focus_contrasts.json') if r['representation']=='original_scientific' and r['component']=='whole' and r['stance']=='whole' and r['metric'] in ('spread','vendi_q1') and r['exclude_flagged_linkage']]
    yield_counts=Counter((j['model'],j['condition'],j['status']) for j in generation['jobs'])
    yrows=[[short(m),c,status,n] for (m,c,status),n in sorted(yield_counts.items())]
    def proposal_table(representation):
        result=[]
        for r in facets:
            if (r['task'],r['representation'],r.get('metric'))!=('proposal',representation,'spread'):continue
            q=next(x for x in facets if all(x[k]==r[k] for k in ('task','representation','component','stance','model','condition')) and x.get('metric')=='vendi_q1')
            result.append([short(r['model']),r['condition'],r['component'],r['human_present'],r['ai_present'],r['matched_present_n'],fmt(r['ai_over_human']),fmt(q['ai_over_human']),'yes' if r['native_observation_complete'] else 'NO'])
        return table(['Model','Condition','Component','Human present','AI present','Matched n','Spread AI/H','Vendi AI/H','Native observations complete'],result)
    def review_table(rep,exclude):
        result=[]
        for r in summaries:
            if (r['representation'],r['component'],r['stance'],r['metric'],r['exclude_flagged_linkage'])!=(rep,'whole','whole','spread',exclude):continue
            q=next(x for x in summaries if all(x[k]==r[k] for k in ('representation','component','stance','model','condition','exclude_flagged_linkage')) and x['metric']=='vendi_q1')
            result.append([short(r['model']),r['condition'],f"{r['complete_supported_targets']}/{r['eligible_targets']}",fmt(r['geometric_mean_ai_over_human']),fmt(q['geometric_mean_ai_over_human'])])
        return table(['Model','Condition','Complete supported targets','Spread AI/H','Vendi AI/H'],result)
    historical=[]
    for branch in ['original','rephrased']:
        p=ROOT/f'results/tables/synthesis/{branch}/double_compression_summary.csv'
        for r in csv.DictReader(p.open()):
            if r['field']=='whole' and r['is_primary']=='True' and r['facet'] in ('spread','richness'):
                historical.append({**r,'source_file':str(p.relative_to(ROOT)),'source_sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    save(O/'tables/ncems_audited_reference.json',historical)
    nc=[[r['text_version'],r['condition'],r['facet'],fmt(float(r['ai_value'])/float(r['human_value']))] for r in historical if r['task']=='proposals' and r['comparison']=='human_vs_pooled_ai']
    abstract_audit=[]
    for rid,c in components.items():
        a=c['scientific_abstract'];literal_errors=[x for x in a['citations'] if x.get('literal_citation') and x['literal_citation'] not in x['quote']]
        abstract_audit.append({'record_id':rid,'words':a['word_count'],'length_status':a['length_status'],'sentences':len(a['sentences']),'omitted_items':len(a['omitted_items']),'unresolved_count':len(a['unresolved']),'citation_literal_mismatch_count':len(literal_errors),'coverage_status':a['coverage_status']})
    save(O/'audits/abstract_coverage.json',abstract_audit)
    lengths=[]
    for r in read(D/'source_records.json'):lengths.append({k:r.get(k) for k in ('record_id','entity_kind','origin','model','condition')}|{'words':len(' '.join(s['text'] for s in r['sections']).split())})
    save(O/'tables/source_lengths.json',lengths)
    length_groups=defaultdict(list)
    for r in lengths:length_groups[(r['entity_kind'],r['model'],r['condition'])].append(r['words'])
    length_rows=[[task,short(model),condition,len(v),int(np.median(v)),min(v),max(v)] for (task,model,condition),v in sorted(length_groups.items())]
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    (O/'figures').mkdir(exist_ok=True)
    fig,axes=plt.subplots(2,2,figsize=(13,8))
    for i,rep in enumerate(['original_scientific','scientific_abstract_v1']):
        for j,metric in enumerate(['spread','vendi_q1']):
            rs=[r for r in facets if r['task']=='proposal' and r['representation']==rep and r.get('metric')==metric and r['ai_over_human'] is not None]
            ax=axes[i,j];labels=[short(r['model'])+' / '+r['condition'].replace('G-','')+f" (n={r['matched_present_n']}{'' if r['native_observation_complete'] else ', partial'})" for r in rs]
            for k,r in enumerate(rs):ax.barh(k,r['ai_over_human'],color='#355c7d' if 'independent' in r['condition'] else '#c06c84',alpha=1 if r['native_observation_complete'] else .5)
            ax.set_yticks(range(len(rs)),labels,fontsize=8);ax.invert_yaxis();ax.axvline(1,color='black',ls='--',lw=1);ax.set_title({'original_scientific':'Original proposals','scientific_abstract_v1':'Scientific abstracts'}[rep]+' / '+{'spread':'Spread','vendi_q1':'Vendi richness'}[metric]);ax.set_xlabel('AI / size-matched human');ax.set_xlim(0,max(1.2,max([r['ai_over_human'] for r in rs],default=1)*1.1))
    fig.suptitle(('IN PROGRESS — ' if snapshot else '')+'NOVO call 5816366: proposal diversity\nDescriptive one-call results; faded bars denote incomplete native observations')
    fig.tight_layout(rect=[0,0,1,.92]);fig.savefig(O/'figures/proposal_diversity.png',dpi=180);fig.savefig(O/'figures/proposal_diversity.pdf');plt.close(fig)
    # Review plot uses equal-target geometric mean ratios on complete panels.
    fig,axes=plt.subplots(1,2,figsize=(13,4.8))
    for ax,metric in zip(axes,['spread','vendi_q1']):
        rs=[r for r in summaries if r['representation']=='original_scientific' and r['component']=='whole' and r['stance']=='whole' and r['metric']==metric and r['exclude_flagged_linkage'] and r['geometric_mean_ai_over_human'] is not None]
        ax.barh(range(len(rs)),[r['geometric_mean_ai_over_human'] for r in rs],color=['#355c7d' if 'independent' in r['condition'] else '#c06c84' for r in rs]);ax.set_yticks(range(len(rs)),[short(r['model'])+' / '+r['condition'].replace('R-','')+f" ({r['complete_supported_targets']}/27 targets)" for r in rs],fontsize=8);ax.invert_yaxis();ax.axvline(1,color='black',ls='--',lw=1);ax.set_title({'spread':'Spread','vendi_q1':'Vendi richness'}[metric]);ax.set_xlabel('Equal-target geometric mean of AI/H ratios')
    fig.suptitle(('IN PROGRESS — ' if snapshot else '')+'Whole-review diversity, flagged linkage excluded\nSame-proposal comparisons; failed/incomplete panels are not zeros');fig.tight_layout(rect=[0,0,1,.9]);fig.savefig(O/'figures/review_diversity.png',dpi=180);plt.close(fig)
    words=[x['words'] for x in abstract_audit]
    report=f'''# Full non-persona NOVO call 5816366

This is a full-sized **development-call execution**, not a multi-call confirmatory result. It reports accepted outputs, all failures and explicit unsupported endpoints. No expert scientific validation is implied by successful API/schema checks.

## Schedule and yield

Three models × two proposal conditions × 28 slots = 168 scheduled proposals. Three models × two review conditions × 83 native reviews = 498 scheduled reviews of 28 human proposals. No personas; no generated proposal is silently substituted for a failed slot. Sequential chains retain full preceding accepted proposals and stop when a prerequisite fails. Reviews assess human proposals, not the generated proposals; proposal-quality ratings remain a separate unavailable endpoint.

{table(['Model','Condition','Status','Slots'],yrows)}

See `audits/generation_yield.json` for exact slot statuses. Missing panels are not zero-diversity sets. Results conditional on successful outputs can be selection-biased when refusal/failure rates differ by model. No fallback model or content-avoidance prompt was used.

Token-limit failures by model/condition (attempt counts, including any recovered retry):

{table(['Model','Condition','Truncated attempts'],truncation_rows)}

All models used the frozen 32,768-token output allowance. For Gemini this allowance includes reasoning; sequential history can consume nearly all of it before useful output. `audits/generation_token_usage.json` preserves per-attempt output/reasoning totals, errors and slot IDs. A technically failed chain measures generation feasibility under this resource policy, not a complete set's scientific diversity. No mid-run budget increase or hidden replacement was made.

## Measurement and representations

P05 v4 produced {len(components)} accepted component/abstract records. P10 produced {len(claims)} accepted review-appraisal records. P05 returns the full item inventory plus an abstract with sentence-to-item links, omitted items and citation evidence. All original source text is retained. The 300–450-word abstract target is soft; outside-target records are retained. Accepted abstract lengths: min {min(words) if words else 'NA'}, median {float(np.median(words)) if words else 'NA'}, max {max(words) if words else 'NA'}. See `audits/abstract_coverage.json` for omissions and unresolved fields.

{table(['Measurement stage','Status','Records'],measurement_rows)}

P10 inputs blocked by unavailable target P05 records: {len(measurement_blocks)} reviews; see `audits/review_claim_input_blocks.json`. Failed P05/P10 records remain available in original-text analyses, but do not enter their derived representation. This is measurement missingness, not absence of a scientific component.

The initial P05 v3 batch was stopped after citation numbers repeated in a source could not be located uniquely. V4 asks for a unique surrounding passage and preserves the literal marker separately. Only v4 records enter this measurement; v3 attempts remain archived. P06 is retired and P07 was not used. Semantically wrong or omitted material cannot be ruled out by exact quotations and valid IDs alone.

P05/P10 measurement batches overlap generation only to reduce elapsed time. Each request still measures one proposal or review; these queue partitions are not additional experimental conditions or batch-generation prompts. The registry records disjoint target IDs; assignment depends on availability, with identical prompts/model/settings across batches. There is no selection based on diversity outcomes. Any credit-rejection recovery retains the same job, payload and remaining attempt allowance.

Source text lengths (whitespace-delimited words):

{table(['Task','Model','Condition','Records','Median words','Min','Max'],length_rows)}

Length and source-format differences can influence original-text geometry. The abstract and component views are representation sensitivities, not proof that every such difference has been eliminated.

`tables/common_support_representation_facets.json` compares original text and abstracts using identical proposal IDs and size-matching draws within each model/condition. This separates representation changes from the different available cohorts caused by failed extraction; the main original-text table still retains all original proposals.

Encoder: BioLinkBERT-large, revision `1eb6d81c5fc1c42d3a43c71956b0e526558ae053`, full content-token coverage, 448-token chunks/64 overlap, each token counted once, final L2 normalization. The primary whole view is `scientific_abstract_v1`; original text is a sensitivity. Component metrics use complete P05 item texts, not components re-extracted from the abstract. Review views use original narratives and P10 appraisals, with explicit missingness for absent strengths/weaknesses/components.

## Proposal results: scientific abstracts

{proposal_table('scientific_abstract_v1')}

## Proposal results: original text sensitivity

{proposal_table('original_scientific')}

![Proposal comparison](figures/proposal_diversity.png)

## Proposal results: scientific components

{proposal_table('extracted_provisional')}

Ratios below 1 indicate lower within-set spread/effective richness. Vendi is a kernel-based effective number, not a literal count of ideas. Component absence is reported separately from diversity conditional on presence. Missing extraction or generation records are distinguished from absent science.

`tables/common_support_component_facets.json` repeats component comparisons using proposals with all five components present, holding proposal IDs and size-matching draws fixed across components. `tables/common_support_component_contrasts.json` reports paired differences between component log ratios on this common support, without single-call p-values. This sensitivity can itself select for proposals with explicit hypotheses and must be read alongside presence counts.

## Review results

Each AI panel is compared only with the human reviews of that same proposal, then log ratios are averaged with equal weight per complete supported target. Shared reviewers and proposal targets are not independent calls. No population p-values or confidence intervals are assigned.

All targets, original review text:

{review_table('original_scientific',False)}

Excluding the previously flagged possible linkage mismatch for proposal 1188562:

{review_table('original_scientific',True)}

P10 whole-appraisal sensitivity, flagged target excluded:

{review_table('appraisal_provisional',True)}

![Review comparison](figures/review_diversity.png)

Focus-versus-independent intervention comparisons on the **same complete targets in both conditions**, flagged linkage excluded:

{table(['Model','Metric','Paired targets','Positive metric pairs','Focus / independent'],focus_rows)}

Do not infer an intervention effect by subtracting two summaries supported by different target sets. The full `tables/review_focus_contrasts.json` records paired support and undefined log contrasts when a metric is zero.

The full table includes strengths, weaknesses and each scientific component. Some panels contain fewer than two explicit appraisals of a kind and cannot support its diversity score. P10 may retain resource/administrative claims in the whole-appraisal view; it is not a guaranteed science-only filter. Source review length/language and missing attachments can differ from AI inputs. Original and appraisal views expose some of this representation sensitivity but do not establish recognition accuracy.

## Additional facets and scaling

`tables/proposal_secondary_facets.json` contains k=3 geometric coverage when supported, a matched split-half human-reference coverage baseline for n≥8, unbiased fixed-sigma=1 RBF MMD² (negative finite-sample values retained), and descriptive Ripley excess against 499 same-size subsets of the pooled cloud over its 1st–50th percentile radii. These are geometry/representation diagnostics, not expert scientific omission or independent-reference validation. No permutation/reference draws become additional call replicates.

`tables/facets.json` includes Vendi q2, participation ratio, effective rank, nearest-neighbor isolation, leave-one-out centroid dispersion and Vendi q2/q1. Dimensionality is bounded by n−1. Incomplete/present-support panels use deterministic without-replacement size matching with up to 200 draws (seed 5816366); native n is not reduced or relabeled. `tables/presence.json` retains observed/present/native denominators.

`tables/vendi_accumulation.json` evaluates observed budgets up to the accepted panel size, using chronological prefixes for sequential generation and subset averages for independent generation. It compares both matched-budget human richness and the full available human reference. These curves do not estimate literal idea counts or extrapolate beyond the generated budget.

`tables/vendi_worked_example.json` gives three actual human abstracts, their complete cosine-similarity matrix, eigenvalues of K/n and resulting Vendi score. The executed results notebook displays this text-to-matrix-to-score trace. Each normalized proposal vector contributes one row; the richness score belongs to the set.

## Original NCEMS / 08-24 audited reference

{table(['NCEMS branch','Condition','Facet','Pooled AI/H'],nc)}

The original NCEMS headline branch used rephrased text; baseline pooled proposal spread/Vendi ratios were approximately 0.704/0.742, while its original-text baseline was approximately 1.016/0.956. NCEMS review contraction was condition-dependent; its baseline whole-review spread/richness p-values were approximately .070/.092. The historical one-at-a-time condition is not NOVO's sequential-be-different intervention, and its persona condition is not NOVO focus diversity.

NOVO has different calls, newer models, one-pass generation, P05-derived abstracts and full-content pooling; NCEMS used 23 proposals and first-512 pooling. Historical NCEMS numbers are contextual benchmarks, not a direct statistical replication. `tables/ncems_audited_reference.json` preserves source rows and hashes. A new NCEMS abstract comparison requires remeasurement under the same P05 protocol.

## Endpoints still unavailable

One call cannot supply between-call/family inference. Literal idea counts need expert coding; quality and distinctive-edge ratings need blinded raters; review recognition needs an expert opportunity set and matched judgments. AI numeric scores remain null because call-native scoring anchors are not verified, so funding AUC is unavailable. The existing NCEMS literature corpus has 39,538 articles but is not a time-eligible, scope-validated NOVO reference with matching full-content embeddings; no PubMed novelty conclusion is reported. These gaps are not filled with synthetic judgments or copied NCEMS calibrations.

## Files and reproducibility

Generated text and readable abstracts: `data/NOVO-data/generated/5816366/full_nonpersona_v2/`. Source records, extracted records and embedding caches: `data/NOVO-data/prepared/full_5816366_v1/`. Analytical tables/figures and audits: this results directory. Run `scripts/novo/full_5816366_workflow.py` for local export/preparation/embedding and `scripts/novo/analyze_5816366_full.py` / `report_5816366_full.py` for saved-artifact analyses. No report-generation command sends data to an API. The notebook is an interactive results interface; bulk API work is independent of its session.
'''
    if BRANCH=='gemini':
        report=report.replace('full_5816366_v1/',NAME+'/')
        report=report.replace('## Measurement and representations','## Measurement and representations\n\nThis branch uses gemini-3.8-flash with medium thinking and a 32,768-token output allowance through the Google Batch API for every P05/P10 request. Earlier Astra measurements remain archived and are not pooled. The 56 Astra-generated proposals and 166 reviews are preserved with their original identity. Future OpenAI generation uses gpt-5.6-sol in a separately versioned run; it does not rename this call’s Astra outputs.')
    if BRANCH=='gemini':
        report=report.replace('P05/P10 measurement batches overlap generation only to reduce elapsed time. Each request still measures one proposal or review; these queue partitions are not additional experimental conditions or batch-generation prompts. The registry records disjoint target IDs; assignment depends on availability, with identical prompts/model/settings across batches. There is no selection based on diversity outcomes. Any credit-rejection recovery retains the same job, payload and remaining attempt allowance.', 'Generation finished before this Gemini-only branch. Separate human P05, AI P05 and P10 queues use one source record per request. P05 v6 clarifies serialization and local quote offsets of optional components and item IDs after the v4 Gemini pilot failed one of four targets; that pilot remains archived and is not pooled. All records in this branch use the same stage-specific prompts and settings.')
    if snapshot:report='# IN-PROGRESS SNAPSHOT — not the final study report\n\nGeneration is still active. OpenAI extraction is paused after credit_balance_exhausted. Counts and results below describe only this saved snapshot; missing measurements are not scientific absence.\n\n'+report
    (O/'report.md').write_text(report)
    print({'report':str(O/'report.md'),'abstracts':len(components),'review_extractions':len(claims)})
if __name__=='__main__':main()
