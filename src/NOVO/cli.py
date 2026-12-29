"""Notebook-independent NOVO commands. All commands default to offline work."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import importlib.metadata
import platform

from .artifacts import atomic_json, digest, file_digest, read_json, safe_component
from .config import load_config, validate_config
from .job_store import JobStore
from .paths import find_project_root


def _run_path(run, *, call_id=None, trial_id=None):
    """Resolve durable identities while storing each trial underneath its call.

    Explicit paths may name a trial or its runtime directory. Bare legacy IDs
    are resolved by immutable manifest identity, not the old directory name.
    """
    root = find_project_root()
    base = (root / 'data/NOVO-data/generated').resolve()
    path = (base / str(run)).resolve()
    if not path.is_relative_to(base):
        raise ValueError('Run must resolve within data/NOVO-data/generated')
    if (path / 'run_manifest.json').is_file():
        return path
    if (path / 'runtime/run_manifest.json').is_file():
        return path / 'runtime'
    if Path(str(run)).name == str(run):
        matches = []
        for manifest in base.rglob('run_manifest.json'):
            if read_json(manifest).get('run_id') == run:
                if call_id is None or manifest.relative_to(base).parts[0] == str(call_id):
                    matches.append(manifest.parent.resolve())
        if len(matches) > 1:
            raise ValueError('Ambiguous run ID; provide the call-qualified trial/runtime path')
        if matches:
            if not matches[0].is_relative_to(base):
                raise ValueError('Run resolves outside generated data')
            return matches[0]
    if call_id is not None:
        for value in (str(call_id), str(trial_id or run), str(run)):
            if not value or safe_component(value) != value:
                raise ValueError('Call, trial and run IDs must be simple path components')
        trial = base / str(call_id) / str(trial_id or run)
        return trial / 'measurements' / str(run) if trial_id else trial / 'runtime'
    return path


def _scheduled_call(jobs):
    calls = {str(j['call_id']) for j in jobs}
    if len(calls) != 1:
        raise ValueError('Freeze one call per run; multi-call coordinators must plan each call separately')
    return calls.pop()


def _storage_migration_compatible(store, current):
    """Allow only a documented CLI storage migration, never scientific changes."""
    receipt = store.run_dir / 'storage_migration.json'
    if not receipt.is_file():
        return False
    migration = read_json(receipt)
    if migration.get('schema_version') != 'novo_storage_migration_v1':
        return False
    if migration.get('manifest_sha256') != file_digest(store.run_dir / 'run_manifest.json'):
        return False
    changes = migration.get('code_compatibility', {})
    if set(changes) != {'src/NOVO/cli.py'}:
        return False
    expected = dict(store.manifest.get('implementation_hashes', {}))
    for name, hashes in changes.items():
        if expected.get(name) != hashes.get('from') or current.get(name) != hashes.get('to'):
            return False
        expected[name] = hashes['to']
    return expected == current


def open_run(run):
    path = _run_path(run)
    if not (path / 'run_manifest.json').is_file() or not (path / 'runtime.sqlite').is_file():
        raise ValueError('Unknown run; freeze a schedule with plan first')
    return JobStore(path)


def _implementation_hashes(root):
    return {str(p.relative_to(root)): file_digest(p)
            for p in sorted((root / 'src/NOVO').rglob('*.py'))}


def _environment():
    packages={}
    for name in ('numpy','scipy','pandas','pyarrow','PyYAML','matplotlib','openai','anthropic','google-genai','torch','transformers','tokenizers'):
        try: packages[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError: packages[name]=None
    return {'python':platform.python_version(),'packages':packages}


def _prompt_hashes(config):
    from .prompt_templates import PromptManager
    root = PromptManager(config.get('prompt_root')).root
    return {str(p.resolve()):file_digest(p) for p in sorted(root.iterdir()) if p.is_file()}


def _manifest_inputs(config, supplied=None):
    from .proposal_generation import load_manifests
    source = supplied or config.get('source_manifest')
    if not source:
        raise ValueError('Specify --manifest PREPARED_DIRECTORY or source_manifest in config')
    path = Path(source)
    if not path.is_absolute():
        path = Path(config['project_root']) / path
    if path.is_dir():
        bundle = load_manifests(path)
        hashes = {str(p.resolve()):file_digest(p) for p in sorted(path.glob('*.jsonl'))}
    else:
        report = read_json(path)
        if 'records' in report:
            bundle = report['records']
        elif 'paths' in report:
            bundle = {k:[json.loads(line) for line in Path(v).read_text().splitlines() if line.strip()]
                      for k,v in report['paths'].items() if str(v).endswith('.jsonl')}
        else:
            bundle = report
        hashes = {str(path.resolve()):file_digest(path)}
        for value in report.get('paths',{}).values():
            if Path(value).is_file(): hashes[str(Path(value).resolve())] = file_digest(value)
    if not isinstance(bundle,dict) or 'calls' not in bundle or 'proposals' not in bundle:
        raise ValueError('Prepared manifest needs calls and proposals records')
    return bundle, hashes


def plan(config, manifest=None, *, dry_run=True):
    from .proposal_generation import planning_report as proposals
    from .review_generation import planning_report as reviews
    bundle, hashes = _manifest_inputs(config,manifest)
    reports = [proposals(config,bundle),reviews(config,bundle)]
    jobs = [j for r in reports for j in r['jobs']]
    blocked = [b for r in reports for b in r['blocked']]
    summary = {'scheduled_jobs':len(jobs),'blocked':blocked,'dry_run':dry_run,
               'calls':len(bundle['calls']),'proposals':len(bundle['proposals'])}
    if dry_run: return summary
    if not jobs: raise ValueError('No eligible jobs to freeze; inspect dry-run blockers')
    if not config.get('run_id') or safe_component(config['run_id']) != config['run_id']:
        raise ValueError('run_id must be a simple nonempty filesystem identifier')
    root = Path(config['project_root'])
    frozen = {'schema_version':'novo_run_v1','run_id':config['run_id'],'config':config,
              'source_hashes':hashes,'bundle_hash':digest(bundle),'schedule_hash':digest(jobs),
              'implementation_hashes':_implementation_hashes(root),'prompt_hashes':_prompt_hashes(config),'blocked':blocked,
              'environment':_environment(),'scientific_status':'development_unvalidated'}
    run_path = _run_path(config['run_id'], call_id=_scheduled_call(jobs))
    store = JobStore(run_path,manifest=frozen)
    try:
        with store.coordinator_lock(): store.add_jobs(jobs)
    finally: store.close()
    return {**summary,'run_id':config['run_id'],'run_dir':str(run_path)}


def measure(config, stage, source, *, dry_run=True):
    from .measurement_jobs import planning_report
    source = Path(source).resolve()
    records = read_json(source)
    if isinstance(records,dict): records = records.get('records')
    if not isinstance(records,list): raise ValueError('Measurement input must be a record array or records object')
    report = planning_report(config,stage,records)
    jobs = report['jobs']
    summary = {'stage':stage,'scheduled_jobs':len(jobs),'blocked':report['blocked'],'dry_run':dry_run}
    if dry_run: return summary
    if not jobs: raise ValueError('No eligible measurement jobs to freeze')
    if not config.get('run_id') or safe_component(config['run_id']) != config['run_id']:
        raise ValueError('run_id must be a simple nonempty filesystem identifier')
    frozen = {'schema_version':'novo_run_v1','run_id':config['run_id'],'config':config,
              'measurement_stage':stage,'records_hash':digest(records),'source_hashes':{str(source):file_digest(source)},
              'schedule_hash':digest(jobs),'implementation_hashes':_implementation_hashes(Path(config['project_root'])),
              'prompt_hashes':_prompt_hashes(config),'blocked':report['blocked'],
              'environment':_environment(),'scientific_status':'development_unvalidated'}
    run_path = _run_path(config['run_id'], call_id=_scheduled_call(jobs), trial_id=config.get('storage_trial_id'))
    store = JobStore(run_path,manifest=frozen)
    try:
        with store.coordinator_lock(): store.add_jobs(jobs)
    finally: store.close()
    return {**summary,'run_id':config['run_id'],'run_dir':str(run_path)}


def _positive(value, name, *, integer=False):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value <= 0 or (integer and type(value) is not int):
        raise ValueError(f'{name} must be a positive '+('integer' if integer else 'finite number'))
    return value


def context_report(store):
    """Check the entire native-size chain before paying for its first member.

    max_serialized_proposal_bytes is an operator-certified upper bound on one
    complete scientific history object, including JSON indentation. It is not
    a guessed tokenizer ratio. Actual bounds are checked again at dispatch.
    """
    readiness=store.manifest['config'].get('provider_readiness',{})
    cells={}; errors=[]
    for job in store.jobs():
        cell=(job['call_id'],job['condition'],job['model'],job.get('target_id'),job['replicate_id'])
        try:
            entry=readiness.get(job['model'],{})
            limit=_positive(entry.get('context_window_tokens'),'context_window_tokens',integer=True)
            bound=job['request']['input_token_bound']+job['request']['max_output_tokens']
            if job['condition']=='G-sequential-different' and job['dependencies']:
                memory=job['request'].get('memory_policy')
                history=_positive(memory['max_serialized_bytes'] if memory else entry.get('max_serialized_proposal_bytes'),'max_serialized_history_bytes',integer=True)
                # JSON list indentation and separators beyond each serialized object.
                from .proposal_memory import history_count
                bound += history_count(memory,len(job['dependencies']))*(3*history+32)
            cells[cell]=max(cells.get(cell,0),bound)
            if bound>limit: raise ValueError(f'full-chain/request bound {bound} exceeds context capacity {limit}')
        except (ValueError,KeyError,TypeError) as exc:
            errors.append(f"{job['job_id']}: {exc}")
    return {'valid':not errors,'errors':errors,'cell_bounds':[{'cell':list(k),'conservative_token_bound':v} for k,v in cells.items()]}


def preflight(store, *, require_context=False):
    from .ai_models_interface import validate_request
    manifest = store.manifest
    config = manifest.get('config',{})
    report = validate_config(config,stage='confirmation' if config.get('phase')=='confirmation' else 'live')
    errors = list(report['errors'])
    if manifest.get('environment') != _environment():
        errors.append('Python/package environment differs from frozen manifest; use its pinned environment or freeze a new run')
    root = find_project_root()
    current_hashes = _implementation_hashes(root)
    if manifest.get('implementation_hashes') != current_hashes and not _storage_migration_compatible(store,current_hashes):
        errors.append('Implementation differs from frozen manifest; freeze a new run')
    if manifest.get('prompt_hashes') != _prompt_hashes(config):
        errors.append('Prompt files differ from frozen manifest; freeze a new run')
    for path, expected in manifest.get('source_hashes',{}).items():
        if not Path(path).is_file() or file_digest(path)!=expected:
            errors.append('Prepared input changed or disappeared: '+path)
    jobs = store.jobs()
    # Runtime adds status fields; compare only immutable specifications using the database hash.
    specs = [json.loads(row[0]) for row in store.connection.execute('SELECT spec_json FROM jobs ORDER BY rowid')]
    if digest(specs)!=manifest.get('schedule_hash'):
        errors.append('Frozen schedule integrity mismatch')
    pending_history = 0
    for job in jobs:
        request = dict(job['request'])
        if request.get('history_pending'):
            pending_history += 1
            request['history_pending'] = False
        try: validate_request(request)
        except (ValueError,KeyError,TypeError) as exc: errors.append(f"{job['job_id']}: {exc}")
    context=context_report(store)
    if require_context: errors.extend(context['errors'])
    return {'valid':not errors,'errors':errors,'warnings':report['warnings'],'context':context,
            'jobs':len(jobs),'history_resolved_at_dispatch':pending_history,
            'account_access_verified':False,'context_capacity_verified':context['valid'],'offline':True}


def execution_bounds(store, args, *, pilot=False):
    config=store.manifest['config']
    if pilot and config.get('phase')!='development':
        raise ValueError('Live preflight is development-only; confirmation runs cannot contain pilot outputs')
    policy=config.get('runtime',{}).get('budget_policy')
    if not isinstance(policy,dict): raise ValueError('budget_policy must be an object')
    bounds={}
    for name in ('max_jobs','max_submissions','token_budget','timeout_seconds'):
        cap=policy.get(name)
        if cap is not None: _positive(cap,name+' policy',integer=name!='timeout_seconds')
        value=getattr(args,name,None)
        if value is None: value=cap
        _positive(value,name,integer=name!='timeout_seconds')
        if cap is not None and value>cap: raise ValueError(f'{name} exceeds frozen budget policy')
        bounds[name]=value
    readiness=config.get('provider_readiness',{})
    if not pilot:
        for model in {j['model'] for j in store.jobs()}:
            if readiness.get(model,{}).get('account_access_verified') is not True:
                raise ValueError('Missing bounded provider-access pilot evidence for '+model)
    return bounds


def execute(store, args, *, pilot=False):
    if store.manifest['config'].get('measurement_execution',{}).get('mode')=='google_batch' and any(j['task'] in ('component_extraction','review_extraction') for j in store.jobs()):
        raise ValueError('Frozen measurement policy requires run_gemini_batch.py; synchronous extraction is disabled')
    from .ai_models_interface import AIModelsInterface, validate_response
    from .proposal_generation import build_request
    from .runner import Runner
    if not args.live: raise ValueError('Provider execution requires explicit --live')
    check = preflight(store,require_context=True)
    if not check['valid']: raise ValueError('Preflight failed: '+'; '.join(check['errors']))
    config = store.manifest['config']
    runtime = config['runtime']
    bounds=execution_bounds(store,args,pilot=pilot)
    selection=config.get('pilot_dispatch')
    if selection is not None:
        if config.get('phase')!='development': raise ValueError('Pilot dispatch filters are development-only')
        limit=_positive(selection.get('proposal_slot_cap'),'proposal_slot_cap',integer=True)
        targets=selection.get('review_target_ids',[])
        bounds['job_ids']=[j['job_id'] for j in store.jobs() if
            (j['task']=='proposal' and j['slot_index']<=limit) or
            (j['task']=='review' and j['target_id'] in targets)]
        if selection.get('allowed_model_tasks') is not None:
            allowed={tuple(x) for x in selection['allowed_model_tasks']}
            bounds['job_ids']=[jid for jid in bounds['job_ids'] if
                              (store.get_job(jid)['model'],store.get_job(jid)['task']) in allowed]
        excluded=set(selection.get('excluded_logical_slots',[]))
        bounds['job_ids']=[jid for jid in bounds['job_ids'] if '|'.join(str(store.get_job(jid)[k]) for k in
                          ('model','condition','target_id','slot_index','replicate_id')) not in excluded]
    readiness=config.get('provider_readiness',{})
    # Apply transport routing after any pilot selection, preventing sync fallback.
    from .gemini_batch import uses_batch
    batch_ids={j['job_id'] for j in store.jobs() if uses_batch(config,j)}
    if batch_ids:
        selected=bounds.get('job_ids',[j['job_id'] for j in store.jobs()])
        bounds['job_ids']=[jid for jid in selected if jid not in batch_ids]
    def bounded_request(job, selected):
        request=build_request(job,selected)
        if job['condition']=='G-sequential-different' and job['dependencies']:
            memory=request.get('memory_policy')
            history_limit=memory['max_serialized_bytes'] if memory else readiness[job['model']]['max_serialized_proposal_bytes']
            for item in request['_payload']['ORDERED_PREVIOUS_PROPOSALS']:
                size=len(json.dumps(item,ensure_ascii=False,sort_keys=True,indent=2).encode('utf-8'))
                if size>history_limit:
                    raise ValueError('Selected predecessor exceeds frozen complete-history byte bound; preserve output and block chain')
        limit=readiness[job['model']]['context_window_tokens']
        if request['input_token_bound']+request['max_output_tokens']>limit:
            raise ValueError('Full request exceeds verified conservative context capacity; history cannot be trimmed')
        return request
    runner=Runner(store,AIModelsInterface(live=True),request_builder=bounded_request,
                  validator=validate_response,provider_concurrency=runtime.get('provider_concurrency'),
                  provider_rate_limits=runtime.get('provider_rate_limits'),
                  max_attempts=runtime['max_attempts_per_job'],
                  per_attempt_timeout_seconds=runtime['per_attempt_timeout_seconds'])
    previous={}
    for sig in (signal.SIGINT,signal.SIGTERM):
        previous[sig]=signal.signal(sig,lambda *_:runner.request_stop())
    try:
        result=runner.run(**bounds)
        if 'job_ids' in bounds:
            chosen=[store.get_job(jid) for jid in bounds['job_ids']]
            result['dispatch_selection']={'scheduled_in_full_run':len(store.jobs()),'selected':len(chosen),
                'succeeded':sum(j['status']=='succeeded' for j in chosen),
                'complete':all(j['status']=='succeeded' for j in chosen),
                'scope':'development_smoke_test_partial_native_panels' if selection else 'frozen_transport_routing'}
        if pilot:
            models={}
            for job in store.jobs(status='succeeded'):
                attempt=store.get_attempt(job['selected_attempt'])
                response=read_json(store.run_dir/attempt['response_path'],attempt['response_file_hash'])
                models[job['model']]={'account_access_verified':response.get('returned_model')==job['model'],
                                      'observed_returned_model':response.get('returned_model')}
            result.update(pilot=True,phase='development',provider_observations=models,
                          context_capacity_certified_by_pilot=False)
            atomic_json(store.run_dir/'pilot_report.json',result,overwrite=True)
        return result
    finally:
        for sig,handler in previous.items(): signal.signal(sig,handler)


def launch(run, args):
    """Detach a bounded CLI worker from its notebook/terminal; no notebook event loop."""
    store=open_run(run)
    try:
        check=preflight(store,require_context=True)
        if not check['valid']: raise ValueError('Preflight failed: '+'; '.join(check['errors']))
        execution_bounds(store,args)
        run_dir=store.run_dir
    finally: store.close()
    if not args.live: raise ValueError('Background provider execution requires --live')
    command=[sys.executable,'-m','NOVO','run','--run',run,'--live']
    for name in ('max_jobs','max_submissions','token_budget','timeout_seconds'):
        value=getattr(args,name,None)
        if value is not None: command += ['--'+name.replace('_','-'),str(value)]
    env=dict(os.environ)
    env['PYTHONPATH']=str(find_project_root()/'src')+os.pathsep+env.get('PYTHONPATH','')
    log_path=run_dir/'worker.log'
    with log_path.open('ab') as log:
        process=subprocess.Popen(command,cwd=find_project_root(),env=env,stdin=subprocess.DEVNULL,
                                 stdout=log,stderr=subprocess.STDOUT,start_new_session=True,close_fds=True)
    return {'pid':process.pid,'run_id':run,'log':str(log_path),'command':command,
            'status':'launched_check_status_and_log','survives_notebook_close':True,
            'requires_running_host':True}


def parser():
    p=argparse.ArgumentParser(prog='python -m NOVO',description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    for name in ('validate-config','ingest','prepare-inputs','plan'):
        q=sub.add_parser(name); q.add_argument('--config',required=True)
        if name in ('prepare-inputs','plan'): q.add_argument('--manifest')
        if name=='prepare-inputs': q.add_argument('--offline',action='store_true',required=True)
        if name=='plan': q.add_argument('--dry-run',action='store_true')
    q=sub.add_parser('measure');q.add_argument('--config',required=True);q.add_argument('--input',required=True)
    from .measurement_jobs import STAGES
    q.add_argument('--stage',choices=sorted(STAGES),required=True);q.add_argument('--dry-run',action='store_true')
    q=sub.add_parser('embed');q.add_argument('--config',required=True);q.add_argument('--input',required=True)
    q.add_argument('--encoder',choices=['biolinkbert','specter2'])
    q.add_argument('--encoder-config',help='Explicit JSON encoder specification with immutable revisions')
    q.add_argument('--output',required=True);q.add_argument('--offline',action='store_true',required=True)
    q=sub.add_parser('validation-export');q.add_argument('--input',required=True);q.add_argument('--output-dir',required=True)
    q=sub.add_parser('validation-import');q.add_argument('--input',required=True);q.add_argument('--decisions',required=True)
    q.add_argument('--linkage',required=True);q.add_argument('--version',required=True);q.add_argument('--output',required=True)
    for name in ('preflight','run','start','resume','status','reconcile','export'):
        q=sub.add_parser(name); q.add_argument('--run',required=True)
        if name=='reconcile': q.add_argument('--offline',action='store_true',required=True)
        if name=='preflight':
            mode=q.add_mutually_exclusive_group(required=True)
            mode.add_argument('--offline',action='store_true');mode.add_argument('--live',action='store_true')
        if name in ('run','resume','start','preflight'):
            if name!='preflight': q.add_argument('--live',action='store_true')
            for flag in ('max-jobs','max-submissions','token-budget'): q.add_argument('--'+flag,type=int)
            q.add_argument('--timeout-seconds',type=float)
    q=sub.add_parser('analyze');q.add_argument('--input',required=True);q.add_argument('--output',required=True)
    q.add_argument('--endpoint',choices=['set-metrics','matched-diversity','family-synthesis','proposal-panels','review-panels','sequential-comparison'],required=True)
    q.add_argument('--seed',type=int,default=0)
    q=sub.add_parser('validate-results');q.add_argument('--input',required=True)
    return p


def dispatch(args):
    if args.command in ('embed','validation-export','validation-import'):
        from .measurement_pipeline import embed_records,export_validation_packets,import_validation_decisions
        from .paths import resolve_path
        from .provenance import read_records
        root=find_project_root();boundary=root/'data/NOVO-data/prepared'
        records=read_records(args.input)
        if isinstance(records,dict): records=records.get('records')
        if not isinstance(records,list): raise ValueError('Input must contain a record array')
        if args.command=='validation-export':
            destination=resolve_path(root,args.output_dir,within=boundary)
            return export_validation_packets(records,destination)
        destination=resolve_path(root,args.output,within=boundary)
        if args.command=='validation-import':
            result=import_validation_decisions(records,args.decisions,args.linkage,validation_version=args.version)
            atomic_json(destination,result)
            return {'output':str(destination),'records':len(result),'version':args.version}
        from .embedding_encoder import PinnedEncoder
        config=load_config(args.config);settings=config.get('embedding',{})
        if getattr(args,'encoder',None) or getattr(args,'encoder_config',None):
            from study_embeddings.factory import create_encoder
            if getattr(args,'encoder_config',None):
                spec_path=Path(args.encoder_config)
                settings=json.loads((spec_path if spec_path.is_absolute() else root/spec_path).read_text())
            else:
                settings=config.get('encoders',{}).get(args.encoder,settings if args.encoder=='biolinkbert' else {})
            settings={**settings,'encoder_key':getattr(args,'encoder',None) or settings.get('encoder_key','biolinkbert')}
            encoder=create_encoder(settings,local_files_only=True)
        else:
            # Historical commands keep their existing encoder/cache identity.
            for key in ('model_id','encoder_revision','tokenizer_revision'):
                if not settings.get(key): raise ValueError('Explicit embedding setting required: '+key)
            encoder=PinnedEncoder(settings['model_id'],encoder_revision=settings['encoder_revision'],
                                  tokenizer_revision=settings['tokenizer_revision'],device=settings.get('device','cpu'),local_files_only=True)
        result=embed_records(records,encoder,boundary/'embedding_cache',
                             content_tokens=settings.get('content_tokens',448),overlap=settings.get('overlap',64),
                             manifest_path=destination)
        return {'output':str(destination),'embedded_records':len(result['records']),'blocked':result['blocked'],'offline':True}
    if args.command in ('validate-config','ingest','prepare-inputs','plan'):
        config=load_config(args.config)
        if args.command=='validate-config': return validate_config(config)
        if args.command=='ingest':
            from .novo_ingest import ingest
            result=ingest(config)
            return {k:v for k,v in result.items() if k!='records'}
        if args.command=='prepare-inputs':
            bundle,hashes=_manifest_inputs(config,args.manifest)
            from .call_packets import validate_call_packet
            reports=[{'call_id':r['call_id'],'validation':validate_call_packet(r.get('call_packet',{}))}
                     for r in bundle['calls']]
            return {'offline':True,'calls':reports,'source_hashes':hashes,
                    'note':'Validates existing packets; no extraction or retrieval performed'}
        return plan(config,args.manifest,dry_run=args.dry_run)
    if args.command=='measure': return measure(load_config(args.config),args.stage,args.input,dry_run=args.dry_run)
    if args.command=='start': return launch(args.run,args)
    if args.command in ('preflight','run','resume','status','reconcile','export'):
        store=open_run(args.run)
        try:
            if args.command=='preflight': return execute(store,args,pilot=True) if args.live else preflight(store)
            if args.command in ('run','resume'): return execute(store,args)
            if args.command=='status': return store.status()
            if args.command=='export': return store.export()
            from .ai_models_interface import validate_response
            with store.coordinator_lock(): return store.reconcile(validator=validate_response)
        finally: store.close()
    data=read_json(args.input)
    if args.command=='validate-results':
        if not isinstance(data,dict): raise ValueError('Expected a result object')
        required={'endpoint','input_hash','implementation_hash','result','scientific_validation'}
        missing=sorted(required-data.keys())
        return {'valid':not missing,'missing':missing,'scientific_validation':data.get('scientific_validation'),
                'note':'Artifact envelope validation; does not certify scientific validity'}
    from .diversity_inference import set_metrics,matched_effect
    from .novo_synthesis import synthesize
    if args.endpoint=='set-metrics': result=set_metrics(data['vectors'])
    elif args.endpoint=='matched-diversity': result=matched_effect(data['human'],data['ai'],seed=args.seed)
    elif args.endpoint=='family-synthesis': result=synthesize(data['effects'],seed=args.seed)
    elif args.endpoint=='sequential-comparison':
        from .sequential_analysis import compare_sequential
        result=compare_sequential(data['records'],**{**data['comparison'],'seed':args.seed})
    else:
        from .panel_analysis import proposal_panels,review_panels,aggregate_call_effects
        function=proposal_panels if args.endpoint=='proposal-panels' else review_panels
        panels=function(data['records'],data['cohorts'],dimensions=data.get('dimensions'),seed=args.seed,
                        support=data.get('support','present_conditioned'))
        result={'panels':panels,'spread':aggregate_call_effects(panels,metric='spread'),
                'vendi_q1':aggregate_call_effects(panels,metric='vendi_q1')}
    output=Path(args.output).resolve();root=find_project_root()
    if not output.is_relative_to(root/'results-NOVO'): raise ValueError('Analysis outputs must be under results-NOVO')
    report={'endpoint':args.endpoint,'input_hash':file_digest(args.input),
            'implementation_hash':digest(_implementation_hashes(root)),'seed':args.seed,
            'result':result,'scientific_validation':data.get('scientific_validation','awaiting_external_validation')}
    atomic_json(output,report)
    return {'output':str(output),'endpoint':args.endpoint,'scientific_validation':report['scientific_validation']}


def main(argv=None):
    args=parser().parse_args(argv)
    try:
        result=dispatch(args)
        print(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2))
        return 0 if result.get('valid',True) else 2
    except (ValueError,KeyError,TypeError,OSError,RuntimeError) as exc:
        print(json.dumps({'error':str(exc),'command':args.command}),file=sys.stderr)
        return 2
