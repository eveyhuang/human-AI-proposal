"""Freeze P05 only for the new recovered proposals, reusing existing human measurements."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from NCEMS.runtime import open_run,create_store
from NCEMS.config import load_config
from NCEMS.exports import selected_records
from NCEMS.measurement import plan_sources,plan_jobs
from NCEMS.contracts import canonical_hash,file_hash,write_json


def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);p.add_argument('--config',required=True);a=p.parse_args()
 parent=open_run(ROOT/'data/NCEMS-data/generated'/a.run)
 try:
  registry=parent.run_dir/'measurements/registry.json'
  if registry.exists():
   print(json.dumps({'existing_registry':str(registry)}));return
  if not parent.status()['complete']:raise ValueError('Recovery generation must be complete')
  selected=[r for r in selected_records(parent) if r['task']=='proposal']
  if len(selected)!=23:raise ValueError('Expected exactly 23 recovered proposals')
  sources=plan_sources(selected,[])['P05'];cfg=load_config(a.config)
  identity={'sources':sources,'stage':'P05','models':cfg['measurement_models'],'settings':cfg['provider_settings']['gemini-3.8-flash'],
   'validation':cfg['measurement_validation_version'],'acceptance':cfg['measurement_acceptance_policy'],'mapping':cfg.get('review_mapping_mode'),
   'prompts':{p.name:file_hash(p) for p in Path(cfg['prompt_root']).glob('*') if p.is_file()}}
  version='p05-'+canonical_hash(identity)[:12];cfg['run_id']=a.run+'-'+version
  report=plan_jobs(cfg,'P05',sources)
  if report['blocked'] or len(report['jobs'])!=23:raise ValueError('Recovery extraction schedule is not complete')
  relative='measurements/'+version;directory=parent.run_dir/relative
  sub=create_store(cfg,report['jobs'],directory,{'parent_run':a.run,'sources_hash':canonical_hash(sources),'scope':'recovered_proposals_only'})
  sub.close();write_json(directory/'sources.json',sources)
  write_json(registry,{'P05':{'relative_path':relative,'source_hash':canonical_hash(sources)}})
  print(json.dumps({'run':a.run,'new_extractions':23,'reused_human_measurements':True,'subrun':relative}))
 finally:parent.close()


if __name__=='__main__':main()
