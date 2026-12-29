"""Durable all-call Gemini coordinator; no synchronous Batch fallback.

Only --live may contact Google. A single process owns the cohort lock. Sequential
workers start only after that call's independent batches finish. Source text and
results stay in call/trial folders; cohort status stays alongside preparation.
"""
from pathlib import Path
import argparse,collections,fcntl,json,os,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[2];os.chdir(ROOT);sys.path.insert(0,str(ROOT/'src'))
from NOVO.artifacts import atomic_json,read_json,canonical_json
from NOVO.cli import open_run,preflight,measure
from NOVO.gemini_batch import submit,poll,payload,uses_batch
from NOVO.proposal_generation import build_request
from NOVO.measurement_jobs import planning_report
from NOVO.job_store import TERMINAL
from prepare_gemini_all_calls import DEST,freeze_budget,TRIAL

def write(path,data):atomic_json(path,data,overwrite=True)
def completed(store):return all(j['status'] in TERMINAL for j in store.jobs())
def gate():return (DEST/'generation_gate.json').is_file() and read_json(DEST/'generation_gate.json').get('accepted_for_bulk') is True

def fit_count(store):
 cfg=store.manifest['config'];total=2;count=0
 for j in store.jobs('ready'):
  if not uses_batch(cfg,j):continue
  size=len(canonical_json(payload(build_request(j,{}),'k'*64)).encode())+1
  if total+size>17_500_000:break
  total+=size;count+=1
 if count==0 and any(uses_batch(cfg,j) for j in store.jobs('ready')):raise ValueError('Single Batch request too large')
 return count

def batch_tick(run,client,allow_submit=True):
 s=open_run(run)
 try:
  counts=s.status()['counts']
  if counts.get('needs_reconciliation'):return {'counts':counts,'hold':'uncertain_provider_outcome'},False
  result=poll(s,client)
  counts=result['counts']
  if allow_submit and not counts.get('running') and counts.get('ready'):
   check=preflight(s,require_context=True)
   if not check['valid']:raise ValueError(check['errors'])
   n=fit_count(s)
   if n:result['submitted']=submit(s,client,max_jobs=n)
  s.export()
  return {'counts':s.status()['counts'],'batches':result.get('batches',[]),'submitted':result.get('submitted')},completed(s)
 finally:s.close()

def components(run):
 s=open_run(run)
 try:
  outputs=s.selected_outputs()
  return {j['target_id']:outputs[j['job_id']] for j in s.jobs('succeeded')}
 finally:s.close()

def derived(entry,name,stage,inputs):
 folder=Path(entry['source_folder']);receipt=folder/(name+'_run.json')
 if receipt.exists():return read_json(receipt)
 source=folder/(name+'_inputs.json');atomic_json(source,inputs)
 if not inputs:
  result={'empty':True,'stage':stage};atomic_json(receipt,result);return result
 cfg=read_json(folder/'human_p05_config.json');cfg['run_id']=f"novo_{entry['call_id']}_{name}_20261120_v1"
 cfg['source_manifest']=str(source)
 report=planning_report(cfg,stage,inputs)
 if report['blocked']:raise ValueError(report['blocked'][:3])
 freeze_budget(cfg,report['jobs']);atomic_json(folder/(name+'_config.json'),cfg)
 result=measure(cfg,stage,source,dry_run=False);atomic_json(receipt,result);return result

def review_inputs(sources,proposals,comps,*,allow_basic=False):
 inputs=[];missing=[]
 for r in sources:
  pid=r['proposal_uid']
  if pid not in comps:
   missing.append(r['record_id'])
   if allow_basic:inputs.append({**r,'review_sections':r['sections']})
   continue
  inputs.append({**r,'review_sections':r['sections'],'proposal_sections':proposals[pid]['sections'],'component_record':comps[pid]})
 return inputs,missing

def generation_sources(entry):
 ps=[];rs=[];seen=set()
 for run in [*entry.get('prior_generation_runs',[]),entry['generation']['run_dir']]:
  s=open_run(run)
  try:
   outputs=s.selected_outputs()
   for job in s.jobs('succeeded'):
    key=tuple(job[k] for k in ['call_id','model','condition','target_id','slot_index','replicate_id'])
    if key in seen:raise ValueError('Duplicate accepted logical slot across generation versions')
    seen.add(key);o=outputs[job['job_id']];base={k:job.get(k) for k in ['call_id','model','condition','slot_index','replicate_id']}
    base.update(record_id=job['job_id'],origin='ai',source_run_id=s.run_id)
    if job['task']=='proposal':ps.append({**base,'proposal_uid':job['job_id'],'entity_kind':'proposal','sections':o['sections'],'title':o['title'],'memory_summary':o.get('memory_summary')})
    elif job['task']=='review':rs.append({**base,'proposal_uid':job['target_id'],'entity_kind':'review','sections':[{'section_id':'assessment_text','heading':'Scientific assessment','text':o['assessment_text']}]})
  finally:s.close()
 trial=Path(entry['generation']['run_dir']).parent
 write(trial/'tables/proposals.json',ps);write(trial/'tables/reviews.json',rs)
 for label,rows in [('proposals',ps),('reviews',rs)]:
  lines=[f'# Generated {label}: call {entry["call_id"]}','','Accepted outputs only; prior accepted slots retained once; failed slots remain in runtime provenance.','']
  for r in rows:
   lines.extend([f'## {r["condition"]} — {r["record_id"]}',r.get('title',''),''])
   for section in r['sections']:lines.extend([section.get('heading',''),'',section['text'],''])
  (trial/f'generated_{label}.md').write_text('\n'.join(lines))
 return ps,rs

