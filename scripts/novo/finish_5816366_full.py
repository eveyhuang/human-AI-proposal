"""Bounded continuation of the user-approved call, with no refusal resubmission.

Wait for already-running generation/human extraction, freeze accepted outputs,
run P05/P10 measurements, then build local analyses. Every API stage uses the
same frozen CLI preflight and persistent job store as the notebook interface.
"""
from pathlib import Path
import os,sys,subprocess,time
from collections import Counter
from full_5816366_workflow import ROOT,O,GEN,RUNS,open_run,terminal,export,prepare

def state(run):
    s=open_run(run)
    try:
        counts=Counter(j['status'] for j in s.jobs())
        try:terminal(s);done=True
        except ValueError:done=False
        if counts['needs_reconciliation']:
            raise RuntimeError(f'{run}: uncertain remote outcome requires reconciliation; no duplicate request dispatched')
        return done,dict(counts)
    finally:s.close()

def local(script,*args):
    print({'starting_local':script,'args':args},flush=True)
    subprocess.run([sys.executable,'scripts/novo/'+script,*args],cwd=ROOT,check=True)

def main():
    import json
    policy=ROOT/'configs/novo/current_model_policy.json'
    if policy.exists() and json.loads(policy.read_text()).get('resume_astra_extraction') is False:
        raise ValueError('Astra continuation retired; use finish_5816366_gemini.py')
    start=time.monotonic();deadline=start+28800
    while True:
        states={r:state(r) for r in (GEN,RUNS['human-components'])}
        print({'waiting_for_generation_and_human_P05':states},flush=True)
        if all(x[0] for x in states.values()):break
        if time.monotonic()>deadline:raise TimeoutError('Eight-hour continuation wait exhausted; retain resumable jobs')
        time.sleep(30)
    export()
    # P10 needs only the human proposal components; freeze it before AI P05.
    prepare('review-claims');prepare('ai-components')
    processes=[]
    for stage in ('review-claims','ai-components'):
        out=(O/'audits'/f'{stage}_execution.json').open('w')
        err=(O/'audits'/f'{stage}_execution.stderr').open('w')
        command=[sys.executable,'scripts/novo/run_pilot.py','preflight','--run',RUNS[stage],'--live']
        processes.append((stage,subprocess.Popen(command,cwd=ROOT,stdout=out,stderr=err),out,err))
    while any(p.poll() is None for _,p,_,_ in processes):
        print({'measurement':{stage:state(RUNS[stage]) for stage,_,_,_ in processes}},flush=True)
        time.sleep(30)
    for stage,p,out,err in processes:
        out.close();err.close()
        if p.returncode:raise RuntimeError(f'{stage} exited {p.returncode}; inspect saved log')
        if not state(RUNS[stage])[0]:raise RuntimeError(f'{stage} stopped with unresolved jobs')
    local('full_5816366_workflow.py','embed')
    local('analyze_5816366_full.py')
    local('validate_5816366_full.py')
    local('report_5816366_full.py')
    local('cost_5816366_full.py')
    local('notebook_5816366_full.py')
    print({'status':'local_outputs_ready','elapsed_seconds':time.monotonic()-start},flush=True)
if __name__=='__main__':main()
