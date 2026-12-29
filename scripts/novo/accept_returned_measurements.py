"""Accept all saved P05/P10 responses and repair JSON locally, without API calls."""
from pathlib import Path
import collections
import datetime
import fcntl
import json
import sys

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from NOVO.artifacts import atomic_json,read_json,file_digest
from NOVO.measurement_acceptance import accept_response,POLICY,VERSION

BASE=ROOT/'data/NOVO-data/prepared/gemini_all_calls_20261120_v1'
OUT=BASE/'accept_all_20261122_v3'


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'coordinator.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    totals=collections.defaultdict(collections.Counter);repairs=[];issues=[];seen=collections.defaultdict(set)
    for entry in read_json(BASE/'launch_manifest_q3.json')['calls']:
        trial=Path(entry['generation']['run_dir']).parent;rows=[]
        for prior in read_json(trial/'tables/measurement_index_v2.json')['records']:
            stage=prior['stage'];rid=prior['record_id'];totals[stage]['records']+=1
            if rid in seen[stage]:raise ValueError('Duplicate source: '+rid)
            seen[stage].add(rid)
            row={k:prior[k] for k in ('stage','record_id','job_id','call_id','source_run','original_status')}
            if not prior.get('artifact_path'):
                row.update(status='no_returned_response',accepted_for_analysis=False)
                totals[stage]['no_response']+=1;rows.append(row);continue
            old=read_json(prior['artifact_path'],prior['artifact_sha256']);provenance=old['provenance']
            request=read_json(provenance['request_path'],provenance['request_sha256'])
            response=read_json(provenance['response_path'],provenance['response_sha256'])
            result=accept_response(request,response)
            result['verification']['previous_validation_diagnostics']=old.get('record',{}).get('verification',{'error':old.get('error')})
            artifact={'acceptance_policy':POLICY,'acceptance_version':VERSION,'record_id':rid,'stage':stage,
                'provenance':{**provenance,'operation':'accept_all_returned_and_local_json_repair','paid_retry':False,
                              'prior_registry_artifact':prior['artifact_path'],'prior_registry_artifact_sha256':prior['artifact_sha256']},
                'record':result}
            path=trial/'measurements/accept_all_v3'/stage/(prior['job_id']+'.json')
            atomic_json(path,artifact,overwrite=True)
            row.update(status='accepted_unverified',accepted_for_analysis=True,
                artifact_path=str(path),artifact_sha256=file_digest(path),
                representation_availability=result['representation_availability'])
            totals[stage]['accepted_unverified']+=1
            a=result['json_repair'];v=result['verification']
            if a.get('syntax_repaired'):
                totals[stage]['json_syntax_repaired']+=1
                repairs.append({'stage':stage,'record_id':rid,'artifact_path':str(path),'repair':a})
            if a.get('duplicate_keys_preserved'):totals[stage]['duplicate_key_records_preserved']+=1
            if a.get('unresolved_parse_error') or a.get('protected_text_preserved') is False:
                issues.append({'record_id':rid,'stage':stage,'repair':a})
            if result['schema_adaptations']:totals[stage]['schema_adapted_records']+=1
            if stage.endswith('p05'):
                totals[stage]['abstracts_available']+=int(bool(result['analysis_views']['abstract']))
                totals[stage]['records_with_component_text']+=int(any(result['analysis_views']['components'].values()))
                for key,text in result['analysis_views']['components'].items():
                    if text:totals[stage]['text_'+key]+=1
            else:totals[stage]['records_with_scientific_review_text']+=int(bool(result['analysis_views']['whole']))
            if not v.get('structural_valid') or v.get('abstract_errors') or v.get('mapping_errors'):
                totals[stage]['records_with_validation_warnings']+=1
            rows.append(row)
        atomic_json(trial/'tables/measurement_index_v3.json',{'acceptance_policy':POLICY,'acceptance_version':VERSION,'records':rows},overwrite=True)
        print(json.dumps({'accepted_call':entry['call_id']}),flush=True)
    summary={'updated_at':datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        'policy':POLICY,'acceptance_version':VERSION,'stages':totals,'json_repair_issues':issues,
        'total_accepted':sum(x['accepted_unverified'] for x in totals.values()),
        'total_json_syntax_repaired':len(repairs),'new_api_requests':0,'duplicate_source_ids':0,
        'raw_responses_and_original_ledgers_modified':False}
    atomic_json(OUT/'status.json',summary,overwrite=True)
    atomic_json(OUT/'json_repairs.json',repairs,overwrite=True)
    print(json.dumps(summary,indent=2))
    lock.close()


if __name__=='__main__':main()
