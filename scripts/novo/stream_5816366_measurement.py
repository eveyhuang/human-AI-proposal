"""Overlap identical frozen measurement batches with the approved generation run.

No record is measured twice across batches; failures consume their original
bounded attempt allowance. Batch membership depends only on output availability,
not scientific content or metric results. No prompt/model changes are made.
"""
import os,sys,time,subprocess
from collections import Counter
from full_5816366_workflow import ROOT,D,O,GEN,CONFIG,RUNS,read,save,open_run,terminal,export,human_sources,selected,measure,load_config

REGISTRY=D/'measurement_batches.json'
def credit_failures(run):
    s=open_run(run)
    try:return s.connection.execute("SELECT COUNT(*) FROM attempts WHERE error_message LIKE '%credit_balance_exhausted%'").fetchone()[0]
    finally:s.close()
def restore_credit_rejections(registry):
    """Call only after the user confirms restored credit. Preserve all attempts."""
    restored=[]
    for batches in registry['stages'].values():
        for batch in batches:
            s=open_run(batch['run_id'])
            with s.coordinator_lock():
                for job in s.jobs():
                    if job['status']!='failed_terminal' or 'credit_balance_exhausted' not in (job['last_error'] or ''):continue
                    attempts=[dict(x) for x in s.connection.execute('SELECT * FROM attempts WHERE job_id=? ORDER BY number',(job['job_id'],))]
                    if len(attempts)>=2:continue  # The frozen two-attempt bound still applies.
                    assert not job['selected_attempt'] and attempts[-1]['error_class'] in ('ProviderError','PermanentRequestError')
                    assert not attempts[-1]['response_path']
                    with s.connection:
                        s.connection.execute("UPDATE jobs SET status='retry_wait',ready_at=0 WHERE job_id=?",(job['job_id'],))
                        s.event('credit_restored_retry_authorized',job['job_id'],reason='User confirmed restored OpenAI credit; explicit quota rejection had no response; same frozen input and attempt bound')
                    restored.append({'run_id':batch['run_id'],'job_id':job['job_id']})
            s.close()
    save(O/'audits/credit_recovery.json',{'restored_jobs':restored,'original_attempts_preserved':True});return restored
def run_state(run):
    s=open_run(run)
    try:
        counts=Counter(j['status'] for j in s.jobs())
        if counts['needs_reconciliation']:raise RuntimeError(f'{run}: ambiguous outcome; hold, no duplicate API request')
        try:terminal(s);done=True
        except ValueError:done=False
        return done,dict(counts)
    finally:s.close()
def local(name,*args):
    print({'local':name,'args':args},flush=True)
    subprocess.run([sys.executable,'scripts/novo/'+name,*args],cwd=ROOT,check=True)
def freeze(stage,records,registry):
    number=len(registry['stages'][stage])+1
    run=f"novo_5816366_full_{stage.replace('-','_')}_b{number:03d}_v2"
    cfg=read(CONFIG);cfg['run_id']=run;cfg['prompt_root']='prompts/novo/v4'
    cfg['runtime']['provider_concurrency']={'openai':4}
    cfg['runtime']['budget_policy']={'max_jobs':len(records),'max_submissions':2*len(records),'token_budget':20000000,'timeout_seconds':28800}
    path=ROOT/f'configs/novo/{run}.yaml';inputs=D/f'{run}_inputs.json'
    if path.exists():raise ValueError(f'Unregistered existing batch requires inspection: {run}')
    save(path,cfg);save(inputs,records)
    task='extract-components' if stage=='ai-components' else 'extract-review-claims'
    report=measure(load_config(path),task,inputs,dry_run=False);save(O/'audits'/f'{run}_plan.json',report)
    registry['stages'][stage].append({'run_id':run,'record_ids':[r['record_id'] for r in records],'config':str(path.relative_to(ROOT)),'input':str(inputs.relative_to(ROOT))})
    save(REGISTRY,registry)
    return launch(run)
def launch(run):
    suffix='resumed_execution' if (O/'audits'/f'{run}_execution.json').exists() else 'execution'
    out=(O/'audits'/f'{run}_{suffix}.json').open('w');err=(O/'audits'/f'{run}_{suffix}.stderr').open('w')
    process=subprocess.Popen([sys.executable,'scripts/novo/run_pilot.py','preflight','--run',run,'--live'],cwd=ROOT,stdout=out,stderr=err)
    print({'started_measurement':run},flush=True)
    return run,process,out,err
