"""Durable NCEMS execution. Standard dispatch owns sequential proposal/review chains."""
from pathlib import Path
import copy
import platform
from NOVO.artifacts import atomic_json, read_json, file_digest, digest
from NOVO.job_store import JobStore, IntegrityError
from NOVO.runner import Runner, validate_transport, reservation_tokens
from NOVO.ai_models_interface import AIModelsInterface
from .generation import plan, build_request, validate_response

class NCEMSJobStore(JobStore):
    def __init__(self,run_dir,manifest=None):
        path=Path(run_dir)/'run_manifest.json'
        if manifest is None and not path.exists():raise ValueError('An explicit NCEMS manifest is required')
        document=manifest or read_json(path)
        if document.get('study',document.get('config',{}).get('study'))!='NCEMS':raise ValueError('Refusing non-NCEMS store')
        super().__init__(run_dir,manifest)

    def status(self):
        report=super().status()
        chains=[p for p in report['panels'] if p['condition'] in {'G-sequential-different','R-focus-diverse'}]
        report['panel_summary'].update(
            expected_sequential_chains=len(chains),
            completed_sequential_chains=sum(p['complete'] for p in chains),
            expected_review_chains=sum(p['condition']=='R-focus-diverse' for p in chains),
            completed_review_chains=sum(p['condition']=='R-focus-diverse' and p['complete'] for p in chains))
        return report

    def reconcile(self,validator=None):
        """Recover standard attempts only; provider batches have their own lifecycle."""
        validate=validator or validate_response
        report={'recovered':[],'uncertain':[],'prepared_reset':[],'invalid':[],'batch_pending':[]}
        with self.coordinator_lock():
            self.selected_outputs()
            for row in self.connection.execute("SELECT * FROM attempts WHERE status IN ('prepared','dispatched','received','needs_reconciliation') ORDER BY created_at").fetchall():
                a=dict(row);job=self.get_job(a['job_id'])
                if a['owner'].startswith('ncems-batch:'):
                    report['batch_pending'].append(a['job_id']);continue
                path=self.attempt_path(a['job_id'],a['attempt_id'])/'response.json'
                if path.exists():
                    try:
                        request=read_json(self.run_dir/a['request_path'],a['request_file_hash'])
                        response=read_json(path,a['response_file_hash'])
                        self.attach_response(a['attempt_id'],path,file_digest(path));self.record_usage(a['attempt_id'],response)
                        validate_transport(request,response);parsed=validate(request,response)
                        self.succeed(a['attempt_id'],parsed,response);report['recovered'].append(a['job_id'])
                    except Exception as exc:
                        self.fail(a['attempt_id'],'recovery_validation',str(exc),ambiguous=True);report['invalid'].append(a['job_id'])
                elif not a['dispatched_at']:
                    with self.connection:
                        self.connection.execute("UPDATE attempts SET status='cancelled_before_dispatch',lease_until=NULL WHERE attempt_id=?",(a['attempt_id'],))
                        self.connection.execute("UPDATE budget_reservations SET status='released',charged_tokens=0 WHERE attempt_id=?",(a['attempt_id'],))
                        self.connection.execute("UPDATE jobs SET status='ready' WHERE job_id=?",(a['job_id'],))
                        self.event('recovered_before_dispatch',a['job_id'],a['attempt_id'])
                    report['prepared_reset'].append(a['job_id'])
                else:
                    self.fail(a['attempt_id'],'unknown_provider_outcome','Dispatched request has no saved response; reconcile before resubmission',ambiguous=True)
                    report['uncertain'].append(a['job_id'])
            self.refresh_ready()
        return report


def create_store(config,jobs,run_dir,source_manifest=None):
    """Freeze immutable configuration, schedule and source identities locally."""
    config=copy.deepcopy(config)
    if config.get('study')!='NCEMS' or not config.get('run_id'):raise ValueError('Explicit NCEMS study/run_id required')
    root=Path(config.get('project_root',Path(__file__).resolve().parents[2]))
    prompt_root=root/Path(config.get('prompt_root','prompts/ncems/v2_sequential_reviews'))
    prompt_hashes={p.name:file_digest(p) for p in sorted(prompt_root.glob('*')) if p.is_file()}
    code_hashes={str(p.relative_to(root)):file_digest(p) for folder in ('src/NCEMS','src/NOVO') for p in sorted((root/folder).glob('*.py'))}
    manifest={'schema_version':'ncems_run_v1','study':'NCEMS','run_id':config['run_id'],'config':config,
              'source_manifest':source_manifest or {},'schedule_hash':digest(jobs),'prompt_hashes':prompt_hashes,
              'code_hashes':code_hashes,'python':platform.python_version()}
    store=NCEMSJobStore(run_dir,manifest)
    store.add_jobs(jobs)
    for job in jobs:
        if job.get('blocked_reason'):store.block_input(job['job_id'],job['blocked_reason'])
    atomic_json(store.run_dir/'schedule.json',jobs)
    return store


