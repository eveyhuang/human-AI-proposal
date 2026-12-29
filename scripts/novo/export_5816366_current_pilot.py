"""Explicit current-panel export: revised Gemini + OpenAI/Opus review rerun.

Historical Fable and prompt-v1 outputs remain archived and are not pooled here.
"""
from pathlib import Path
from collections import Counter
import json
from NOVO.cli import open_run
from NOVO.generation_exports import build_analysis_records
from NOVO.artifacts import read_json
from NOVO.measurement_jobs import planning_report
from NOVO.config import load_config

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'data/NOVO-data/generated/exports/pilot_5816366_current'
RESULTS=ROOT/'results-NOVO/pilot_5816366_current'
SOURCES={'novo_5816366_nonpersona_smoke_v3':{'gemini-4-carbon'},
         'novo_5816366_openai_opus_reviews_v4':{'gpt-6.2-astra','claude-opus-5-5'}}

def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
def main():
    records=[];statuses={};attempts=[]
    for run,models in SOURCES.items():
        s=open_run(run);export=s.export();status=s.status()
        statuses[run]={k:status[k] for k in ('counts','attempts','usage')}
        for line in Path(export['generation_records']).read_text().splitlines():
            r=json.loads(line)
            if r['model'] not in models: continue
            request=read_json(s.run_dir/r['request_path'])
            r.update(prompt_version=request['prompt_version'],template_hash=request['template_hash'])
            assert r['prompt_version']=='v2'
            if r['task']=='proposal' and r['condition']=='G-sequential-different':
                assert len(request.get('history_hashes',[]))==r['slot_index']-1
            records.append(r)
        for row in s.connection.execute("SELECT a.status,a.error_class,a.error_message,json_extract(j.spec_json,'$.model') model,json_extract(j.spec_json,'$.condition') condition,json_extract(j.spec_json,'$.slot_index') slot_index FROM attempts a JOIN jobs j USING(job_id)"):
            if row['model'] in models: attempts.append({'run_id':run,**dict(row)})
        s.close()
    source=ROOT/'data/NOVO-data/prepared/pilot_5816366_prompt_revision/pilot_manifest.json'
    bundle=json.loads(source.read_text());result=build_analysis_records(records,bundle['proposals'])
    for key,rows in result.items():
        write(OUT/'tables'/f'{key}.json',rows)
        if key in ('proposals','reviews'):
            (OUT/'tables'/f'{key}.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows))
    human_inputs=[{'record_id':p['proposal_uid'],'call_id':p['call_id'],'sections':p['admissible_dossier']['sections']} for p in bundle['proposals']]
    write(OUT/'tables/human_proposal_component_inputs.json',human_inputs)
    write(OUT/'tables/accepted_generation_records.json',records)
    counts=Counter((r['model'],r['condition']) for r in records)
    panel=[]
    for model in ['gpt-6.2-astra','gemini-4-carbon','claude-opus-5-5']:
        for condition in ['G-independent','G-sequential-different','R-independent','R-focus-diverse']:
            withheld=model=='claude-opus-5-5' and condition.startswith('G-')
            panel.append({'call_id':'5816366','model':model,'condition':condition,'accepted':counts[(model,condition)],'smoke_target':0 if withheld else 3,'native_target':28 if condition.startswith('G-') else 3,'target_id':None if condition.startswith('G-') else 'novo:proposal:1187693','dispatch_status':'not_dispatched_prior_safety_refusals' if withheld else 'selected','native_panel_complete':counts[(model,condition)]==(28 if condition.startswith('G-') else 3)})
    write(OUT/'tables/panel_coverage.json',panel)
    for task in ('proposals','reviews'):
        lines=[f'# Current pilot: {task}','', 'Explicit selection: revised Gemini v3 and OpenAI/Opus review run v4. No Fable or prompt-v1 outputs are pooled.','']
        for r in sorted(result[task],key=lambda x:(x['model'],x['condition'],x['slot_index'])):
            lines += [f"## {r['model']} · {r['condition']} · slot {r['slot_index']}",'',f"Record: `{r['record_id']}`; run: `{r['run_id']}`",'']
            if task=='proposals':
                lines += ['**'+r['title']+'**','']
                for sec in r['sections']:lines += ['**'+sec['heading']+'**','',sec['text'],'']
            else: lines += [r['assessment_text'],'']
        (OUT/f'generated_{task}.md').write_text('\n'.join(lines)+'\n')
    # Offline integration check only: these exact proposal inputs can be scheduled
    # for P05 without exposing origin/model/condition to the measurement model.
    cfg=load_config(ROOT/'configs/novo/pilot_5816366_openai_opus_reviews_v4.yaml')
    cfg['measurement_models']={'extract-components':'gpt-6.2-astra'}
    check=planning_report(cfg,'extract-components',result['proposal_component_inputs']+human_inputs)
    assert not check['blocked']
    for j in check['jobs']:
        payload=j['request']['_payload'];assert set(payload)=={'PROPOSAL_SECTIONS_WITH_IDS','COMPONENT_SCHEMA'}
    audit={'source_runs':{k:sorted(v) for k,v in SOURCES.items()},'statuses':statuses,'attempts':attempts,'accepted_current_panel':len(records),'proposals':len(result['proposals']),'reviews':len(result['reviews']),'proposal_extraction_dry_run':{'jobs':len(check['jobs']),'blocked':check['blocked'],'offline_only':True},'review_claim_extraction':'requires target proposal component_record; not yet ready','scientific_status':'development pilot, not validated science or completed native proposal panels'}
    write(RESULTS/'audits/export_verification.json',audit)
    lines=['# Current NOVO pilot outputs','',f"**{len(result['proposals'])} accepted proposals; {len(result['reviews'])} accepted reviews.** Review target: original human proposal 1187693; call 5816366.",'',
           '[Read proposals](generated_proposals.md) · [Read reviews](generated_reviews.md) · [Storage and analysis guide](../../../../../docs/plans/NOVO_output_storage.md)','',
           '| Model | Condition | Accepted | Smoke target |','|---|---|---:|---:|']
    lines += [f"| {p['model']} | {p['condition']} | {p['accepted']} | {p['smoke_target'] if p['smoke_target'] else 'not dispatched'} |" for p in panel]
    lines += ['', 'Opus 5.5 replaces Fable for the review comparison and is kept under its own exact model ID. Opus proposals were not dispatched to bypass previous Fable safety refusals. OpenAI cells are the originally planned comparison after credit replenishment. The Gemini sequential slot 3 timeout remains unresolved. No prior successful Gemini outputs were regenerated.','',
              '## Generated data and measurement inputs','', '- `tables/proposals.jsonl`: one accepted AI proposal per line, with provenance and scientific sections.', '- `tables/reviews.jsonl`: one accepted AI review per line; assessment_text is separate from scoring/limitation metadata.', '- `tables/proposal_component_inputs.json`: accepted AI scientific sections in the P05 measurement-input schema.', '- `tables/human_proposal_component_inputs.json`: 28 human proposal inputs from the same prepared call.', '- `tables/review_claim_inputs_pending_components.json`: review/source linkage; attach the target proposal component_record before P10.', '- `tables/panel_coverage.json`: actual counts versus native targets; partial proposal panels must not be treated as matched N_c samples.','',
              'The export passed an offline P05 scheduling check. No component extraction, scientific verification, embeddings, Vendi scores, or hypothesis tests were run by this export. The measurement model used for this offline check is illustrative; freeze its choice before paid measurement.', '',
              'Accepted records are selected from the runtime ledger, never found by globbing response.json files. Models and prompt versions are explicitly selected; duplicates across run versions are rejected. See the [audit](../../../../../results-NOVO/pilot_5816366_current/audits/export_verification.json).']
    (OUT/'README.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'proposals':len(result['proposals']),'reviews':len(result['reviews']),'statuses':{k:v['counts'] for k,v in statuses.items()},'errors':[a for a in attempts if a['error_class']]}))
if __name__=='__main__':main()
