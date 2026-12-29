"""Explicitly recover the Gemini proposal chain after the confirmed HTTP 400.

Preserves the original run and failed attempt. The recovery has 23 new standard
requests, the same scientific prompts/settings, and its own durable ledger.
"""
import argparse,copy,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from NCEMS.runtime import open_run,freeze,run_standard,verify_frozen_artifacts
from NCEMS.generation import plan
from NCEMS.exports import export_run
from NOVO.artifacts import atomic_json,file_digest,digest
from run_generation import load_credentials


def prepare(parent_id,run_id):
    directory=ROOT/'data/NCEMS-data/generated'/run_id
    if (directory/'run_manifest.json').exists():return open_run(directory)
    parent=open_run(ROOT/'data/NCEMS-data/generated'/parent_id)
    try:
        original=[j for j in parent.jobs() if j['model']=='gemini-4-carbon' and j['condition']=='G-sequential-different']
        original.sort(key=lambda j:j['slot_index'])
        if len(original)!=23 or any(j['status']=='succeeded' for j in original):
            raise ValueError('This recovery requires the original wholly unavailable 23-slot Gemini chain')
        if original[0]['status']!='failed_terminal' or 'status=400' not in (original[0].get('last_error') or ''):
            raise ValueError('Confirmed initial HTTP 400 required; unknown outcomes cannot be retried here')
        config=copy.deepcopy(parent.manifest['config']);config['run_id']=run_id;config.pop('config_hash',None)
        config['phase']='authorized_transport_recovery'
        config['runtime']['budget_policy']={'max_jobs':23,'max_submissions':23,'token_budget':10000000,'wall_time_seconds':43200}
        config['runtime']['budget_note']='Explicit November 24 user authorization: recover only the 23 Gemini sequential proposal slots after the confirmed API-format rejection; one attempt per new slot, no fallback or automatic refill.'
        config['recovery_scope']={'parent_run':parent_id,'model':'gemini-4-carbon','condition':'G-sequential-different',
            'reason':'confirmed_seed_HTTP_400_after_unsupported_response_mime_type_field',
            'transport_fix':'Interactions response_format type=text mime_type=application/json',
            'original_attempt_preserved':True,'authorized_by':'user: pause remaining analysis and get sequential proposals from Gemini first'}
        bundle=json.loads((parent.run_dir/'inputs.json').read_text())
        jobs=[j for j in plan(config,bundle)['jobs'] if j['model']=='gemini-4-carbon' and j['condition']=='G-sequential-different']
        if len(jobs)!=23 or any(j.get('blocked_reason') for j in jobs):raise ValueError('Recovery chain must have exactly 23 schedulable slots')
        mapping=[]
        for old,new in zip(original,jobs):
            if old['request']['prompt']!=new['request']['prompt'] or old['request']['settings']!=new['request']['settings']:
                raise ValueError('Recovery unexpectedly changes a scientific prompt or generation settings')
            mapping.append({'slot_index':new['slot_index'],'original_job_id':old['job_id'],'recovery_job_id':new['job_id'],
                            'original_status':old['status'],'template_request_hash':digest(new['request'])})
        config_path=ROOT/'configs/ncems'/f'{run_id}.json';atomic_json(config_path,config)
        store=freeze(config,bundle,run_dir=directory,jobs=jobs)
        atomic_json(directory/'recovery_provenance.json',{'parent_run':parent_id,
            'parent_manifest_sha256':file_digest(parent.run_dir/'run_manifest.json'),'slots':mapping,
            'provider_adapter_sha256':file_digest(ROOT/'src/NOVO/provider_adapters/google.py')})
        return store
    finally:parent.close()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--parent-run',required=True);p.add_argument('--run',required=True);p.add_argument('--live',action='store_true');args=p.parse_args()
    store=prepare(args.parent_run,args.run)
    try:
        verify_frozen_artifacts(store)
        if not args.live:
            print(json.dumps({'run':args.run,'scheduled':len(store.jobs()),'counts':store.status()['counts'],'dispatch':'not requested'}));return
        load_credentials()
        while True:
            status=store.status()
            if status['all_jobs_resolved'] or any(status['counts'].get(k) for k in ('failed_terminal','needs_reconciliation')):break
            run_standard(store,max_jobs=1,live=True,condition='G-sequential-different')
            export_run(store);status=store.status()
            progress={'run':args.run,'counts':status['counts'],'attempts':status['attempts'],
                      'complete':status['complete'],'usage':status['usage']}
            atomic_json(store.run_dir/'generation_progress.json',progress,overwrite=True)
            print(json.dumps(progress),flush=True)
        export_run(store)
        if not store.status()['complete']:raise RuntimeError('Gemini recovery requires inspection; no blind retry issued')
    finally:store.close()


if __name__=='__main__':main()
