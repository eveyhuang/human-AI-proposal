"""Shared thin-notebook execution, with explicit read-only and fixture modes."""
import json
import os
import sys
from pathlib import Path
from .config import load_config
from .contracts import write_json
from .paths import find_project_root

STAGES=('proposals','reviews','measurement','prepare_proposals','prepare_reviews','facets_proposals','facets_reviews','synthesis','figures')

def load_context(config_path='configs/ncems/defaults_v1.yaml',run_id=None,analysis_version=None,*,execute_local=False):
    config=load_config(config_path)
    context={'config':config,'run_id':run_id,'analysis_version':analysis_version or config['analysis_version'],
             'execute_local':execute_local,'fixture_only':False}
    fixture_root=os.environ.get('NCEMS_FIXTURE_ROOT')
    if fixture_root:
        directory=Path(fixture_root).resolve()
        if not (directory/'TEST_ONLY_FIXTURE').is_file():raise ValueError('Fixture output requires an explicit test-only marker')
        context.update(fixture_only=True,fixture_root=directory,execute_local=True,run_id='TEST_ONLY',analysis_version='TEST_ONLY')
    return context

def _fixture_data(context):
    root=Path(context['config']['project_root'])
    tests=str(root/'tests/ncems')
    if tests not in sys.path:sys.path.insert(0,tests)
    from fixtures.synthetic import fixture_bundle,FixtureEncoder
    return fixture_bundle(),FixtureEncoder

def _fixture_stage(context,stage):
    data,Encoder=_fixture_data(context);directory=context['fixture_root'];config=context['config']
    if stage in ('proposals','reviews'):
        from .generation import plan
        # Complete-size source/assignment fixture exercises the actual planner.
        from runtime_fixtures import config as test_config,bundle
        report=plan(test_config(),bundle())
        count=report['counts']['proposal' if stage=='proposals' else 'review']
        result={'fixture_only':True,'stage':stage,'planned':count,'blocked':len(report['blocked'])}
    elif stage=='measurement':
        from .measurement import plan_jobs
        cfg=dict(config,run_id='TEST_ONLY')
        result={'fixture_only':True,'stage':stage,'P05_jobs':len(plan_jobs(cfg,'P05',data['sources']['P05'])['jobs']),
                'P10_jobs':len(plan_jobs(cfg,'P10',data['sources']['P10'])['jobs']),
                'accepted_proposals':len(data['proposal_measurements']),'accepted_reviews':len(data['review_measurements'])}
    elif stage.startswith('prepare_'):
        from . import prepare
        task=stage.removeprefix('prepare_');result={'fixture_only':True,'stage':stage,'encoders':{}}
        measurements=data['proposal_measurements' if task=='proposals' else 'review_measurements']
        for name in ('biolinkbert','specter2'):
            report=getattr(prepare,task)(measurements,Encoder(name),directory/'cache'/name,output_dir=directory/'prepared'/name/task)
            result['encoders'][name]={'embeddings':len(report['embeddings']),'blocked':len(report['blocked'])}
    elif stage.startswith('facets_'):
        from .facets import compute
        task=stage.removeprefix('facets_');result={'fixture_only':True,'stage':stage,'encoders':{}}
        for name in ('biolinkbert','specter2'):
            path=directory/'prepared'/name/task/'embeddings.json'
            report=compute(json.loads(path.read_text()),config=config)
            write_json(directory/'analysis'/name/(task+'.json'),report)
            result['encoders'][name]={'metrics':len(report['metric_rows']),'supported':sum(r.get('effect') is not None for r in report['metric_rows'])}
    elif stage=='synthesis':
        from .synthesis import build
        reports=[json.loads((directory/'analysis'/name/(task+'.json')).read_text()) for name in ('biolinkbert','specter2') for task in ('proposals','reviews')]
        report=build(reports,directory/'synthesis',metadata={'dataset':'NCEMS','fixture_only':True,'run_id':'TEST_ONLY'})
        result={'fixture_only':True,'stage':stage,'metrics':len(report['metric_rows']),'path':str(directory/'synthesis')}
    else:
        from .figures import build
        report=build(directory/'synthesis',directory/'figures')
        result={'fixture_only':True,'stage':stage,'figures':len(report['artifacts']),'path':str(directory/'figures')}
    write_json(directory/'stage_reports'/(stage+'.json'),result)
    return result

