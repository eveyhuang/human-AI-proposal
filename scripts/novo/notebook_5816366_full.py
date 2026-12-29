"""Build the interactive results interface; no network or generation calls."""
from pathlib import Path
import nbformat as nb
from full_5816366_workflow import NAME,BRANCH,O,D
ROOT=Path(__file__).resolve().parents[2]
cells=[]
def md(s):cells.append(nb.v4.new_markdown_cell(s))
def code(s):cells.append(nb.v4.new_code_cell(s))
md('''# NOVO call 5816366 — full non-persona run

This notebook reads completed, versioned outputs. Bulk API work runs through the persistent CLI job store independently of this notebook. Restarting or running these cells does not send source data or create paid API calls.

The experiment schedules 168 proposals and 498 reviews of 28 human proposals. Failed slots remain missing. P05 v4 supplies source-linked abstracts and complete components; P06 is retired and P07 is unused. This is a descriptive one-call development analysis, not a multi-call confirmatory test.''')
code('''from pathlib import Path
import json, pandas as pd, numpy as np
from IPython.display import display, Markdown, Image
ROOT=Path.cwd()
while not (ROOT/'src/NOVO').is_dir():
    if ROOT.parent==ROOT: raise RuntimeError('Open notebook from repository')
    ROOT=ROOT.parent
OUT=ROOT/'results-NOVO/full_5816366_v1'
DATA=ROOT/'data/NOVO-data/prepared/full_5816366_v1'
def read(path): return json.loads(path.read_text())
audit=read(OUT/'audits/final_integrity.json')
assert audit['status']=='passed'
display(audit)''')
md('## Generation yield and missing panels\nCounts refer to scheduled slots. Sequential proposals depend on all prior accepted proposals; a failed prerequisite stops that chain.')
code("jobs=pd.DataFrame(read(OUT/'audits/generation_yield.json')['jobs'])\ndisplay(jobs.groupby(['model','condition','status']).size().unstack('status',fill_value=0))")
md('## Whole-proposal comparison\nAI/human ratios below one indicate lower effective diversity or spread. Partial panels use equal-size subsets and do not constitute a complete native-size comparison.')
code("facets=pd.DataFrame(read(OUT/'tables/facets.json'))\np=facets.query(\"task=='proposal' and component=='whole' and metric in ['spread','vendi_q1']\")\ndisplay(p[['model','condition','representation','metric','matched_present_n','native_observation_complete','human_value','ai_value','ai_over_human']])\ndisplay(Image(filename=str(OUT/'figures/proposal_diversity.png')))")
md('## Scientific components\nAbsence of a component is recorded separately. Metrics are conditional on at least two present observations in each group.')
code("display(facets.query(\"task=='proposal' and representation=='extracted_provisional' and metric in ['spread','vendi_q1']\")[[ 'model','condition','component','metric','human_observed','human_present','ai_observed','ai_present','matched_present_n','ai_over_human']])")
md('## Reviews within the same proposal\nEach AI panel is compared to the human panel for that proposal. Call summaries weight complete supported targets equally. The flagged source linkage is excluded in the displayed sensitivity.')
code("reviews=pd.DataFrame(read(OUT/'tables/review_call_summaries.json'))\ndisplay(reviews.query(\"component=='whole' and stance=='whole' and metric in ['spread','vendi_q1'] and exclude_flagged_linkage\"))\ndisplay(Image(filename=str(OUT/'figures/review_diversity.png')))")
md('## A concrete Vendi calculation\nEach proposal is converted to a source-linked abstract, then a normalized embedding. Vendi is assigned to the **set**, not to a single proposal. For this three-proposal example, calculate the cosine similarity matrix K, its normalized eigenvalues, and exp(−Σ λ log λ).')
code("worked=read(OUT/'tables/vendi_worked_example.json')\nfor r in worked['records']: display(Markdown('**'+r['record_id']+'**\\n\\n'+r['abstract']))\ndisplay(pd.DataFrame(worked['kernel']))\ndisplay({'eigenvalues_K_over_n':worked['eigenvalues'],'vendi_effective_diversity':worked['vendi_q1'],'spread':worked['spread']})")
md('## Accumulation and other facets\nIndependent generation uses subsets; sequential generation uses chronological prefixes. Curves do not extrapolate beyond accepted budgets or count literal ideas.')
code("display(pd.DataFrame(read(OUT/'tables/vendi_accumulation.json')).query('generated_n in [5,10,20,28]'))\ndisplay(pd.DataFrame(read(OUT/'tables/proposal_secondary_facets.json')))")
md('## NCEMS audited context and remaining endpoints\nThe NCEMS audited rephrased branch and new NOVO abstracts use different representations and models. They provide context, not a directly comparable replication. Literal idea incidence, quality, recognition accuracy and PubMed-relative novelty need additional validated inputs.')
code("display(pd.DataFrame(read(OUT/'tables/ncems_audited_reference.json')))\ndisplay(read(OUT/'audits/analysis_scope.json'))\ndisplay(Markdown((OUT/'report.md').read_text()))")
for c in cells:
    c.source=c.source.replace("OUT=ROOT/'results-NOVO/full_5816366_v1'",f"OUT=ROOT/{str(O.relative_to(ROOT))!r}")
    data_path=D if BRANCH=='gemini' else D/'in_progress'
    c.source=c.source.replace("DATA=ROOT/'data/NOVO-data/prepared/full_5816366_v1'",f"DATA=ROOT/{str(data_path.relative_to(ROOT))!r}")
if BRANCH=='gemini':cells[0].source+='\n\nP05/P10 use gemini-3.8-flash medium thinking via Google Batch throughout; P05 v6 clarifies serialization and local quote offsets. Completed Astra proposals/reviews retain their generation model; earlier Astra and Carbon measurements are archived separately.'
doc=nb.v4.new_notebook(cells=cells,metadata={'kernelspec':{'display_name':'NOVO analysis','language':'python','name':'novo-analysis'}})
target=ROOT/('notebooks-NOVO/08_full_5816366_gemini_results.ipynb' if BRANCH=='gemini' else 'notebooks-NOVO/07_full_5816366_results.ipynb');nb.write(doc,target);print(target)
