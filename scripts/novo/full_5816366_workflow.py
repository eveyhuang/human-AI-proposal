"""Local preparation/export/embedding for the approved full call; no API dispatch.

Paid runs are explicit run_pilot.py preflight --live commands using frozen plans.
No failed text, expert judgment, absent component or missing cohort is invented.
"""
from pathlib import Path
from collections import Counter
import json,sys,hashlib,os
from NOVO.cli import open_run,measure,_run_path
from NOVO.config import load_config
from NOVO.generation_exports import build_analysis_records
from NOVO.job_store import TERMINAL

ROOT=Path(__file__).resolve().parents[2]
BRANCH=os.environ.get('NOVO_MEASUREMENT_BRANCH','gemini')
if BRANCH not in ('astra','gemini'):raise ValueError('Unknown measurement branch')
CONFIG=ROOT/('configs/novo/full_5816366_flash_batch_measurement_v2.yaml' if BRANCH=='gemini' else 'configs/novo/full_5816366_nonpersona_v2.yaml')
GEN='novo_5816366_full_nonpersona_v2'
NAME='full_5816366_flash_batch_v2' if BRANCH=='gemini' else 'full_5816366_v1'
D=ROOT/'data/NOVO-data/prepared'/NAME
E=ROOT/'data/NOVO-data/generated/5816366/full_nonpersona_v2'
RESULTS_TRIAL=ROOT/'results-NOVO/5816366/full_nonpersona_v2'
O=RESULTS_TRIAL/'analyses'/('flash_v2' if BRANCH=='gemini' else 'astra_interim')
RUNS={'human-components':'novo_5816366_full_human_components_v2',
      'ai-components':'novo_5816366_full_ai_components_v2',
      'review-claims':'novo_5816366_full_review_claims_v2'}
