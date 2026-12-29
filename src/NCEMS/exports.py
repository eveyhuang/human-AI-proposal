"""Derived exports preserve scheduled failures and original selected responses."""
from NOVO.artifacts import atomic_json,digest

def selected_records(store):
    """Read selected immutable artifacts without creating derived exports."""
    records=[]
    selected=store.selected_outputs()
    for job in store.jobs():
        if job['job_id'] not in selected:continue
        output=selected[job['job_id']]
        record={k:job.get(k) for k in ('job_id','task','call_id','condition','model','target_id','slot_index','replicate_id')}
        record.update(dataset='NCEMS',origin='ai',sample_uid=job['job_id'],source_uid=job['job_id'],source_hash=digest(output),output=output,result=output)
        if job['task']=='proposal':record.update(proposal_uid=job['job_id'],source_sections=output['sections'],admissible_dossier={'title':output['title'],'sections':output['sections']})
        elif job['task']=='review':
            from .ingest import build_review_sections
            record.update(review_uid=job['job_id'],proposal_uid=job['target_id'],criterion_scores=output['criterion_scores'],overall_score=output['overall_score'],assessment_text=output['assessment_text'])
            record['evaluation_focus']=output.get('evaluation_focus')
            record['review_history_policy']=job['request'].get('review_history_policy')
            record['chain_id']=job.get('chain_id')
            record['review_sections']=build_review_sections(record)
        records.append(record)
    return records


def export_run(store):
    result=store.export(store.run_dir/'tables')
    atomic_json(store.run_dir/'tables'/'selected_records.json',selected_records(store),overwrite=True)
    return {**result,'selected_records':str(store.run_dir/'tables'/'selected_records.json')}
