"""Recover saved proposal metadata failures without new model requests."""
import sqlite3
from NOVO.artifacts import atomic_json,read_json,digest,file_digest
from NOVO.runner import validate_transport
from NOVO.generation_json import repair_proposal_json
from .generation import validate_response

ERRORS={'Memory requires the first eight words of the first scientific section','Unregistered cited source ID'}

def recover_metadata(store,*,apply=False):
    candidates=[]
    with store.coordinator_lock():
        for job in store.jobs('failed_terminal'):
            if job['task']!='proposal' or job['last_error'] not in ERRORS:continue
            rows=store.connection.execute('SELECT attempt_id FROM attempts WHERE job_id=? ORDER BY number',(job['job_id'],)).fetchall()
            if len(rows)!=1:raise ValueError('Recovery requires exactly one preserved attempt')
            attempt=store.get_attempt(rows[0]['attempt_id'])
            if not attempt['response_path']:raise ValueError('No saved response to recover')
            request=read_json(store.run_dir/attempt['request_path'],attempt['request_file_hash'])
            response=read_json(store.run_dir/attempt['response_path'],attempt['response_file_hash'])
            validate_transport(request,response)
            parsed=validate_response(request,response)
            original,_=repair_proposal_json(response['raw_response'])
            for key in ('title','sections','completion_flags','resource_assumptions','cited_source_ids'):
                if original[key]!=parsed[key]:raise ValueError('Recovery changed original proposal content: '+key)
            if original['memory_summary']['text']!=parsed['memory_summary']['text']:
                raise ValueError('Recovery changed memory narrative')
            proof={'version':'ncems_metadata_repair_v1','job_id':job['job_id'],'attempt_id':attempt['attempt_id'],
                   'original_failure':job['last_error'],'request_hash':attempt['request_file_hash'],
                   'response_hash':attempt['response_file_hash'],'repairs':parsed.get('metadata_repairs'),
                   'scientific_content_hash':digest({k:original[k] for k in ('title','sections','completion_flags','resource_assumptions','cited_source_ids')}),
                   'new_provider_requests':0,'validator_hash':file_digest(__import__('pathlib').Path(__file__).with_name('generation.py'))}
            if not proof['repairs']:raise ValueError('Expected an explicit metadata repair record')
            candidates.append((attempt,response,parsed,proof))
        report={'apply':apply,'recoverable':len(candidates),'new_provider_requests':0,'records':[x[3] for x in candidates]}
        if apply and candidates:
            recovery_id=digest(report)[:20]
            directory=store.run_dir/'recovery'/('metadata_'+recovery_id)
            directory.mkdir(parents=True,exist_ok=True)
            backup=directory/'runtime_before.sqlite'
            if not backup.exists():
                with sqlite3.connect(backup) as destination:store.connection.backup(destination)
            atomic_json(directory/'repair_manifest.json',report)
            for attempt,response,parsed,proof in candidates:
                atomic_json(store.attempt_path(attempt['job_id'],attempt['attempt_id'])/'metadata_recovery_v1.json',proof)
                store.succeed(attempt['attempt_id'],parsed,response)
                with store.connection:
                    store.event('saved_response_metadata_recovered',attempt['job_id'],attempt['attempt_id'],**{'original_failure':proof['original_failure'],'policy':proof['version'],'new_provider_requests':0})
            store.refresh_ready()
            store.selected_outputs()  # Recheck original request/response and parsed hashes.
            report['manifest_path']=str(directory/'repair_manifest.json')
        report['counts']=store.status()['counts']
        return report
