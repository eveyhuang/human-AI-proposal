"""Freeze pilot measurement inputs without enlarging the generation sample."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[2]
BASE=ROOT/'data/NOVO-data/generated/exports/pilot_5816366_current'
OUT=ROOT/'data/NOVO-data/prepared/pilot_5816366_downstream_v1'
OUT.mkdir(parents=True,exist_ok=True)
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def main():
 if (ROOT/'configs/novo/analysis_5816366_components_v1.yaml').exists():
  raise SystemExit('Historical pilot already prepared; use a new run/config ID for new measurements.')
 human=json.loads((BASE/'tables/human_proposal_component_inputs.json').read_text())
 ai=json.loads((BASE/'tables/proposal_component_inputs.json').read_text())
 save(OUT/'proposal_extraction_inputs.json',human+ai)
 meta=[]
 for r in human:meta.append({**r,'origin':'human','model':'human','condition':'human','entity_kind':'proposal','proposal_uid':r['record_id']})
 for r in json.loads((BASE/'tables/proposals.json').read_text()):meta.append({**r,'origin':'ai','entity_kind':'proposal'})
 human_ids=set(next(json.loads(x) for x in (ROOT/'data/NOVO-data/prepared/pilot_5816366_v1/review_panels.jsonl').read_text().splitlines() if json.loads(x)['proposal_uid']=='novo:proposal:1187693')['selected_assessment_ids'])
 for line in (ROOT/'data/NOVO-data/prepared/pilot_5816366_v1/assessment_versions.jsonl').read_text().splitlines():
  r=json.loads(line)
  if r['assessment_uid'] in human_ids:meta.append({'record_id':r['assessment_uid'],'review_uid':r['assessment_uid'],'proposal_uid':r['proposal_uid'],'call_id':'5816366','origin':'human','model':'human','condition':'human','entity_kind':'review','sections':[{'section_id':'assessment_text','heading':'Scientific assessment','text':r['text']}]})
 for r in json.loads((BASE/'tables/reviews.json').read_text()):meta.append({**r,'origin':'ai','entity_kind':'review','sections':r['review_sections']})
 assert len(meta)==60 and len(human+ai)==39
 save(OUT/'source_records.json',meta)
 cfg=json.loads((ROOT/'configs/novo/pilot_5816366_openai_opus_reviews_v4.yaml').read_text())
 cfg.pop('pilot_dispatch',None)
 cfg.update(run_id='novo_5816366_components_v1',analysis_version='pilot_5816366_downstream_v1')
 cfg['measurement_models']={s:'gpt-6.2-astra' for s in ['extract-components','extract-review-claims']}
 cfg['measurement_provider_settings']={'gpt-6.2-astra':{'max_output_tokens':32768,'reasoning_effort':'medium'}}
 cfg['runtime']['max_attempts_per_job']=2
 cfg['runtime']['provider_concurrency']['openai']=3
 cfg['runtime']['budget_policy']={'max_jobs':78,'max_submissions':78,'token_budget':3000000,'timeout_seconds':3600}
 cfg['embedding']={'model_id':'michiyasunaga/BioLinkBERT-large','encoder_revision':'1eb6d81c5fc1c42d3a43c71956b0e526558ae053','tokenizer_revision':'1eb6d81c5fc1c42d3a43c71956b0e526558ae053','content_tokens':448,'overlap':64}
 save(ROOT/'configs/novo/analysis_5816366_components_v1.yaml',cfg)
 print({'proposals':39,'reviews':21,'human_reviews':3,'measurement_model':'gpt-6.2-astra','scope':'development; no external scientific validation'})
if __name__=='__main__':main()
