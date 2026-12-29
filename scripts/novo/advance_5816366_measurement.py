"""Prepare dependent measurement runs from accepted source-checked artifacts only."""
from pathlib import Path
import json,sys
from NOVO.cli import open_run
ROOT=Path(__file__).resolve().parents[2];D=ROOT/'data/NOVO-data/prepared/pilot_5816366_downstream_v1'
def save(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n')
def main():
 stage=sys.argv[1]
 if stage=='audit':
  from NOVO.workflow_policy import P06_RETIREMENT
  raise SystemExit(P06_RETIREMENT)
 if stage!='reviews':raise ValueError(stage)
 s=open_run('novo_5816366_components_v1');out=s.selected_outputs();jobs=s.jobs()
 components={j['target_id']:out[j['job_id']] for j in jobs if j['job_id'] in out};s.close()
 save(D/'component_records.json',components)
 sources=json.loads((D/'source_records.json').read_text())
 cfg=json.loads((ROOT/'configs/novo/analysis_5816366_components_v1.yaml').read_text())
 if stage=='reviews':
  target='novo:proposal:1187693';assert target in components,'Target extraction still pending'
  sections=next(r['sections'] for r in sources if r['record_id']==target)
  rows=[{'record_id':r['record_id'],'call_id':'5816366','proposal_uid':target,'review_sections':r['sections'],'proposal_sections':sections,'component_record':components[target]} for r in sources if r['entity_kind']=='review']
  cfg['run_id']='novo_5816366_review_claims_v1';task='extract-review-claims'
 cfg['measurement_models'].pop('audit-components',None)
 cfg['runtime']['provider_concurrency']['openai']=2
 cfg['runtime']['budget_policy'].update(max_jobs=2*len(rows),max_submissions=2*len(rows))
 config_path=ROOT/f'configs/novo/analysis_5816366_{stage}_v1.yaml'
 if config_path.exists():raise SystemExit('Historical pilot configuration already exists; use a new run/config ID for new measurements.')
 save(D/f'{stage}_inputs.json',rows);save(config_path,cfg)
 print({'stage':task,'records':len(rows),'run_id':cfg['run_id']})
if __name__=='__main__':main()
