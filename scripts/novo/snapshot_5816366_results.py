"""Build a clearly labeled interim report from saved artifacts; no API calls."""
from pathlib import Path
from datetime import datetime,timezone
import shutil,json
import full_5816366_workflow as w
import analyze_5816366_full as analysis
import validate_5816366_full as validate
import report_5816366_full as report
import nbformat as nb

def main():
    if w.BRANCH=='astra':raise ValueError('The Astra interim report is a retained historical snapshot; its old measurement runs were deleted')
    data=w.D/'in_progress';out=w.O/'in_progress';data.mkdir(exist_ok=True);(out/'audits').mkdir(parents=True,exist_ok=True)
    for name in ['source_records.json','human_panels.json','measurement_batches.json']:shutil.copyfile(w.D/name,data/name)
    shutil.copyfile(w.D/'embedding_warm_snapshot.json',data/'embedding_manifest.json')
    shutil.copyfile(w.O/'audits/generation_yield.json',out/'audits/generation_yield.json')
    components=w.selected('human-components',require_terminal=False)|w.selected('ai-components',require_terminal=False)
    claims=w.selected('review-claims',require_terminal=False)
    w.save(data/'component_records.json',components);w.save(data/'review_claim_records.json',claims)
    source=w.read(data/'source_records.json')
    w.save(out/'audits/review_claim_input_blocks.json',[{'record_id':r['record_id'],'reason':'target P05 unavailable'} for r in source if r['entity_kind']=='review' and r['proposal_uid'] not in components])
    w.save(out/'audits/snapshot_scope.json',{'created_utc':datetime.now(timezone.utc).isoformat(),'final':False,'generation_active':True,'openai_measurement_paused':'credit_balance_exhausted','embedding_source':'embedding_warm_snapshot.json','source_data':str(data),'no_api_calls':True})
    for module in (analysis,validate,report):module.D=data;module.O=out
    analysis.main(snapshot=True);validate.main(snapshot=True);report.main(snapshot=True)
    doc=nb.v4.new_notebook(cells=[
        nb.v4.new_markdown_cell('# IN-PROGRESS NOVO call 5816366\n\nSaved interim results. Generation remains active and OpenAI extraction is paused for credit. These cells only read local artifacts; they never dispatch API work. Missing panels are not zero-diversity findings.'),
        nb.v4.new_code_cell("from pathlib import Path\nimport json, pandas as pd\nfrom IPython.display import display, Markdown, Image\nROOT=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/'src/NOVO').is_dir())\nOUT=ROOT/"+repr(str(out.relative_to(w.ROOT)))+"\ndef read(p):return json.loads(p.read_text())\ndisplay(read(OUT/'audits/snapshot_scope.json'))\ndisplay(read(OUT/'audits/final_integrity.json'))"),
        nb.v4.new_code_cell("display(Image(filename=str(OUT/'figures/proposal_diversity.png')))\ndisplay(Image(filename=str(OUT/'figures/review_diversity.png')))\ndisplay(Markdown((OUT/'report.md').read_text()))"),
        nb.v4.new_markdown_cell('## Actual three-proposal Vendi trace\nThe score describes a similarity matrix, not literal idea types.'),
        nb.v4.new_code_cell("v=read(OUT/'tables/vendi_worked_example.json')\nfor r in v['records']:display(Markdown('**'+r['record_id']+'**\\n\\n'+r['abstract']))\ndisplay(pd.DataFrame(v['kernel']))\ndisplay({'normalized_eigenvalues':v['eigenvalues'],'vendi':v['vendi_q1'],'spread':v['spread']})"),
        nb.v4.new_code_cell("display(pd.DataFrame(read(OUT/'tables/common_support_representation_facets.json')))\ndisplay(pd.DataFrame(read(OUT/'tables/common_support_component_contrasts.json')))\ndisplay(pd.DataFrame(read(OUT/'tables/review_focus_contrasts.json')))")
    ],metadata={'kernelspec':{'display_name':'NOVO analysis','language':'python','name':'novo-analysis'}})
    nb.write(doc,w.ROOT/'notebooks-NOVO/07_full_5816366_results_in_progress.ipynb')
    print({'interim_report':str(out/'report.md')})
if __name__=='__main__':main()
