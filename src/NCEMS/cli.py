"""Explicit NCEMS actions. Imports, preflight and plan never contact providers."""
from __future__ import annotations
import argparse
import copy
import json
from pathlib import Path
from .config import load_config, validate_config
from .contracts import write_json, canonical_hash
from .paths import find_project_root, resolve_path, version_path

def _config(args):
    config=load_config(args.config)
    if getattr(args,'run',None): config['run_id']=args.run
    return config

def _run_path(config, run):
    if not run: raise ValueError('An explicit --run ID is required')
    # Subrun notation is created by measure, never arbitrary paths.
    parts=run.split('/')
    if len(parts)==1:return version_path(config['generated_root'],run)
    if len(parts)==3 and parts[1]=='measurements':
        return version_path(version_path(config['generated_root'],parts[0])/'measurements',parts[2])
    raise ValueError('Run must be an ID or RUN_ID/measurements/SUBRUN_ID')

def _bundle(config):
    from .ingest import ingest_sources
    return ingest_sources(config)

def _preflight(config,bundle):
    from .generation import plan
    from .batch import sdk_compatibility
    report=validate_config(config)
    schedule=plan(config,bundle)
    return {**report,'ready':False if schedule['blocked'] else report['ready'],
            'source_counts':bundle['counts'],'source_errors':bundle['errors'],'source_warnings':bundle['warnings'],
            'planned_counts':schedule['counts'],'blocked_slots':len(schedule['blocked']),
            'blocked_stages':sorted({r['task'] for r in schedule['blocked']}),
            'rubric_unresolved':bundle['call_packet']['unresolved_inputs'],
            'persona_unresolved':sorted({r for a in bundle['persona_assignments'] for r in a.get('reasons',[])}),
            'local_sdk_compatibility':{provider:{mode:sdk_compatibility(provider,mode) for mode in ('batch','standard')} for provider in ('openai','anthropic','google')},
            'paths':{key:config[key] for key in ('source_root','prepared_root','generated_root','embedding_root','results_root')}}

def measurement_sources(store):
    from .measurement import plan_sources
    from .exports import selected_records
    from .ingest import build_review_sections
    bundle=json.loads((store.run_dir/'inputs.json').read_text())
    selected=selected_records(store)
    proposals=[p for p in bundle['proposals'] if p.get('eligibility',{}).get('eligible',True)]
    reviews=[r for r in bundle['reviews'] if r.get('eligibility',{}).get('eligible',True)]
    for row in selected:
        if row['task']=='proposal':proposals.append(row)
        elif row['task']=='review':
            row['review_sections']=build_review_sections(row)
            reviews.append(row)
    sources=plan_sources(proposals,reviews)
    # P10 can use accepted P05 records from the same frozen human targets.
    # Missing extraction remains unmapped; it never supplies a new appraisal.
    registry=store.run_dir/'measurements/registry.json'
    if registry.exists() and 'P05' in json.loads(registry.read_text()):
        components={r['source_uid']:r for r in collected_measurements(store,'P05')
                    if r.get('measurement_status')=='accepted_unverified' and r.get('measurement')}
        for source in sources['P10']:
            proposal=components.get(source.get('proposal_uid'))
            if proposal:
                source['component_record']=proposal['measurement']
                source['proposal_sections']=proposal['source_sections']
    return sources

def collected_measurements(store,stage):
    from .runtime import open_run
    from .measurement import import_results
    registry=store.run_dir/'measurements/registry.json'
    if not registry.exists():raise ValueError('No frozen measurement registry; run measure --freeze first')
    entries=json.loads(registry.read_text())
    if stage not in entries:raise ValueError(f'No frozen {stage} measurement subrun')
    entry=entries[stage]
    path=resolve_path(store.run_dir,entry['relative_path'],within=store.run_dir/'measurements')
    sub=open_run(path)
    try:
        sources=json.loads((path/'sources.json').read_text())
        outputs=sub.selected_outputs()
        returned=[{'source_uid':job['target_id'],'payload':outputs[job['job_id']],'request':job['request']} for job in sub.jobs() if job['job_id'] in outputs]
        return import_results(sources,returned,stage)
    finally:sub.close()

def prepared_path(config,run,analysis,task,encoder):
    return version_path(version_path(config['prepared_root'],analysis),run)/encoder/task

def result_path(config,run,analysis,encoder=None):
    base=version_path(version_path(config['results_root'],run),analysis)
    return base/encoder if encoder else base