if BRANCH=='gemini':RUNS={stage:f"novo_5816366_flash_batch_{stage.replace('-','_')}_v2" for stage in RUNS}
P05_VERSION='P05_v6_gemini38flash_medium_batch_abstract_v2' if BRANCH=='gemini' else 'P05_v4_abstract_v1'
P10_VERSION='P10_v1_gemini38flash_medium_batch_v2' if BRANCH=='gemini' else 'P10_v2_full_v1'
def read(p):return json.loads(Path(p).read_text())
def save(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    temp=p.with_suffix(p.suffix+'.tmp');temp.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n');temp.replace(p)
def bundle():return read(ROOT/read(CONFIG)['source_manifest'])
def terminal(store):
    unresolved=[j for j in store.jobs() if j['status'] not in TERMINAL]
    if unresolved:raise ValueError(f'{store.run_id}: {len(unresolved)} jobs still running/ready/unresolved; do not freeze downstream inputs yet')
def human_sources():
    b=bundle();rows=[]
    panels=[json.loads(s) for s in (ROOT/'data/NOVO-data/prepared/pilot_5816366_v1/review_panels.jsonl').read_text().splitlines()]
    ids={i for p in panels for i in p['selected_assessment_ids']}
    for p in b['proposals']:
        rows.append({'record_id':p['proposal_uid'],'proposal_uid':p['proposal_uid'],'call_id':'5816366',
                     'entity_kind':'proposal','origin':'human','model':'human','condition':'human',
                     'sections':p['admissible_dossier']['sections']})
    for line in (ROOT/'data/NOVO-data/prepared/pilot_5816366_v1/assessment_versions.jsonl').read_text().splitlines():
        a=json.loads(line)
        if a['assessment_uid'] in ids:
            rows.append({'record_id':a['assessment_uid'],'proposal_uid':a['proposal_uid'],'call_id':'5816366',
                         'entity_kind':'review','origin':'human','model':'human','condition':'human',
                         'sections':[{'section_id':'assessment_text','heading':'Scientific assessment','text':a['text']}]})
    assert Counter(r['entity_kind'] for r in rows)=={'proposal':28,'review':83}
    save(D/'human_sources.json',rows);save(D/'human_panels.json',panels)
    return rows
def export(allow_running=False):
    if BRANCH!='gemini':raise ValueError('Historical extraction experiments were deleted; use the retained current trial')
    s=open_run(GEN)
    if not allow_running:terminal(s)
    exp=s.export();status=s.status()
    records=[json.loads(x) for x in Path(exp['generation_records']).read_text().splitlines()]
    for r in records:
        req=read(s.run_dir/r['request_path']);r.update(prompt_version=req['prompt_version'],template_hash=req['template_hash'])
    tables=build_analysis_records(records,bundle()['proposals'])
    for name,data in tables.items():save(E/'tables'/f'{name}.json',data)
    save(E/'tables/accepted_generation_records.json',records)
    sources=human_sources()
    for task in ('proposals','reviews'):
        md=[f'# Full call 5816366: {task}','','IN-PROGRESS SNAPSHOT' if allow_running else 'TERMINAL RUN EXPORT','Accepted outputs only. Failed slots remain in the yield audit.','']
        for r in sorted(tables[task],key=lambda x:(x['model'],x['condition'],x.get('target_id',''),x['slot_index'])):
            sources.append({**r,'origin':'ai','entity_kind':'proposal' if task=='proposals' else 'review',
                            'sections':r['sections'] if task=='proposals' else r['review_sections']})
            md.extend([f"## {r['model']} / {r['condition']} / {r['target_id']} / slot {r['slot_index']}",'',f"Record: `{r['record_id']}`",''])
            if task=='proposals':
                md.extend([r['title'],''])
                for sec in r['sections']:md.extend([f"### {sec['heading']}",'',sec['text'],''])
            else:md.extend([r['assessment_text'],''])
        (E/f'generated_{task}.md').write_text('\n'.join(md)+'\n')
    save(D/'source_records.json',sources)
    (E/'README.md').write_text(f'''# Full call 5816366 — non-persona generated data

{'Generation is still running; these are accepted-output snapshots.' if allow_running else 'Generation is terminal; this export contains every accepted output, with failures retained separately.'}

Accepted: **{len(tables['proposals'])} proposals**, **{len(tables['reviews'])} reviews**. Scheduled: 168 proposals and 498 reviews. Accepted counts are not native-size completion claims.

- [Read generated proposals](generated_proposals.md)
- [Read generated reviews](generated_reviews.md)
- [Read P05 scientific abstracts](scientific_abstracts.md) when extraction has been exported
- [Proposal records](tables/proposals.json) and [review records](tables/reviews.json)
- [Selected component records](../../../prepared/{NAME}/component_records.json)
- [Trial results index](../../../../../results-NOVO/5816366/full_nonpersona_v2/README.md); the Flash report appears when analysis is complete

The nested run/job/attempt folders are the execution archive. `request.json` is an API input; `response.json` can contain a refused or invalid response; accepted records appear here. Do not concatenate all attempts or historical pilot runs. Generated and derived texts live in data; results-NOVO contains analytical tables, figures and audits.
''')
    jobs=[{k:j.get(k) for k in ('job_id','model','condition','target_id','slot_index','task','status','last_error')} for j in s.jobs()]
    save(O/'audits/generation_yield.json',{'status':status,'jobs':jobs,'accepted':len(records),'scientific_status':'development'})
    s.close();print({'proposals':len(tables['proposals']),'reviews':len(tables['reviews'])})
def stage_run_ids(stage):
    runs=[RUNS[stage]] if (_run_path(RUNS[stage])/'runtime.sqlite').exists() else []
    registry=D/'measurement_batches.json'
    if registry.exists():runs += [x['run_id'] for x in read(registry)['stages'].get(stage,[])]
    return runs
def selected(stage,require_terminal=True):
    result={};statuses={}
    for run in stage_run_ids(stage):
        s=open_run(run)
        if require_terminal:terminal(s)
        out=s.selected_outputs();values={j['target_id']:out[j['job_id']] for j in s.jobs() if j['job_id'] in out}
        if result.keys()&values.keys():raise ValueError('Measurement batch target overlap')
        result.update(values);statuses[run]=s.status();s.close()
    save(O/'audits'/f'{stage}_status.json',statuses);return result
def components():
    values={}
    for stage in ('human-components','ai-components'):
        if stage_run_ids(stage):values.update(selected(stage))
    save(D/'component_records.json',values)
    sources=read(D/'source_records.json') if (D/'source_records.json').exists() else human_sources()
    meta={r['record_id']:r for r in sources};lines=['# P05 v4 source-linked scientific abstracts','','Derived data, not analysis results. No P06/P07 API pass; no expert validation is claimed.','']
    for rid,c in values.items():
        from NOVO.measurement_validation import usable_abstract
        if not usable_abstract(c):continue
        r=meta.get(rid,{})
        lines += [f"## {rid}",'',f"Origin/model: {r.get('model','unknown')}; condition: {r.get('condition','unknown')}",'',c['scientific_abstract']['text'],'',f"Words: {c['scientific_abstract']['word_count']}; omitted items: {len(c['scientific_abstract']['omitted_items'])}",'']
    E.mkdir(parents=True,exist_ok=True);(E/'scientific_abstracts.md').write_text('\n'.join(lines)+'\n')
    return values
def prepare(stage):
    humans=human_sources();cfg=read(CONFIG);cfg['storage_trial_id']='full_nonpersona_v2'
    if stage=='human-components':source=[r for r in humans if r['entity_kind']=='proposal'];task='extract-components'
    elif stage=='ai-components':
        s=open_run(GEN);terminal(s);s.close()
        source=[r for r in read(D/'source_records.json') if r['entity_kind']=='proposal' and r['origin']=='ai'];task='extract-components'
        if BRANCH=='gemini':
            first=[next(r for r in source if r['model']==m and r['condition']=='G-independent') for m in ('gpt-6.2-astra','gemini-4-carbon')]
            source=first+[r for r in source if r['record_id'] not in {x['record_id'] for x in first}]
    elif stage=='review-claims':
        comp=selected('human-components');all_sources=read(D/'source_records.json');proposals={r['record_id']:r for r in humans if r['entity_kind']=='proposal'}
        source=[];blocked=[]
        for r in all_sources:
            if r['entity_kind']!='review':continue
            target=r['proposal_uid']
            if target not in comp:blocked.append({'record_id':r['record_id'],'reason':'target P05 unavailable'});continue
            source.append({'record_id':r['record_id'],'call_id':'5816366','proposal_uid':target,'review_sections':r['sections'],
                           'proposal_sections':proposals[target]['sections'],'component_record':comp[target]})
        save(O/'audits/review_claim_input_blocks.json',blocked);task='extract-review-claims'
        if BRANCH=='gemini':
            origins={r['record_id']:r['origin'] for r in all_sources}
            h=next(r for r in source if origins[r['record_id']]=='human')
            a=next(r for r in source if origins[r['record_id']]=='ai' and r['proposal_uid']==h['proposal_uid'])
            source=[h,a]+[r for r in source if r['record_id'] not in {h['record_id'],a['record_id']}]
    else:raise ValueError(stage)
    if task=='extract-components':source=[{k:r[k] for k in ('record_id','call_id','sections')} for r in source]
    if not source:raise ValueError('No accepted source records to measure')
    cfg['run_id']=RUNS[stage]
    cfg['runtime']['provider_concurrency']={('google' if BRANCH=='gemini' else 'openai'):2 if stage=='human-components' else 4}
    cfg['runtime']['budget_policy']={'max_jobs':len(source),'max_submissions':2*len(source),'token_budget':20000000,'timeout_seconds':28800}
    path=ROOT/f'configs/novo/{RUNS[stage]}.yaml';inp=D/f'{stage}_{BRANCH}_inputs.json'
    if path.exists():raise ValueError('Stage already frozen; resume its saved run instead of overwriting')
    save(path,cfg);save(inp,source);report=measure(load_config(path),task,inp,dry_run=False)
    save(O/'audits'/f'{stage}_plan.json',report);print(report)
def build_views(sources,comp,claims):
    from NOVO.scientific_components import PRIMARY_COMPONENTS,component_texts
    views=[];missing=[]
    for r in sources:
        base={**r,'source_sections':r['sections'],'family_id':'BII_PoC','replicate_id':r.get('replicate_id') or 1}
        views.append({**base,'component':'whole','stance':'whole','representation':'original_scientific','extraction_version':'source_v1','text':'\n\n'.join(s['text'] for s in r['sections'])})
        if r['entity_kind']=='proposal':
            c=comp.get(r['record_id'])
            if not c:missing.append({'record_id':r['record_id'],'reason':'P05 failed/unavailable'});continue
            from NOVO.measurement_validation import usable_abstract
            if usable_abstract(c):
                views.append({**base,'component':'whole','stance':'whole','representation':'scientific_abstract_v1','extraction_version':P05_VERSION,'text':c['scientific_abstract']['text'],'verification':c['verification']})
            else:missing.append({'record_id':r['record_id'],'reason':'P05 abstract invalid; valid components retained'})
            for name,text in component_texts(c).items():
                if name in PRIMARY_COMPONENTS:views.append({**base,'component':name,'stance':'whole','representation':'extracted_provisional','extraction_version':c.get('verification',{}).get('acceptance_version',P05_VERSION),'text':text,'component_status':'present' if text else 'unresolved','verification':c['verification']})
        else:
            c=claims.get(r['record_id'])
            if not c:missing.append({'record_id':r['record_id'],'reason':'P10 failed/unavailable'});continue
            for stance in ('whole','strength','weakness'):
                pool=[x for x in c['claims'] if stance=='whole' or x.get('stance')==stance]
                for name in ('whole',*PRIMARY_COMPONENTS):
                    text='\n'.join(x['appraisal_text'] for x in pool if name=='whole' or name in x.get('component_types',[])) or None
                    views.append({**base,'component':name,'stance':stance,'representation':'appraisal_provisional','extraction_version':P10_VERSION,'text':text,'component_status':'present' if text else 'not_stated','verification':c['verification']})
    return views,missing
def embed(warm=False,refresh_source=True):
    import os
    os.environ.setdefault('HF_HUB_OFFLINE','1');os.environ.setdefault('TRANSFORMERS_OFFLINE','1')
    import torch
    from NOVO.embedding_encoder import PinnedEncoder
    from NOVO.measurement_pipeline import embed_records
    if warm:
        s=open_run(GEN)
        try:terminal(s);ongoing=False
        except ValueError:ongoing=True
        finally:s.close()
        if refresh_source:export(allow_running=ongoing)
        comp={};claims={}
        for stage in RUNS:
            if not stage_run_ids(stage):continue
            values=selected(stage,require_terminal=False)
            (claims if stage=='review-claims' else comp).update(values)
    else:
        comp=components();claims=selected('review-claims');save(D/'review_claim_records.json',claims)
    sources=read(D/'source_records.json');views,missing=build_views(sources,comp,claims)
    torch.set_num_threads(4)
    revision='1eb6d81c5fc1c42d3a43c71956b0e526558ae053'
    encoder=PinnedEncoder('michiyasunaga/BioLinkBERT-large',encoder_revision=revision,tokenizer_revision=revision,device='cpu')
    result=[];blocked=[]
    for i,view in enumerate(views):
        batch=embed_records([view],encoder,D/'embeddings',require_scientific_validation=False)
        for row in batch['records']:row.update({k:view.get(k) for k in ('record_id','entity_kind','origin','model','condition','slot_index','proposal_uid')})
        result.extend(batch['records']);blocked.extend(batch['blocked'])
        if i%500==0 or i==len(views)-1:
            save(D/('embedding_warm_snapshot.json' if warm else 'embedding_manifest.json'),{'records':result,'blocked':blocked,'measurement_missing':missing,'complete':i==len(views)-1 and not warm,'total_views':len(views),'scientific_status':'source/schema checked; not expert validated'})
            print({'embedded_views':i+1,'total':len(views),'blocked':len(blocked)},flush=True)
    if blocked:raise ValueError('Embedding blocked records: inspect manifest')
if __name__=='__main__':
    action=sys.argv[1]
    if action=='export':export()
    elif action=='export-snapshot':export(allow_running=True)
    elif action=='embed':embed()
    elif action=='warm-embeddings':embed(warm=True)
    elif action=='warm-embeddings-cached-source':embed(warm=True,refresh_source=False)
    elif action=='components':print({'components':len(components())})
    elif action in RUNS:prepare(action)
    else:raise ValueError(action)