def status_only(manifest):
 rows=[]
 for e in manifest['calls']:
  item={'call_id':e['call_id']}
  for name in ['generation','human_p05']:
   s=open_run(e[name]['run_dir']);item[name]=s.status()['counts'];s.close()
  for p in Path(e['source_folder']).glob('*_run.json'):
   d=read_json(p)
   if not d.get('empty'):
    s=open_run(d['run_dir']);item[p.stem]=s.status()['counts'];s.close()
  rows.append(item)
 return rows

def main():
 parser=argparse.ArgumentParser();parser.add_argument('action',choices=['tick','watch','status']);parser.add_argument('--live',action='store_true');parser.add_argument('--hours',type=float,default=168);args=parser.parse_args()
 manifest=read_json(DEST/'launch_manifest_q3.json')
 if args.action=='status':print(json.dumps(status_only(manifest)));return
 if not args.live:raise ValueError('Network work requires --live')
 if not read_json(DEST/'flash_p05_gate.json').get('accepted_for_bulk'):
  raise ValueError('Missing accepted Flash P05 pilot check')
 from dotenv import load_dotenv
 from google import genai
 from google.genai import types
 load_dotenv(ROOT/'.env',override=False)
 client=genai.Client(http_options=types.HttpOptions(timeout=120000,retry_options=types.HttpRetryOptions(attempts=1)))
 lock=(DEST/'coordinator.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 workers={};started=time.monotonic();state={'status':'running','pid':os.getpid(),'calls':{},'started_unix':time.time()}
 try:
  while time.monotonic()-started<args.hours*3600:
   all_done=True
   for e in manifest['calls']:
    if (DEST/'stop_after_call').exists():
     state['status']='stopped_at_call_boundary';return
    cid=e['call_id'];row=state['calls'].setdefault(cid,{})
    row['human_p05'],human_done=batch_tick(e['human_p05']['run_dir'],client)
    if not human_done:all_done=False
    if gate() and cid not in workers:
     row['generation'],gen_done=batch_tick(e['generation']['run_dir'],client)
     s=open_run(e['generation']['run_dir'])
     try:
      batch_remaining=any(uses_batch(s.manifest['config'],j) and j['status'] not in TERMINAL for j in s.jobs())
      seq_remaining=any(j['condition']=='G-sequential-different' and j['status'] not in TERMINAL for j in s.jobs())
      if not batch_remaining and seq_remaining and len(workers)<4 and not row['generation']['counts'].get('needs_reconciliation'):
       receipt=s.run_dir/'sequential_worker.json'
       if receipt.exists():
        pid=read_json(receipt)['pid']
        try:os.kill(pid,0)
        except ProcessLookupError:pass
        else:raise RuntimeError(f'Existing sequential process {pid}; do not launch a duplicate')
       log=(s.run_dir/'sequential_worker.log').open('ab')
       command=[sys.executable,str(ROOT/'scripts/novo/run_pilot.py'),'run','--run',str(s.run_dir),'--live']
       proc=subprocess.Popen(command,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True);log.close()
       workers[cid]=proc;write(receipt,{'pid':proc.pid,'command':command});row['sequential_worker_pid']=proc.pid
     finally:s.close()
     if not gen_done:all_done=False
    elif cid in workers:
     proc=workers[cid]
     if proc.poll() is not None:
      row['sequential_worker_exit']=proc.returncode;del workers[cid]
      if proc.returncode:raise RuntimeError(f'Sequential worker failed for {cid}; inspect saved log')
     all_done=False
    else:row['generation']={'waiting_for_format_gate':True};all_done=False
    sources=read_json(Path(e['source_folder'])/'human_sources.json')
    hp={r['proposal_uid']:r for r in sources if r['entity_kind']=='proposal'}
    if human_done:
     comps=components(e['human_p05']['run_dir'])
     allow_basic=read_json(Path(e['source_folder'])/'human_p05_config.json').get('measurement_validation_version')=='novo_measurement_validation_v2'
     inputs,missing=review_inputs([r for r in sources if r['entity_kind']=='review'],hp,comps,allow_basic=allow_basic)
     write(Path(e['source_folder'])/'human_p10_missing_p05.json',missing)
     run=derived(e,'human_p10','extract-review-claims',inputs)
     if not run.get('empty'):
      row['human_p10'],done=batch_tick(run['run_dir'],client);all_done&=done
    if cid not in workers and gate():
     s=open_run(e['generation']['run_dir']);gen_done=completed(s);s.close()
     if gen_done:
      ps,rs=generation_sources(e)
      run=derived(e,'ai_p05','extract-components',ps)
      if not run.get('empty'):
       row['ai_p05'],done=batch_tick(run['run_dir'],client);all_done&=done
      if human_done:
       allow_basic=read_json(Path(e['source_folder'])/'human_p05_config.json').get('measurement_validation_version')=='novo_measurement_validation_v2'
       inputs,missing=review_inputs(rs,hp,components(e['human_p05']['run_dir']),allow_basic=allow_basic)
       write(Path(e['source_folder'])/'ai_p10_missing_p05.json',missing)
       run=derived(e,'ai_p10','extract-review-claims',inputs)
       if not run.get('empty'):
        row['ai_p10'],done=batch_tick(run['run_dir'],client);all_done&=done
    state['updated_unix']=time.time();write(DEST/'pipeline_state.json',state)
    print(json.dumps({'call_id':cid,'status':row}),flush=True)
   if all_done:state['status']='terminal_with_recorded_failures';break
   if args.action=='tick':break
   time.sleep(30)
  else:state['status']='monitoring_window_ended_resumable'
 except BaseException as exc:
  state.update(status='stopped_requires_inspection',error_class=type(exc).__name__,error=str(exc)[:2000]);raise
 finally:
  state['updated_unix']=time.time();write(DEST/'pipeline_state.json',state);client.close();lock.close()
if __name__=='__main__':main()
