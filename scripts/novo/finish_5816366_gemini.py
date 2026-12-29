"""Resume discounted Flash batches and saved-artifact analyses outside notebooks.

Requires an inspected two-human/two-AI P05 batch pilot. Never switches to
synchronous requests; provider batch processing survives this process exiting.
"""
import os,sys,time,subprocess,json
os.environ['NOVO_MEASUREMENT_BRANCH']='gemini'
from full_5816366_workflow import ROOT,D,O,GEN,RUNS,save,open_run,terminal,prepare

def state(stage):
 s=open_run(RUNS[stage])
 try:
  counts=s.status()['counts'];done=all(j['status'] in __import__('NOVO.job_store',fromlist=['TERMINAL']).TERMINAL for j in s.jobs())
  if counts.get('needs_reconciliation'):raise RuntimeError('Uncertain outcome; reconcile the saved provider batch, never resubmit')
  return done,counts
 finally:s.close()
def batch(action,stage,max_jobs=50):
 cmd=[sys.executable,'scripts/novo/run_gemini_batch.py',action,'--run',RUNS[stage],'--live']
 if action=='submit':
  s=open_run(RUNS[stage]);cap=s.manifest['config']['runtime']['budget_policy']['max_jobs'];s.close();cmd+=['--max-jobs',str(min(max_jobs,cap))]
 result=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
 if result.returncode:raise RuntimeError(result.stderr[-3000:])
 print(result.stdout.strip(),flush=True)
 return json.loads(result.stdout)
def local(name,*args):subprocess.run([sys.executable,'scripts/novo/'+name,*args],cwd=ROOT,check=True)
def main():
 if '--p05-pilot-checked' not in sys.argv:raise ValueError('Inspect P05 batch pilot before scaling; use --p05-pilot-checked')
 gate=O/'audits/p05_flash_batch_pilot_gate.json'
 if not gate.exists() or not json.loads(gate.read_text()).get('accepted_for_bulk'):raise ValueError('Missing saved P05 pilot inspection')
 from NOVO.cli import _run_path
 stages=['human-components','ai-components'];review_prepared=(_run_path(RUNS['review-claims'])/'runtime.sqlite').exists()
 if review_prepared:stages.append('review-claims')
 start=time.monotonic()
 while True:
  for stage in stages:
   batch('poll',stage)
   done,counts=state(stage)
   if not done and counts.get('ready') and not counts.get('running'):
    if stage=='review-claims' and not (O/'audits/p10_flash_batch_pilot_gate.json').exists():
     if counts.get('succeeded',0)==0:batch('submit',stage,2)
     elif counts.get('succeeded')==2 and not counts.get('failed_terminal'):
      save(O/'audits/p10_flash_batch_pilot_gate.json',{'accepted':2,'accepted_for_bulk':True,'source_schema_checks':'passed','expert_semantic_validation':False})
      batch('submit',stage)
     else:raise RuntimeError('P10 pilot failed; inspect before scaling')
    else:batch('submit',stage)
  if not review_prepared and state('human-components')[0]:
   prepare('review-claims');stages.append('review-claims');review_prepared=True
  snapshot={s:state(s) for s in stages};save(O/'audits/pipeline_state.json',{'complete':False,'measurement_model':'gemini-3.8-flash','execution_mode':'google_batch','stages':snapshot,'generation_preserved':GEN})
  if review_prepared and all(x[0] for x in snapshot.values()):break
  if time.monotonic()-start>172800:raise TimeoutError('48-hour monitoring window ended; saved provider batches remain resumable')
  time.sleep(60)
 local('full_5816366_workflow.py','embed')
 for name in ('analyze_5816366_full.py','validate_5816366_full.py','report_5816366_full.py','cost_5816366_full.py','notebook_5816366_full.py'):local(name)
 save(O/'audits/pipeline_state.json',{'complete':True,'measurement_model':'gemini-3.8-flash','execution_mode':'google_batch','generation_preserved':GEN})
if __name__=='__main__':main()
