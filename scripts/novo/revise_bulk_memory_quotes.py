"""Version unsubmitted generation only; retain failed slots and all paid provenance."""
from pathlib import Path
import copy,json,sys,shutil
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from NOVO.artifacts import read_json,atomic_json
from NOVO.cli import plan,open_run,preflight
from NOVO.proposal_generation import planning_report as proposals
from NOVO.review_generation import planning_report as reviews
from prepare_gemini_all_calls import DEST,freeze_budget

def main():
 old=read_json(DEST/'launch_manifest_q2.json');new=copy.deepcopy(old);links=[]
 instruction='For memory_summary.source_quotes, return exactly ONE quote containing the first eight whitespace-separated words of your scientific_proposal text, copied character-for-character, including any opening heading or numbering. Do not paraphrase or retype a later sentence from memory. This is a document source anchor, not independent verification of the entire summary. Keep memory_summary.text at 150–250 words.'
 packets=read_json(DEST/'call_packets_quote_v2.json')
 for packet in packets.values():packet['length_limits']['memory_summary_serialization_rule']=instruction
 atomic_json(DEST/'call_packets_quote_v3.json',packets)
 for e in new['calls']:
  cid=e['call_id'];folder=Path(e['source_folder']);cfg=read_json(folder/'generation_config_quote_v2.json');cfg['run_id']=cfg['run_id'].removesuffix('_q2')+'_q3'
  cfg['call_packet_manifest']=str(DEST/'call_packets_quote_v3.json')
  bundle=read_json(folder/'source_bundle.json')
  for c in bundle['calls']:c['call_packet']=packets[cid]
  source=folder/'source_bundle_quote_v3.json';atomic_json(source,bundle);cfg['source_manifest']=str(source)
  jobs=proposals(cfg,bundle)['jobs']+reviews(cfg,bundle)['jobs'];freeze_budget(cfg,jobs)
  atomic_json(folder/'generation_config_quote_v3.json',cfg)
  result=plan(cfg,source,dry_run=False);newpath=Path(result['run_dir']);oldpath=Path(e['generation']['run_dir'])
  prior=open_run(oldpath)
  try:
   if any(j['status']=='running' for j in prior.jobs()):raise ValueError('Provider request still running')
   previous_failures=[j for j in prior.jobs() if j['status'] in ('failed_terminal','blocked_input','succeeded')]
   for j in prior.jobs():
    if j['status'] in ('ready','planned'):prior.block_input(j['job_id'],'Superseded before submission by opening-anchor request version q3')
  finally:prior.close()
  target=open_run(newpath)
  try:
   for failed in previous_failures:
    match=next(j for j in target.jobs() if all(j[k]==failed[k] for k in ['condition','target_id','slot_index','replicate_id','model']))
    target.block_input(match['job_id'],'Previously resolved logical slot retained without retry ('+failed['status']+'): '+failed['job_id'])
    links.append({'call_id':cid,'old_job_id':failed['job_id'],'new_job_id':match['job_id'],'condition':failed['condition'],'slot_index':failed['slot_index'],'reason':failed.get('last_error'),'prior_status':failed['status']})
   check=preflight(target,require_context=True)
   if not check['valid']:raise ValueError(check['errors'])
  finally:target.close()
  archive=oldpath.parent/'runtime_quote_q2';oldpath.rename(archive);newpath.rename(oldpath)
  if not list(newpath.parent.iterdir()):newpath.parent.rmdir()
  result['run_dir']=str(oldpath);e['generation']=result;e.setdefault('prior_generation_runs',[]).append(str(archive))
  print(json.dumps({'revised':cid,'preserved_failed_slots':len(previous_failures)}),flush=True)
 new['generation_gate']='Scheduled independent slots 5 and 6 of call 5806408; prior slots retain their original outcomes, without replacement.'
 new['memory_quote_revision']='Exact first eight words as a document anchor; not semantic verification. The original <=300-character source-substring check remains in force.'
 atomic_json(DEST/'prior_resolved_slot_links_q3.json',links);atomic_json(DEST/'launch_manifest_q3.json',new)
if __name__=='__main__':main()
