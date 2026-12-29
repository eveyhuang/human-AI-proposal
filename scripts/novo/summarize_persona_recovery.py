"""Refresh the auditable recovery summary from durable ledgers; no API calls."""
from collections import Counter
import time
import repair_persona_failures as recovery


def summarize():
    dest=recovery.DEST;plan=recovery.read_json(dest/'repair_plan.json')
    cohort=recovery.read_json(recovery.cohort.DEST/'launch_manifest.json')
    rows={};base=Counter();extra=Counter();requests=Counter();measurement=Counter();pending=Counter();lineage=[]
    for entry in cohort['calls']:
        store=recovery.open_run(entry['generation_run'])
        try:
            counts=store.status()['counts'];base.update(counts)
            rows[entry['call_id']]={'call_id':entry['call_id'],'original_generation':counts,'replacement_generation':{},'recovery_p05':{}}
        finally:store.close()
        receipt=recovery.read_json(recovery.cohort.DEST/entry['call_id']/'p05_run.json')
        if not receipt.get('empty'):
            store=recovery.open_run(receipt['run_dir'])
            try:measurement.update(store.status()['counts'])
            finally:store.close()
    for entry in plan['replacement_runs']:
        store=recovery.open_run(entry['run_dir'])
        try:
            counts=store.status()['counts'];extra.update(counts)
            rows[entry['call_id']]['replacement_generation']=counts
            for job in store.jobs():
                lineage.append({k:job.get(k) for k in ('job_id','replacement_for_job_id','original_attempt_id','call_id','slot_index','persona_id','status','last_error','selected_attempt')})
            for created in store.run_dir.glob('batches/*/created.json'):
                if recovery.read_json(created).get('name'):requests['generation']+=len(recovery.read_json(created.parent/'intent.json')['entries'])
        finally:store.close()
    p05_path=dest/'p05_runs.json';new_p05=Counter();representations=Counter()
    if p05_path.exists():
        for entry in recovery.read_json(p05_path):
            store=recovery.open_run(entry['run_dir'])
            try:
                counts=store.status()['counts'];new_p05.update(counts)
                rows[entry['call_id']]['recovery_p05']=counts
                for created in store.run_dir.glob('batches/*/created.json'):
                    if recovery.read_json(created).get('name'):requests['p05']+=len(recovery.read_json(created.parent/'intent.json')['entries'])
                for result in store.selected_outputs().values():
                    avail=result.get('representation_availability',{})
                    representations['with_abstract']+=bool(avail.get('abstract'))
                    representations['with_components']+=bool(avail.get('component_texts'))
            finally:store.close()
    active={'ready','running','planned','retry_wait','needs_reconciliation'}
    generation_done=not any(extra[k] for k in active)
    expected_p05=len(plan['local'])+extra['succeeded']
    p05_done=p05_path.exists() and sum(new_p05.values())==expected_p05 and not any(new_p05[k] for k in active)
    status='complete_with_recorded_failures' if generation_done and p05_done else 'running'
    for cid,row in rows.items():
        row['accepted_proposals']=row['original_generation'].get('succeeded',0)+row['replacement_generation'].get('succeeded',0)
        row['unresolved_generation_slots']=sum(row['original_generation'].values())-row['accepted_proposals']
    report={'version':recovery.VERSION,'status':status,'updated_unix':time.time(),
            'initial_failed_slots':22,'locally_recovered':len(plan['local']),
            'replacement_generation_counts':dict(extra),'refusals_retained':len(plan['unresolved']),
            'accepted_proposals_total':base['succeeded']+extra['succeeded'],
            'unresolved_generation_slots':2034-base['succeeded']-extra['succeeded'],
            'original_p05_counts':dict(measurement),'recovery_p05_counts':dict(new_p05),
            'p05_accepted_total':measurement['succeeded']+new_p05['succeeded'],
            'recovery_representation_availability':dict(representations),
            'new_api_requests_confirmed':dict(requests),'expected_recovery_p05':expected_p05,
            'scientific_validation':'P05 accept_all_returned_v1 is provisional acceptance, not scientific validation.',
            'calls':list(rows.values()),'replacement_lineage':lineage}
    recovery.atomic_json(dest/'recovery_status.json',report,overwrite=True)
    return report


def publish_tables():
    """Publish derived combined tables only after recovery batches are terminal."""
    import shutil
    from pathlib import Path
    report=summarize()
    if report['status']!='complete_with_recorded_failures':
        raise ValueError('Recovery is still running; do not publish partial combined tables')
    plan=recovery.read_json(recovery.DEST/'repair_plan.json')
    cohort=recovery.read_json(recovery.cohort.DEST/'launch_manifest.json')
    original={entry['call_id']:entry for entry in cohort['calls']}
    replacement={entry['call_id']:entry for entry in plan['replacement_runs']}
    measurements={entry['call_id']:entry for entry in recovery.read_json(recovery.DEST/'p05_runs.json')}
    receipts=[]
    for cid in sorted(measurements):
        run=original[cid]['generation_run'];records=recovery.records_for(run)
        if cid in replacement:records+=recovery.records_for(replacement[cid]['run_dir'])
        if len({r['slot_index'] for r in records})!=len(records):raise ValueError('Duplicate proposal slot')
        tables=Path(run).parent/'tables'
        for name in ('proposals.json','p05_records.json'):
            source=tables/name;backup=recovery.DEST/'table_backups'/cid/name
            backup.parent.mkdir(parents=True,exist_ok=True)
            if source.exists() and not backup.exists():shutil.copy2(source,backup)
        p05=recovery.read_json(tables/'p05_records.json')
        store=recovery.open_run(measurements[cid]['run_dir'])
        try:
            extra=store.selected_outputs()
            for key,value in extra.items():
                if key in p05 and p05[key]!=value:raise ValueError('Existing P05 result conflicts')
            p05.update(extra)
            links=[{'p05_job_id':j['job_id'],'proposal_record_id':j['target_id'],'status':j['status'],
                    'measurement_run':str(store.run_dir)} for j in store.jobs()]
        finally:store.close()
        recovery.atomic_json(tables/'proposals.json',sorted(records,key=lambda r:r['slot_index']),overwrite=True)
        recovery.atomic_json(tables/'p05_records.json',p05,overwrite=True)
        receipt={'call_id':cid,'accepted_proposals':len(records),'p05_selected_results':len(p05),
                 'original_generation_run':run,'replacement_generation_run':replacement.get(cid,{}).get('run_dir'),
                 'recovery_p05_links':links,'proposals_sha256':recovery.file_digest(tables/'proposals.json'),
                 'p05_sha256':recovery.file_digest(tables/'p05_records.json')}
        recovery.atomic_json(tables/'persona_recovery.json',receipt,overwrite=True);receipts.append(receipt)
    recovery.atomic_json(recovery.DEST/'published_tables.json',receipts,overwrite=True)
    return {'updated_calls':len(receipts),'accepted_proposals_total':report['accepted_proposals_total'],
            'p05_accepted_total':report['p05_accepted_total']}


if __name__=='__main__':
    import json,sys
    if '--publish' in sys.argv:
        print(json.dumps(publish_tables(),indent=2));raise SystemExit
    print(json.dumps({k:v for k,v in summarize().items() if k not in {'calls','replacement_lineage'}},indent=2))
