"""Compose explicit recovery sources without duplicating original scheduled slots."""
import json
from .paths import version_path
from .runtime import open_run
from NOVO.artifacts import file_digest


def fingerprints(config):
    result={}
    for run in config.get('analysis',{}).get('recovery_runs',[]):
        path=version_path(config['generated_root'],run)
        result[run]={name:file_digest(path/name) for name in
            ('run_manifest.json','recovery_provenance.json','measurements/registry.json','tables/selected_records.json')}
    return result


def replacements(store,config):
    original={j['job_id']:j for j in store.jobs()};result={};used=set()
    keys=('task','model','condition','replicate_id','slot_index','target_id')
    for run in config.get('analysis',{}).get('recovery_runs',[]):
        recovered=open_run(version_path(config['generated_root'],run))
        try:
            provenance=json.loads((recovered.run_dir/'recovery_provenance.json').read_text())
            if provenance['parent_run']!=store.run_id:raise ValueError('Recovery belongs to another parent run')
            if provenance['parent_manifest_sha256']!=file_digest(store.run_dir/'run_manifest.json'):
                raise ValueError('Recovery parent manifest changed')
            jobs={j['job_id']:j for j in recovered.jobs()}
            selected=recovered.selected_outputs()
            if not recovered.status()['complete']:raise ValueError('Recovery run is incomplete')
            for mapping in provenance['slots']:
                old,new=mapping['original_job_id'],mapping['recovery_job_id']
                if old in result or new in used:raise ValueError('Duplicate logical recovery slot')
                if old not in original or new not in jobs or new not in selected:raise ValueError('Recovery mapping has unknown source IDs')
                if original[old]['status']=='succeeded':raise ValueError('Cannot replace an already successful original generation')
                if any(original[old].get(k)!=jobs[new].get(k) for k in keys):raise ValueError('Recovery changes logical condition/model/slot identity')
                result[old]={**jobs[new],'original_slot_job_id':old,'original_slot_status':original[old]['status'],'recovery_run':run}
                used.add(new)
            if used.intersection(jobs)!=set(jobs):raise ValueError('Recovery mapping does not cover its complete schedule')
        finally:recovered.close()
    return result


def scheduled_jobs(store,config):
    selected=replacements(store,config)
    return [selected.get(j['job_id'],j) for j in store.jobs()]


def measurements(store,stage,config):
    from .cli import collected_measurements
    rows=collected_measurements(store,stage)
    if stage!='P05':return rows
    mapping=replacements(store,config)
    by_new={j['job_id']:j for j in mapping.values()}
    for run in config.get('analysis',{}).get('recovery_runs',[]):
        recovered=open_run(version_path(config['generated_root'],run))
        try:extra=collected_measurements(recovered,stage)
        finally:recovered.close()
        expected={uid for uid,j in by_new.items() if j['recovery_run']==run}
        if {r['source_uid'] for r in extra}!=expected:raise ValueError('Recovery extraction IDs differ from the recovered schedule')
        for row in extra:
            row.update(original_slot_job_id=by_new[row['source_uid']]['original_slot_job_id'],generation_run_id=run)
        rows.extend(extra)
    if len({r['source_uid'] for r in rows})!=len(rows):raise ValueError('Duplicate measurement source in composed analysis')
    return rows