def analysis_config(config,run,analysis,override_path=None):
    """Freeze downstream settings separately so encoders do not require regeneration."""
    result=copy.deepcopy(config)
    manifest_path=result_path(config,run,analysis)/'analysis_config.json'
    prior=json.loads(manifest_path.read_text()) if manifest_path.exists() else None
    settings={key:copy.deepcopy(config.get(key,{})) for key in ('analysis','encoders','scoring_policy')}
    if prior:settings=prior['settings']
    if override_path:
        path=resolve_path(config['project_root'],override_path)
        try:override=json.loads(path.read_text())
        except json.JSONDecodeError:
            import yaml
            override=yaml.safe_load(path.read_text())
        if not isinstance(override,dict):raise ValueError('Analysis config must be a mapping')
        if not any(k in override for k in ('analysis','encoders','scoring_policy')):override={'analysis':override}
        if set(override)-{'analysis','encoders','scoring_policy'}:raise ValueError('Analysis overrides may only change analysis, encoders or scoring_policy')
        settings=copy.deepcopy(settings)
        for key,value in override.items():
            if not isinstance(value,dict):raise ValueError(f'Analysis override {key} must be a mapping')
            settings[key].update(value)
    registry=_run_path(config,run)/'measurements/registry.json'
    registry_hash=canonical_hash(json.loads(registry.read_text())) if registry.exists() else None
    manifest={'schema_version':'ncems_analysis_config_v1','run_id':run,'analysis_version':analysis,
              'settings':settings,'measurement_registry_hash':registry_hash}
    if settings.get('analysis',{}).get('recovery_runs'):
        from .recovery_sources import fingerprints
        manifest['recovery_input_hashes']=fingerprints({**result,**settings})
    if prior and canonical_hash(prior)!=canonical_hash(manifest):
        raise ValueError('Analysis settings or measurement selection changed; use a new --analysis version')
    if not prior:write_json(manifest_path,manifest)
    result.update(settings);result['analysis_config_hash']=canonical_hash(manifest)
    return result

def do_prepare(store,analysis,task,encoder_key,config=None):
    from . import prepare
    from study_embeddings.factory import create_encoder
    config=config or store.manifest['config']
    from .recovery_sources import measurements as combined_measurements,scheduled_jobs
    measurements=combined_measurements(store,'P05' if task=='proposals' else 'P10',config)
    encoder=create_encoder(config['encoders'][encoder_key],local_files_only=True)
    destination=prepared_path(config,store.run_id,analysis,task,encoder_key)
    cache=version_path(config['embedding_root'],analysis)/encoder_key
    reuse=config.get('analysis',{}).get('reuse_embedding_cache_from')
    if reuse and not cache.exists():
        import os,shutil
        old_cache=version_path(config['embedding_root'],reuse)/encoder_key
        shutil.copytree(old_cache,cache,copy_function=os.link)
    bundle=json.loads((store.run_dir/'inputs.json').read_text())
    expected=[]
    for source in bundle['proposals' if task=='proposals' else 'reviews']:
        if not source.get('eligibility',{}).get('eligible',True):continue
        expected.append({'sample_uid':source['proposal_uid' if task=='proposals' else 'review_uid'],
                         'target_uid':source.get('proposal_uid') if task=='reviews' else None,
                         'task':task,'origin':'human'})
    for job in scheduled_jobs(store,config):
        if job['task']!=('proposal' if task=='proposals' else 'review'):continue
        expected.append({'sample_uid':job['job_id'],'target_uid':job.get('target_id'),'task':task,'origin':'ai',
                         'model':job['model'],'condition':job['condition'],'replicate_id':job['replicate_id'],
                         'slot_index':job['slot_index']})
    literature=config.get('analysis',{}).get('literature_compatibility',{}).get(encoder_key,{})
    report=getattr(prepare,task)(measurements,encoder,cache,output_dir=destination,expected_members=expected,
        literature_manifest=literature.get('manifest_path') if task=='proposals' else None,
        review_component_label_policy=config.get('analysis',{}).get('review_component_label_policy','literal_v1'),
        prime_embeddings=not bool(reuse))
    return {'task':task,'encoder':encoder_key,'records':len(report['embeddings']),'blocked':report['blocked'],'path':str(destination)}

def do_analyze(config,run,analysis,task,encoder):
    from .facets import compute
    from .inference import evaluate
    tasks=('proposals','reviews') if task=='all' else (task,)
    encoders=('biolinkbert','specter2') if encoder=='all' else (encoder,)
    reports={};pending=[]
    for name in encoders:
        records=[];expected=[];prepared=[]
        for kind in tasks:
            path=prepared_path(config,run,analysis,kind,name)/'embeddings.json'
            if not path.exists():pending.append(str(path));continue
            records.extend(json.loads(path.read_text()))
            preparation=path.parent/'preparation.json'
            if preparation.exists():
                saved=json.loads(preparation.read_text());prepared.append(saved)
                expected.extend(saved.get('expected_members',[]))
        if not records:continue
        analysis_config=copy.deepcopy(config)
        analysis_config['expected_members']=expected
        report=compute(records,config=analysis_config)
        report['metric_rows']=evaluate(report['metric_rows'],policy=config['analysis']['inference_policy'],support_registry=report.get('support_registry'))
        from .synthesis import analyze_secondary
        bundle_path=_run_path(config,run)/'inputs.json'
        bundle=json.loads(bundle_path.read_text()) if bundle_path.exists() else {}
        report.update(analyze_secondary(prepared,bundle,config))
        destination=result_path(config,run,analysis,name)/('analysis_'+task+'.json')
        write_json(destination,report);reports[name]=str(destination)
    return {'reports':reports,'pending':pending}

