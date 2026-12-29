"""Verify saved sequential proposal requests against their actual predecessors."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from NCEMS.runtime import open_run,verify_frozen_artifacts
from NCEMS.generation import build_request,validate_response
from NOVO.artifacts import read_json,digest,atomic_json
from NOVO.runner import validate_transport


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);a=p.parse_args()
    store=open_run(ROOT/'data/NCEMS-data/generated'/a.run)
    try:
        verify_frozen_artifacts(store);jobs=sorted(store.jobs(),key=lambda j:j['slot_index'])
        if len(jobs)!=23 or [j['slot_index'] for j in jobs]!=list(range(1,24)):
            raise ValueError('Expected one complete 23-slot chain')
        if any(j['status']!='succeeded' or j['condition']!='G-sequential-different' or j['execution_route']!='standard' for j in jobs):
            raise ValueError('Every slot must have succeeded through standard sequential execution')
        outputs=store.selected_outputs();checks=[]
        previous_received=None
        for job in jobs:
            attempt=store.get_attempt(job['selected_attempt'])
            request=read_json(store.run_dir/attempt['request_path'],attempt['request_file_hash'])
            response=read_json(store.run_dir/attempt['response_path'],attempt['response_file_hash'])
            validate_transport(request,response)
            rebuilt=build_request(job,{uid:outputs[uid] for uid in job['dependencies']})
            for key in ('prompt','input_hash','settings','model'):
                if rebuilt[key]!=request[key]:raise ValueError('Predecessor request reconstruction mismatch: '+key)
            if digest(validate_response(request,response))!=digest(outputs[job['job_id']]):
                raise ValueError('Selected output no longer matches its preserved response')
            expected_history=min(job['slot_index']-1,20)
            if len(request.get('history_hashes',[]))!=expected_history:
                raise ValueError('Unexpected predecessor-memory size')
            if previous_received and attempt['dispatched_at']<previous_received:
                raise ValueError('A dependent proposal was dispatched before its predecessor returned')
            previous_received=attempt['received_at']
            checks.append({'slot_index':job['slot_index'],'job_id':job['job_id'],'attempt_id':attempt['attempt_id'],
                'provider_request_id':response.get('request_id'),'returned_model':response.get('returned_model'),
                'prompt_id':request.get('prompt_id'),'history_size':expected_history,
                'request_sha256':attempt['request_file_hash'],'response_sha256':attempt['response_file_hash'],
                'selected_output_hash':digest(outputs[job['job_id']])})
        status=store.status()
        if status['attempts']!=23:raise ValueError('Expected exactly one request per recovery slot')
        report={'run_id':a.run,'status':'verified_complete','accepted':23,'attempts':23,
            'scientific_prompts_rebuilt_from_actual_predecessors':True,'original_responses_preserved':True,
            'max_history_proposals':20,'scientific_quality_audit':'not_performed','checks':checks}
        atomic_json(store.run_dir/'sequential_verification.json',report)
        print(json.dumps({k:v for k,v in report.items() if k!='checks'},indent=2))
    finally:store.close()


if __name__=='__main__':main()