def main():
    policy=ROOT/'configs/novo/current_model_policy.json'
    if policy.exists() and read(policy).get('resume_astra_extraction') is False:
        raise ValueError('Astra extraction was superseded by user decision; use the Gemini-only measurement branch')
    resuming='--resume-after-credit-restored' in sys.argv
    if REGISTRY.exists() and not resuming:raise ValueError('Registry exists: inspect/resume its runs rather than dispatch duplicate work')
    if not run_state(RUNS['human-components'])[0]:raise ValueError('Wait for the human P05 batch to finish')
    registry=read(REGISTRY) if resuming else {'version':1,'closed':False,'batch_policy':'availability only; identical P05 v4/P10 prompts, models and settings; each target assigned once','stages':{'ai-components':[],'review-claims':[]}}
    if registry['closed']:raise ValueError('Measurement collection is already closed')
    if resuming:print({'credit_rejections_restored':len(restore_credit_rejections(registry))},flush=True)
    registry.pop('blocked_reason',None)
    save(REGISTRY,registry)
    comp=selected('human-components');humans=human_sources();proposals={r['record_id']:r for r in humans if r['entity_kind']=='proposal'}
    active={};warm=None;last_warm=0;previous_count=None;started=time.monotonic()
    quota_baseline={b['run_id']:credit_failures(b['run_id']) for batches in registry['stages'].values() for b in batches}
    while True:
        if time.monotonic()-started>28800:raise TimeoutError('Eight-hour bounded continuation ended; inspect saved stage states')
        gen_done,gen_counts=run_state(GEN)
        if previous_count!=gen_counts.get('succeeded') or gen_done:
            export(allow_running=not gen_done);previous_count=gen_counts.get('succeeded')
        source=read(D/'source_records.json');blocked=[];pending={stage:[] for stage in registry['stages']}
        seen={stage:{rid for b in batches for rid in b['record_ids']} for stage,batches in registry['stages'].items()}
        for r in source:
            if r['entity_kind']=='proposal' and r['origin']=='ai' and r['record_id'] not in seen['ai-components']:
                pending['ai-components'].append({k:r[k] for k in ('record_id','call_id','sections')})
            if r['entity_kind']=='review':
                target=r['proposal_uid']
                if target not in comp:blocked.append({'record_id':r['record_id'],'reason':'target P05 unavailable'});continue
                if r['record_id'] not in seen['review-claims']:
                    pending['review-claims'].append({'record_id':r['record_id'],'call_id':'5816366','proposal_uid':target,'review_sections':r['sections'],'proposal_sections':proposals[target]['sections'],'component_record':comp[target]})
        save(O/'audits/review_claim_input_blocks.json',blocked)
        for stage,(run,process,out,err) in list(active.items()):
            if process.poll() is not None:
                out.close();err.close()
                if process.returncode or not run_state(run)[0]:raise RuntimeError(f'{run} stopped before terminal completion; inspect log, no duplicate dispatch')
                del active[stage]
        for stage,records in pending.items():
            if stage not in active:
                existing=next((b['run_id'] for b in registry['stages'][stage] if not run_state(b['run_id'])[0]),None)
                if existing:active[stage]=launch(existing)
            if stage not in active and records and (len(records)>=10 or gen_done):
                active[stage]=freeze(stage,records,registry);pending[stage]=[]
        for stage,(run,_,_,_) in active.items():quota_baseline.setdefault(run,0)
        states={stage:run_state(value[0]) for stage,value in active.items()}
        print({'generation':gen_counts,'measurement':states,'pending_measurements':{s:len(x) for s,x in pending.items()}},flush=True)
        if gen_done and not active and not any(pending.values()):break
        if (warm is None or warm.poll() is not None) and time.monotonic()-last_warm>600:
            if warm is not None and warm.returncode:raise RuntimeError('Embedding cache warm failed; inspect log')
            log=(O/'audits/embedding_stream.log').open('a')
            warm=subprocess.Popen([sys.executable,'scripts/novo/full_5816366_workflow.py','warm-embeddings-cached-source'],cwd=ROOT,stdout=log,stderr=log);log.close();last_warm=time.monotonic()
        for _ in range(30):
            time.sleep(1)
            if any(credit_failures(run)>quota_baseline[run] for run,_,_,_ in active.values()):
                for run,process,_,_ in active.values():
                    if process.poll() is None:process.terminate()
                registry['blocked_reason']='OpenAI credit exhausted; user credit restoration required';save(REGISTRY,registry)
                raise RuntimeError('OpenAI credit exhausted: stopped new measurement submissions; generation is unaffected')
    if warm is not None:
        warm.wait()
        if warm.returncode:raise RuntimeError('Embedding cache warm failed')
    registry['closed']=True;save(REGISTRY,registry);export()
    local('full_5816366_workflow.py','embed')
    local('analyze_5816366_full.py');local('validate_5816366_full.py');local('report_5816366_full.py');local('cost_5816366_full.py');local('notebook_5816366_full.py')
    print({'status':'outputs_ready','elapsed_seconds':time.monotonic()-started},flush=True)
if __name__=='__main__':main()