def run_stage(context,stage):
    """Run inspection or explicitly enabled local work; provider dispatch is never here."""
    if stage not in STAGES:raise ValueError('Unknown notebook stage')
    if context['fixture_only']:return _fixture_stage(context,stage)
    config=context['config'];run=context['run_id'];analysis=context['analysis_version']
    from .cli import _preflight,_bundle,_run_path,do_prepare,do_analyze,do_synthesize,result_path,analysis_config
    if stage in ('proposals','reviews','measurement'):
        bundle=_bundle(config)
        report=_preflight(config,bundle)
        report['stage']=stage
        report['dispatch']='Use explicit python -m NCEMS CLI commands with --live; notebooks never submit requests.'
        if stage in ('proposals','reviews'):
            from .generation import plan
            task='proposal' if stage=='proposals' else 'review'
            schedule=plan(config,bundle)
            report['prompt_previews']=[]
            seen=set()
            for job in schedule['jobs']:
                if job['task']!=task or job['condition'] in seen:continue
                seen.add(job['condition']);request=job['request']
                report['prompt_previews'].append({'condition':job['condition'],'prompt_id':request.get('prompt_id'),
                    'input_hash':request.get('input_hash'),'preview':request.get('prompt','')[:600],
                    'blocked_reason':job.get('blocked_reason')})
            if task=='review':report['panel_sizes']=[{k:p[k] for k in ('proposal_uid','R_i_text','R_i_score')} for p in bundle['review_panels']]
        elif run:
            from .runtime import open_run
            from .cli import measurement_sources,collected_measurements
            from .measurement import plan_jobs
            store=open_run(_run_path(config,run))
            try:
                sources=measurement_sources(store);report['measurement_stages']={}
                measured_config=analysis_config(store.manifest['config'],run,analysis)
                from .recovery_sources import measurements as analysis_measurements
                for code in ('P05','P10'):
                    measurement_error=None
                    try:
                        measured=analysis_measurements(store,code,measured_config)
                    except ValueError as exc:
                        measured=[];measurement_error=str(exc)
                    if code=='P05' and measured:sources[code]=measured
                    scheduled=plan_jobs(store.manifest['config'],code,sources[code])
                    details={'unique_sources':len(sources[code]),'planned':len(scheduled['jobs']),'blocked':scheduled['blocked']}
                    if scheduled['jobs']:
                        request=scheduled['jobs'][0]['request']
                        details['prompt_preview']={'input_hash':request.get('input_hash'),'preview':request.get('prompt','')[:600]}
                    if measurement_error:details['returned_status']=measurement_error
                    else:
                        details['accepted']=sum(m['measurement_status']=='accepted_unverified' for m in measured)
                        details['unavailable']=sum(m['measurement_status']=='unavailable' for m in measured)
                    report['measurement_stages'][code]=details
            finally:store.close()
        else:
            report['measurement_status']='Set RUN_ID to inspect the exact deduplicated P05/P10 schedule and returned availability.'
        return report
    if not run:
        return {'stage':stage,'status':'pending','reason':'Set RUN_ID to an explicitly frozen NCEMS run; no latest-file fallback.'}
    from .runtime import open_run
    store=open_run(_run_path(config,run))
    try:
        config=store.manifest['config']
        if not context['execute_local']:
            return {'stage':stage,'status':'inspection','run':run,'analysis':analysis,
                    'instruction':'Set EXECUTE_LOCAL=True to prepare/analyze existing local measurements. No provider calls or weight downloads are permitted.'}
        config=analysis_config(config,run,analysis)
        if stage.startswith('prepare_'):
            return {name:do_prepare(store,analysis,stage.removeprefix('prepare_'),name,config=config) for name in ('biolinkbert','specter2')}
        if stage.startswith('facets_'):return do_analyze(config,run,analysis,stage.removeprefix('facets_'),'all')
        if stage=='synthesis':
            report=do_synthesize(config,run,analysis)
            return {'stage':stage,'metric_rows':len(report['metric_rows']),'path':str(result_path(config,run,analysis)/'synthesis')}
        from .figures import build
        return build(result_path(config,run,analysis)/'synthesis',result_path(config,run,analysis)/'figures')
    finally:store.close()
