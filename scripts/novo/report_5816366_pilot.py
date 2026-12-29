"""Build a transparent report and executable results notebook from saved analyses."""
from pathlib import Path
import csv,json,hashlib,sys
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import TwoSlopeNorm
import nbformat
ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'data/NOVO-data/prepared/pilot_5816366_downstream_v1'
O=ROOT/'results-NOVO/pilot_5816366_downstream_v1'
def read(p):return json.loads(p.read_text())
def save(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
def model(x):return {'gpt-6.2-astra':'GPT','gemini-4-carbon':'Gemini','claude-opus-5-5':'Opus'}.get(x,x)
def table(headers,rows):return '\n'.join(['| '+' | '.join(headers)+' |','|'+'|'.join(['---']*len(headers))+'|']+['| '+' | '.join(map(str,r))+' |' for r in rows])
def fmt(x):return 'NA' if x is None else f'{x:.3f}'
def main():
 results=read(O/'tables/facet_results.json');presence=read(O/'tables/component_presence.json')
 sources=read(D/'source_records.json');components=read(D/'component_records.json');claims=read(D/'review_claim_records.json')
 selected=[r for r in results if r.get('metric') in ('spread','vendi_q1') and r['status']=='descriptive_pilot']
 def compact(task,representation,stance='whole'):
  out=[]
  for r in selected:
   if (r['task'],r['representation'],r['stance'],r['metric'])!=(task,representation,stance,'spread'):continue
   v=next(x for x in selected if all(x[k]==r[k] for k in ('task','representation','component','stance','model','condition')) and x['metric']=='vendi_q1')
   out.append([model(r['model']),r['condition'],r['component'],r['n'],fmt(r['ai_over_human']),fmt(v['ai_over_human'])])
  return table(['Model','Condition','View','Matched n','Spread AI/H','Vendi AI/H'],out) if out else 'Not estimable: fewer than two present records in the human or AI reference.'
 # Preserve the exact audited NCEMS source rows used for historical comparison.
 historical=[]
 for branch in ('rephrased','original'):
  path=ROOT/f'results/tables/synthesis/{branch}/double_compression_summary.csv'
  for r in csv.DictReader(path.open()):
   if r['field']=='whole' and r['is_primary']=='True' and r['facet'] in ('spread','richness'):
    historical.append({**r,'source_file':str(path.relative_to(ROOT)),'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
 save(O/'tables/ncems_audited_reference.json',historical)
 nc=[]
 for r in historical:
  if r['comparison']=='human_vs_pooled_ai' and r['task']=='proposals':
   nc.append([r['text_version'],r['condition'],r['facet'],fmt(float(r['ai_value'])/float(r['human_value']))])
 # Presence-aware scientific-component heatmap (unvalidated extraction).
 comps=['research_question','hypothesis','methods','datasets','contribution']
 cells=sorted({(r['model'],r['condition']) for r in selected if r['task']=='proposal' and r['representation']=='extracted_provisional'})
 fig,axs=plt.subplots(1,2,figsize=(13,4.8))
 for ax,metric in zip(axs,['spread','vendi_q1']):
  z=np.full((len(cells),len(comps)),np.nan);ns=np.zeros(z.shape,int)
  for i,(m,c) in enumerate(cells):
   for j,k in enumerate(comps):
    match=[r for r in selected if (r['task'],r['representation'],r['model'],r['condition'],r['component'],r['metric'])==('proposal','extracted_provisional',m,c,k,metric)]
    if match:z[i,j]=match[0]['ai_over_human'];ns[i,j]=match[0]['n']
  norm=TwoSlopeNorm(vmin=0,vcenter=1,vmax=max(1.5,float(np.nanmax(z))))
  im=ax.imshow(z,norm=norm,cmap='RdBu',aspect='auto')
  for i in range(len(cells)):
   for j in range(len(comps)):ax.text(j,i,'NA' if np.isnan(z[i,j]) else f'{z[i,j]:.2f}\nn={ns[i,j]}',ha='center',va='center',fontsize=9)
  ax.set_xticks(range(5),['Question','Hypothesis','Methods','Data','Contribution'],rotation=25,ha='right');ax.set_yticks(range(len(cells)),[model(m)+' / '+c.replace('G-','') for m,c in cells],fontsize=8);ax.set_title(metric+' (AI / human)');fig.colorbar(im,ax=ax,shrink=.7)
 fig.suptitle('Scientific components: provisional LLM extraction, presence-conditioned\nNo external scientific validation; NA means insufficient present support')
 fig.tight_layout(rect=[0,0,1,.9]);fig.savefig(O/'figures/proposal_components.png',dpi=180);plt.close(fig)
 # Counts and source lengths are necessary interpretive context.
 lengths=[]
 for r in sources:lengths.append({k:r.get(k) for k in ['record_id','entity_kind','origin','model','condition']}|{'words':len(' '.join(s['text'] for s in r['sections']).split())})
 save(O/'tables/source_lengths.json',lengths)
 stage_rows=[
 ['00 / generation','Existing pilot ingested','28 human proposals; 83 human reviews in call; 11 accepted AI proposals; 18 accepted AI reviews of one human proposal.'],
 ['00c extraction',f'{len(components)} proposal extractions; {len(claims)} review extractions','Source/schema checks completed. P06 is retired by user decision (2026-11-20); no audit API is required. External scientific validation remains separate.'],
 ['00c neutral rephrase','Not run','Plan requires externally validated extraction and neutral-coverage validation; primary neutral representation is unavailable.'],
 ['01a / 01b embeddings','Run','Pinned BioLinkBERT; full text and component/appraisal views. Legacy first-512 sensitivity also run.'],
 ['02 / 03 facets','Run where estimable','Spread, Vendi q1/q2, participation ratio, effective rank, nearest-neighbor isolation, leave-one-out centroid dispersion; fixed-bandwidth whole-text MMD displacement diagnostic.'],
 ['02 / 03 coverage and evenness','Not estimable as planned','n=2–3 cannot support primary k=3 geometric neighborhoods; no independently calibrated Ripley null.'],
 ['04 synthesis / inference','Descriptive only','One call/family cannot support between-call inference. No p-values or confidence claims.'],
 ['04a literal ideas / scaling','Only observed Vendi n=2–3','No expert idea-incidence codebook; no extrapolation to a human-richness crossing. Vendi is not a literal idea count.'],
 ['04b quality / distinctive edges','Unavailable','No blinded expert quality scores for generated proposals or calibrated expert scientific matches.'],
 ['Review recognition / funding','Unavailable','No expert opportunity/strength/weakness ground truth; one reviewed target; AI scoring anchors unverified and scores null.'],
 ['05 figures','Run','Whole-text ratios and component heatmap; this report and executed pilot notebook.']]
 save(O/'tables/stage_status.json',[dict(zip(['stage','status','reason'],r)) for r in stage_rows])
 audit=read(D/'component_audit_records.json') if (D/'component_audit_records.json').exists() else {}
 audit_summary={'accepted_historical':len(audit),'expected_current':0,'source_records':len(components),'scientific_validation':'not externally validated','execution_status':'retired_by_user_2026-11-20','note':'Historical audit was never run. No further P06 approval is pending.'}
 audit_text='retired by user decision on 2026-11-20 and never executed; no P06 approval is pending. Deterministic source/schema checks remain in P05'
 save(O/'audits/component_audit_summary.json',audit_summary)
 examples=read(O/'tables/vendi_worked_examples.json');e=examples[0]
 contrast=read(O/'tables/condition_contrasts.json')
 text=f'''# NOVO call 5816366: downstream pilot results

Analysis date: 2026-11-19; workflow status updated 2026-11-20. **Exploratory pilot, not the planned full-call confirmatory experiment.**

## Main finding

Every available model/condition panel has lower whole-text spread and cosine-kernel effective richness than the size-matched human reference. Sequential differentiation and varied review focus increase spread relative to their respective independent conditions in this pilot. These observations do not establish a population effect, literal idea loss, proposal quality, or reviewer recognition accuracy.

## Data and estimand

- Call has 28 human proposals and 83 human reviews. The analyzed review comparison uses only the three human reviews of proposal `novo:proposal:1187693`, matching the target of all 18 AI reviews.
- AI proposals: Gemini independent 3, sequential-different 2; GPT independent 3, sequential-different 3. The missing third Gemini sequential output is not imputed. No accepted Opus proposal panel exists.
- AI reviews: Gemini, GPT and Opus each have 3 independent and 3 focus-diverse reviews. They review an **applicant proposal**, not the generated AI proposals.
- Proposal references average all without-replacement human subsets of size n (3276 subsets for n=3; 378 for n=2). Each model/condition remains separate. Component absence reduces the present-text comparison sample; no absent component becomes an empty embedding or zero-diversity observation.
- Ratios divide the AI metric by the mean matched-human-subset metric. Exported 2.5–97.5% ranges describe **human subset variation**, not confidence intervals. Reviews compare the same target and matched present panel size. Sequential outputs are dependent by design.
- Whole-text proposal eligibility is the prepared pilot selection, not a completed independent scientific eligibility audit. Complete native panels still require 28 AI proposals per model/condition.

## Whole-text proposals

{compact('proposal','original_scientific')}

A concrete illustration: the three Gemini independent titles all concern bedside electrochemical aptamer sensing for beta-lactam drug monitoring (one specifies meropenem). Its two sequential titles instead concern a protease sensor for colorectal anastomotic leakage and bacterial trans-sialidases for converting dairy whey into 3′-sialyllactose. This source-level observation helps explain the spread difference; it is not an expert-adjudicated count of distinct ideas. Full generated texts remain in the data export.

## Whole-text reviews

{compact('review','original_scientific')}

Ratios below 1 indicate lower diversity. Vendi ratios close to 1 are not percentages of shared ideas: the effective-count scale has a floor of 1 and depends on sample size and kernel.

![Whole-text comparison](figures/whole_text_comparison.png)

## Intervention contrasts

{table(['Task','Model','Intervention / independent','Common n','Spread ratio','Vendi ratio'],[[r['task'],model(r['model']),r['comparison'],r['n'],fmt(r['spread_ratio']),fmt(r['vendi_ratio'])] for r in contrast])}

Proposal contrasts use the first two slots in both conditions to preserve the sequential chronology and a common budget. They are descriptive and sensitive to the particular first two draws; they are not the same statistic as the full available-panel table above. Review contrasts use all three slots.

## Scientific components

P05 extracted question, hypothesis, methods, datasets and contribution from all accepted texts with identical measurement prompts. These are **LLM-extracted and source-checked, not expert-validated**. P06 audit: {audit_text}. Retiring the API audit does not automatically confer external scientific validation.

{compact('proposal','extracted_provisional')}

Descriptively, methods remain narrow across all four panels (spread ratios approximately 0.25–0.53). GPT sequential differentiation broadens questions and contributions, while its methods ratio is slightly lower than in the independent panel (approximately 0.43 versus 0.47). Thus the whole-proposal improvement does not imply improvement in every scientific component. No formal component-interaction test is supported by this single call. Human hypotheses are present in 20/28 extracted records; the GPT sequential panel has too few explicit hypotheses for a diversity comparison, which is not scored as failure.

![Components](figures/proposal_components.png)

The full denominator ledger is `tables/component_presence.json`. Comparing components conditions on presence, so a lower ratio cannot be interpreted as the absence of that component. Hypotheses are not obligatory for every project type.

## Extracted review appraisals

P10 preserves explicit strengths, weaknesses and neutral appraisals with source support. The whole-appraisal view may still contain resource/administrative material; it is not a guaranteed science-only filter. In particular, the human review describing the applicant as young/talented is retained as a resource appraisal. Five-component views exclude resource-only claims. Patent/feasibility comments and ambiguous positive statements illustrate why expert validation remains necessary.

Whole appraisal:

{compact('review','appraisal_provisional')}

Explicit strengths:

{compact('review','appraisal_provisional','strength')}

Explicit weaknesses:

{compact('review','appraisal_provisional','weakness')}

Insufficient-present-support cells are not displayed as numerical comparisons; they remain explicitly marked in `facet_results.json`. Only one human reviewer has an extracted explicit weakness appraisal, so a whole-weakness diversity comparison is unavailable. Recognition/omission accuracy requires a separately validated opportunity set; these text metrics cannot establish whether reviewers correctly identified strengths or weaknesses.

## Worked Vendi example

For {model(e['model'])} / {e['condition']}, the proposal vectors have cosine similarity matrix:

```json
{json.dumps(np.round(e['cosine_similarity_matrix'],5).tolist())}
```

Divide this Gram matrix by n. Its eigenvalues are {np.round(e['normalized_kernel_eigenvalues'],6).tolist()}. Compute `exp(-sum(lambda * log(lambda)))`: **{e['vendi_q1']:.6f}** effective proposals. Identical unit vectors would give 1; orthogonal unit vectors would give n. This is a similarity-weighted effective number, **not a count of distinct scientific ideas**. The complete IDs and unrounded values are in `tables/vendi_worked_examples.json`.

Observed accumulation is saved for n=2 and n=3 where available. There are too few generated proposals to estimate how many AI proposals would match the richness of 28 humans.

## Comparison with original NCEMS / 08-24 audited results

The following are original exported NCEMS **pooled-AI proposal** results, shown only as historical reference:

{table(['NCEMS text branch','Condition','Facet','AI / human'],nc)}

The NOVO pilot agrees directionally with the NCEMS **rephrased primary** result: reduced AI proposal spread and effective richness. However, the NCEMS original-text pooled baseline spread ratio is about 1.016, whereas every available NOVO panel has a ratio below 1. Thus the original analysis itself demonstrates representation sensitivity; we cannot call NOVO a numerical replication of the published headline result.

The audited NCEMS review result was condition-dependent: baseline whole-review spread and richness did not meet conventional significance thresholds (p≈.070 and .092); one-at-a-time/persona conditions showed stronger contraction. NOVO here has lower descriptive review diversity in all panels, with focus-diverse reviews less contracted than independent reviews. No inference or significance comparison is justified from one NOVO target.

NCEMS used 23 proposals, older model versions, different scientific calls, a primary rephrased-text branch, and first-512-token BioLinkBERT pooling. NOVO uses 2–3 AI proposals, one-pass generation, and full-content chunk pooling. The legacy-algorithm sensitivity below retains the first-512 procedure but does not reproduce the NCEMS population or prompts. NCEMS “one-at-a-time” is **not** the NOVO sequential-be-different intervention; NOVO review focus diversity is **not** a biographical persona condition. Lower NOVO Vendi percentage changes cannot establish weaker compression because its n is much smaller.

Legacy first-512 original-text proposal sensitivity:

{compact('proposal','legacy512_original')}

Historical numbers were read from `results/tables/synthesis/{{original,rephrased}}/double_compression_summary.csv`, with exact rows and SHA-256 hashes in `tables/ncems_audited_reference.json`, and interpreted against `docs/drafts/2026-08-24_facet_diversity_audited_results.md` and `docs/plans/analysis_plan_v2.md`.

## End-to-end execution and limits

{table(['Notebook stage','Status','Details'],stage_rows)}

The general notebooks are interactive orchestration templates. The dedicated `notebooks-NOVO/06_pilot_5816366_results.ipynb` loads the actual saved measurements, verifies core arithmetic, and displays this pilot. We did not execute empty notebook placeholders and label them complete analyses.

## Reproducibility and storage

- Generated proposals/reviews: `data/NOVO-data/generated/exports/pilot_5816366_current/tables/`. Measurement records remain under `data/NOVO-data/generated/`: P05 and P10 were executed; the separate unexecuted P06 run is historical and retired, with dispatch disabled.
- Source text, extraction records, embeddings and validation packets: `data/NOVO-data/prepared/pilot_5816366_downstream_v1/`.
- Only analytical metrics, figures, audit summaries and reports are stored here in `results-NOVO/pilot_5816366_downstream_v1/`.
- Encoder: `michiyasunaga/BioLinkBERT-large`, immutable revision `1eb6d81c5fc1c42d3a43c71956b0e526558ae053`, 1024 dimensions. Full-content 448-token chunks with 64-token overlap, unique-token mean pooling and L2 normalization; no source-text truncation. Legacy sensitivity includes special tokens and truncates at 512.
- Measurement model: gpt-6.2-astra, frozen prompts v2 (P05 and P10 executed; P06 retired and never executed; P07 not run); shared measurement-model bias is possible. External-validation flags are never set by API output.
- All seven estimable within-set diagnostics, presence counts, original pairwise distances, fixed-sigma RBF displacement, observed accumulation and stage gates are exported as JSON. Displacement is not a directional compression statistic; its unbiased finite-sample estimate may be negative.
- Centered dimensionality is bounded by n−1 here; n=2 panels have rank at most 1. Participation ratio/effective rank and nearest-neighbor diagnostics are retained for transparency, not interpreted as strong evidence about scientific dimensionality or edge novelty.
- Recompute metrics with `PYTHONPATH=src python scripts/novo/analyze_5816366_pilot.py`; rebuild report/notebook with `PYTHONPATH=src python scripts/novo/report_5816366_pilot.py`. These commands reuse saved embeddings and make no API calls.

## What is needed to complete the planned study

Complete 28-proposal panels for each eligible model/condition, generate matched reviews across the intended human and AI targets, validate component/rephrase coverage externally, and supply expert idea/quality/recognition annotations. Multiple independent calls/families are needed for the planned population inference. The missing evidence cannot be replaced by additional permutations of this single smoke sample.
'''
 (O/'report.md').write_text(text)
 if '--report-only' in sys.argv:
  print('Updated report from saved artifacts');return
 nb=nbformat.v4.new_notebook();nb.metadata.kernelspec={'display_name':'NOVO analysis','language':'python','name':'novo-analysis'}
 nb.cells=[nbformat.v4.new_markdown_cell('# NOVO call 5816366: executed pilot results\nLoads real saved artifacts; no API calls. Exploratory, one call. See the report for unavailable planned endpoints.'),nbformat.v4.new_code_cell(f"from pathlib import Path\nimport json, numpy as np\nfrom IPython.display import display, Markdown, Image\nROOT=Path({str(ROOT)!r})\nO=ROOT/'results-NOVO/pilot_5816366_downstream_v1'\nD=ROOT/'data/NOVO-data/prepared/pilot_5816366_downstream_v1'\nread=lambda p: json.loads(p.read_text())\nrows=read(O/'tables/facet_results.json')\nprint('Metric/status rows:',len(rows))"),nbformat.v4.new_code_cell("original=read(D/'original_embeddings.json')\nassert not original['blocked']\nx=np.asarray([r['vector'] for r in original['records']])\nassert x.shape==(60,1024) and np.isfinite(x).all()\nassert np.allclose(np.linalg.norm(x,axis=1),1,atol=1e-5)\nfor e in read(O/'tables/vendi_worked_examples.json'):\n    K=np.asarray(e['cosine_similarity_matrix']); w=np.linalg.eigvalsh(K/len(K)); w=w[w>1e-12]\n    actual=float(np.exp(-np.sum(w*np.log(w))))\n    assert np.isclose(actual,e['vendi_q1'],atol=1e-8)\n    assert 1-1e-8<=actual<=len(K)+1e-8\nassert all(r.get('p_value') is None for r in rows)\nfor r in rows:\n    if r['representation']=='original_scientific' and r['task']=='proposal' and r['status']=='descriptive_pilot':\n        assert r['human_subsets']=={2:378,3:3276}[r['n']]\n        assert np.isclose(r['ai_over_human'],r['ai_value']/r['human_value'])\nprint('Verified 60 unit vectors, Vendi arithmetic, exhaustive human subsets, ratios and no inferential p-values.')"),nbformat.v4.new_code_cell("display(Image(filename=str(O/'figures/whole_text_comparison.png')))\ndisplay(Image(filename=str(O/'figures/proposal_components.png')))"),nbformat.v4.new_code_cell("display(Markdown((O/'report.md').read_text()))"),nbformat.v4.new_code_cell("for filename in ['condition_contrasts.json','observed_vendi_accumulation.json','displacement_diagnostics.json','stage_status.json']:\n    print('\\n'+filename)\n    display(read(O/'tables'/filename))")]
 nbformat.write(nb,ROOT/'notebooks-NOVO/06_pilot_5816366_results.ipynb')
 print({'report':str(O/'report.md'),'components':len(components),'review_claims':len(claims),'audit':audit_summary})
if __name__=='__main__':main()