def do_synthesize(config,run,analysis):
    from .synthesis import build
    from .runtime import open_run
    from collections import Counter,defaultdict
    directory=result_path(config,run,analysis)
    reports=[]
    for encoder in ('biolinkbert','specter2'):
        paths=[directory/encoder/'analysis_all.json']
        if not paths[0].exists(): paths=[directory/encoder/f'analysis_{task}.json' for task in ('proposals','reviews')]
        reports.extend(json.loads(p.read_text()) for p in paths if p.exists())
    if not reports:raise ValueError('No current analysis tables; legacy results are never substituted')
    if (_run_path(config,run)/'run_manifest.json').exists():
        store=open_run(_run_path(config,run))
        try:
            groups=defaultdict(list)
            from .recovery_sources import scheduled_jobs
            for job in scheduled_jobs(store,config):
                groups[(job['task'],job['model'],job['condition'],job['replicate_id'])].append(job)
            yields=[]
            for key,jobs in sorted(groups.items()):
                counts=Counter(job['status'] for job in jobs)
                yields.append(dict(zip(('task','model','condition','replicate'),key),
                    scheduled_n=len(jobs),accepted_n=counts['succeeded'],unavailable_n=len(jobs)-counts['succeeded'],
                    accepted_fraction=counts['succeeded']/len(jobs),status_counts=dict(counts),
                    recovered_n=sum(bool(j.get('recovery_run')) for j in jobs)))
            reports.append({'yield':yields})
        finally:store.close()
    else:
        reports.append({'yield':[{'status':'unavailable','reason':'generation_manifest_not_supplied'}]})
    return build(reports,directory/'synthesis',metadata={'dataset':'NCEMS','run_id':run,'analysis_version':analysis},inference_policy=config['analysis']['inference_policy'])

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    for command in ('ingest','preflight','plan','freeze','status','export','measure','prepare','analyze','synthesize','figures','run-standard','batch','reconcile'):
        p=sub.add_parser(command)
        p.add_argument('--config',default='configs/ncems/defaults_v1.yaml')
        p.add_argument('--run')
        if command in ('ingest','prepare','analyze','synthesize','figures'):p.add_argument('--analysis',default='ncems_v1')
        if command in ('prepare','analyze','synthesize','figures'):p.add_argument('--analysis-config',help='Versioned analysis/encoder settings, without regenerating texts')
        if command in ('plan','measure'):p.add_argument('--dry-run',action='store_true')
        if command=='preflight':p.add_argument('--offline',action='store_true')
        if command=='measure':
            p.add_argument('--stage',required=True,choices=['P05','P10']);p.add_argument('--freeze',action='store_true')
            p.add_argument('--measurement-config',help='Explicit new NCEMS config for a separate measurement version; generation remains frozen')
        if command in ('prepare','analyze'):
            p.add_argument('--task',choices=['proposals','reviews']+(['all'] if command=='analyze' else []),required=True)
            p.add_argument('--encoder',choices=['biolinkbert','specter2']+(['all'] if command=='analyze' else []),required=True)
        if command=='batch':p.add_argument('action',choices=['submit','poll'])
        if command in ('batch','run-standard'):
            p.add_argument('--live',action='store_true');p.add_argument('--max-jobs',type=int,default=1)
        if command=='batch':p.add_argument('--provider',choices=['openai','anthropic','google','all'],required=True)
        if command=='run-standard':p.add_argument('--condition',default='G-sequential-different')
        if command=='reconcile':
            p.add_argument('--batch-id');p.add_argument('--provider-handle',help='Known provider handle as JSON')
            p.add_argument('--confirmed-not-submitted',action='store_true');p.add_argument('--reason')
    args=parser.parse_args(argv)
    try:
        config=_config(args);command=args.command
        if command in ('ingest','preflight','plan','freeze'):
            bundle=_bundle(config)
            if command=='ingest':
                from .ingest import ingest_sources
                destination=version_path(config['prepared_root'],args.analysis)/'sources'
                bundle=ingest_sources(config,output_dir=destination)
                result={'counts':bundle['counts'],'errors':bundle['errors'],'warnings':bundle['warnings'],'path':str(destination)}
            elif command=='preflight':result=_preflight(config,bundle)
            elif command=='plan':
                from .generation import plan
                report=plan(config,bundle)
                result={'counts':report['counts'],'blocked_slots':len(report['blocked']),'blocked_reasons':sorted({x['reason'] for x in report['blocked']})}
            else:
                from .runtime import freeze
                if bundle['errors']:raise ValueError('Resolve source join/identity errors before freeze: '+str(bundle['errors']))
                path=_run_path(config,args.run);store=freeze(config,bundle,path)
                result={'run':str(path),'status':store.status()};store.close()
        else:
            from .runtime import open_run
            store=open_run(_run_path(config,args.run))
            try:
                config=store.manifest['config']
                if command in ('prepare','analyze','synthesize','figures'):
                    config=analysis_config(config,store.run_id,args.analysis,args.analysis_config)
                if command=='status':result=store.status()
                elif command=='export':
                    from .exports import export_run
                    result=export_run(store)
                elif command=='run-standard':
                    from .runtime import run_standard
                    result=run_standard(store,max_jobs=args.max_jobs,live=args.live,condition=args.condition)
                elif command=='batch':
                    from . import batch
                    kwargs=dict(provider=args.provider,live=args.live)
                    if args.action=='submit':kwargs['max_jobs']=args.max_jobs
                    result=getattr(batch,args.action)(store,**kwargs)
                elif command=='reconcile':
                    if args.batch_id:
                        from .batch import reconcile
                        if not args.reason:raise ValueError('Batch reconciliation requires --reason with supporting evidence')
                        result=reconcile(store,args.batch_id,handle=json.loads(args.provider_handle) if args.provider_handle else None,
                                         confirmed_not_submitted=args.confirmed_not_submitted,reason=args.reason)
                    else:
                        if args.provider_handle or args.confirmed_not_submitted:raise ValueError('Batch recovery flags require --batch-id')
                        result=store.reconcile()
                elif command=='measure':
                    from .measurement import plan_jobs
                    from .runtime import create_store
                    sources=measurement_sources(store)[args.stage]
                    subconfig=load_config(args.measurement_config) if args.measurement_config else copy.deepcopy(config)
                    from .contracts import file_hash
                    identity={'sources':sources,'stage':args.stage,
                              'models':subconfig.get('measurement_models',{'extract-components':'gemini-3.8-flash','extract-review-claims':'gemini-3.8-flash'}),'settings':subconfig['provider_settings'].get('gemini-3.8-flash'),
                              'validation':subconfig.get('measurement_validation_version','novo_measurement_validation_v2'),'acceptance':subconfig.get('measurement_acceptance_policy','accept_all_returned_v1'),
                              'mapping':subconfig.get('review_mapping_mode'),
                              'prompts':{p.name:file_hash(p) for p in Path(subconfig['prompt_root']).glob('*') if p.is_file()}}
                    version=f'{args.stage.lower()}-{canonical_hash(identity)[:12]}'
                    subconfig['run_id']=store.run_id+'-'+version
                    report=plan_jobs(subconfig,args.stage,sources)
                    result={'stage':args.stage,'sources':len(sources),'planned':len(report['jobs']),'blocked':report['blocked']}
                    if args.freeze:
                        relative='measurements/'+version;destination=store.run_dir/relative
                        substore=create_store(subconfig,report['jobs'],destination,{'parent_run':store.run_id,'sources_hash':canonical_hash(sources)})
                        substore.close();write_json(destination/'sources.json',sources)
                        registry_path=store.run_dir/'measurements/registry.json'
                        registry=json.loads(registry_path.read_text()) if registry_path.exists() else {}
                        registry[args.stage]={'relative_path':relative,'source_hash':canonical_hash(sources)}
                        write_json(registry_path,registry)
                        result['subrun']=store.run_id+'/'+relative
                        result['excluded_sources']=[{'source_uid':r.get('review_uid',r.get('proposal_uid')),'reasons':r.get('eligibility',{}).get('reasons',[])}
                            for r in json.loads((store.run_dir/'inputs.json').read_text())['proposals' if args.stage=='P05' else 'reviews'] if not r.get('eligibility',{}).get('eligible',True)]
                elif command=='prepare':result=do_prepare(store,args.analysis,args.task,args.encoder,config=config)
                elif command=='analyze':result=do_analyze(config,store.run_id,args.analysis,args.task,args.encoder)
                elif command=='synthesize':result=do_synthesize(config,store.run_id,args.analysis)
                elif command=='figures':
                    from .figures import build
                    directory=result_path(config,store.run_id,args.analysis)
                    result=build(directory/'synthesis',directory/'figures')
            finally:store.close()
        print(json.dumps(result,indent=2,default=str,allow_nan=False));return 0
    except (ValueError,OSError,KeyError,RuntimeError,ImportError) as exc:
        print(json.dumps({'error':str(exc),'command':args.command}));return 2

if __name__=='__main__':raise SystemExit(main())