def freeze(config,manifests,run_dir=None,jobs=None):
    if jobs is None:jobs=plan(config,manifests)['jobs']
    root=Path(config.get('project_root',Path(__file__).resolve().parents[2]))
    run_dir=run_dir or root/Path(config.get('generated_root','data/NCEMS-data/generated'))/config['run_id']
    store=create_store(config,jobs,run_dir,manifests.get('source_manifest',{}))
    atomic_json(store.run_dir/'inputs.json',manifests)
    return store


def open_run(path):return NCEMSJobStore(path)


def verify_frozen_artifacts(store):
    cfg=store.manifest['config']
    root=Path(cfg.get('project_root',Path(__file__).resolve().parents[2]))
    prompt_root=root/Path(cfg.get('prompt_root','prompts/ncems/v2_sequential_reviews'))
    for name,expected in store.manifest.get('prompt_hashes',{}).items():
        path=prompt_root/name
        if not path.is_file() or file_digest(path)!=expected:
            raise IntegrityError('Frozen prompt bundle changed; create a new run: '+name)
    return True


def _bounds(store,max_jobs,*,live,adapter):
    if not live and adapter is None:raise ValueError('Provider execution requires explicit --live')
    if type(max_jobs) is not int or max_jobs<1:raise ValueError('Positive max_jobs required')
    verify_frozen_artifacts(store)
    runtime=store.manifest['config'].get('runtime',{})
    if runtime.get('max_attempts_per_job',1)!=1:raise ValueError('NCEMS permits one attempt per job')
    policy=runtime.get('budget_policy')
    if not isinstance(policy,dict):raise ValueError('Freeze explicit runtime budget_policy before dispatch')
    for field in ('max_jobs','max_submissions','token_budget'):
        if type(policy.get(field)) is not int or policy[field]<=0:raise ValueError('Positive frozen budget required: '+field)
    if max_jobs>policy['max_jobs']:raise ValueError('Requested jobs exceed frozen dispatch bound')
    filters=store.manifest['config'].get('dispatch_filters',{})
    if filters:
        if filters.get('development_only') and store.manifest['config'].get('phase')!='development':
            raise ValueError('Development dispatch filters cannot apply to a confirmation run')
        if type(filters.get('max_jobs')) is int and max_jobs>filters['max_jobs']:
            raise ValueError('Requested jobs exceed frozen development dispatch bound')
    attempts=store.connection.execute("SELECT COUNT(*) FROM attempts WHERE status != 'cancelled_before_dispatch'").fetchone()[0]
    if attempts>=policy['max_submissions']:raise ValueError('Frozen submission budget exhausted')
    return runtime,policy,policy['max_submissions']-attempts


def run_standard(store,config=None,*,max_jobs,live=False,adapter=None,condition='G-sequential-different'):
    if condition not in {'G-sequential-different','R-focus-diverse'}:raise ValueError('Standard transport is reserved for sequential proposal/review conditions')
    runtime,policy,remaining=_bounds(store,max_jobs,live=live,adapter=adapter)
    timeout=runtime.get('per_attempt_timeout_seconds')
    if not isinstance(timeout,(int,float)) or timeout<=0:raise ValueError('Freeze a positive standard request timeout')
    task='proposal' if condition=='G-sequential-different' else 'review'
    jobs=[j for j in store.jobs() if j.get('condition')==condition and j.get('task')==task]
    if any(j.get('execution_route')!='standard' for j in jobs):
        raise ValueError('Frozen condition uses an older transport policy; create a new run')
    if not jobs:return {**store.status(),'new_submissions':0,'stop_reason':'no_sequential_jobs'}
    if adapter is None:
        from .batch import sdk_compatibility
        from NOVO.ai_models_interface import MODEL_REGISTRY
        for name in {MODEL_REGISTRY[j['model']]['provider'] for j in jobs}:
            report=sdk_compatibility(name,'standard')
            if not report['compatible']:raise ValueError(report['reason'])
    provider=adapter or AIModelsInterface(live=live,timeout_seconds=timeout)
    def request_builder(job,outputs):
        request=build_request(job,outputs)
        if live:
            readiness=store.manifest['config'].get('provider_readiness',{}).get(job['model'],{})
            if readiness.get('account_access_verified') is not True or readiness.get('standard_compatible') is not True:
                raise ValueError('Verified model access and standard compatibility required')
            capacity=readiness.get('context_window_tokens')
            if type(capacity) is not int or reservation_tokens(request)>capacity:
                raise ValueError('Verified context capacity is missing or exceeded')
        return request
    runner=Runner(store,provider,request_builder=request_builder,validator=validate_response,max_attempts=1,
                  per_attempt_timeout_seconds=timeout,retry_delays=())
    return runner.run(max_jobs=max_jobs,max_submissions=min(max_jobs,remaining),token_budget=policy['token_budget'],
                      timeout_seconds=policy.get('wall_time_seconds'),job_ids=[j['job_id'] for j in jobs])
