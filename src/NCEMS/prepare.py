"""Preparation keeps source/score masters separate from semantic representations."""
import copy
from collections import Counter,defaultdict
from pathlib import Path
from NOVO.measurement_pipeline import embed_records
from NOVO.provenance import write_json,canonical_hash
from .measurement import build_views


def _prepare(measurements,encoder,cache_root,*,kind,output_dir=None,expected_members=None,
             content_tokens=448,overlap=64,literature_manifest=None,
             review_component_label_policy='literal_v1',prime_embeddings=True):
    measurements=list(measurements)
    views=build_views(measurements,review_component_label_policy=review_component_label_policy)
    if any(v['entity_kind']!=kind for v in views):raise ValueError('Preparation task does not match measurement stage')
    if prime_embeddings and callable(getattr(encoder,'prime',None)):
        encoder.prime((v['text'] for v in views if v.get('text')),content_tokens=content_tokens,overlap=overlap)
    result=embed_records(views,encoder,cache_root,content_tokens=content_tokens,overlap=overlap,
                         require_scientific_validation=False)
    view_index={v['record_id']:v for v in views}
    for row in result['records']:
        view=view_index[row['record_id']]
        row['measurement_hash']=view['measurement_hash']
        if view['measurement_failure']:
            row.update(presence_status='failure',presence_state='failure')
        row.setdefault('encoder_key',getattr(encoder,'encoder_key','legacy_declared'))
    counts=defaultdict(Counter)
    count_fields=('origin','model','condition','replicate_id','target_uid','component','stance','representation')
    for row in result['records']:
        key=tuple(row.get(field) for field in count_fields)
        counts[key][row['presence_status']]+=1
    presence=[dict(zip(count_fields,key),counts=dict(c))
              for key,c in counts.items()]
    masters=[]
    for source in measurements:
        masters.append({k:copy.deepcopy(v) for k,v in source.items() if k not in {'measurement','returned_result'}})
    panels=[]
    if kind=='review':
        human_counts=Counter(m.get('proposal_uid') for m in masters if m.get('origin','human') in ('human','applicant'))
        grouped=defaultdict(list)
        for master in masters:
            grouped[(master.get('proposal_uid'),master.get('origin','human'),master.get('model'),master.get('condition'),master.get('replicate_id'))].append(master)
        for (target,origin,model,condition,replicate),members in grouped.items():
            if not target:raise ValueError('Review source has no proposal target')
            ids=[m.get('review_uid',m['record_id']) for m in members]
            scored=[m.get('review_uid',m['record_id']) for m in members if m.get('overall_score') is not None]
            panels.append({'proposal_uid':target,'origin':origin,'model':model,'condition':condition,
                           'replicate_id':replicate,'review_ids':ids,'scored_review_ids':scored,
                           'R_i_text':human_counts.get(target),'observed_review_count':len(ids),
                           'R_i_score':len(scored),'available_score_count':len(scored)})
    expected=list(expected_members or [])
    observed={m.get('source_uid',m['record_id']) for m in masters}
    missing=[x for x in expected if (x.get('sample_uid',x.get('source_uid')) if isinstance(x,dict) else x) not in observed]
    report={'schema_version':'ncems_prepared_v1','task':kind+'s','encoder_key':getattr(encoder,'encoder_key','legacy_declared'),
            'masters':masters,'representations':views,'embeddings':result['records'],'blocked':result['blocked'],
            'presence':presence,'attention':presence if kind=='review' else [],'panels':panels,
            'expected_members':expected,'unavailable_scheduled_members':missing,
            'scientific_audit_required':False,'manifest_hash':canonical_hash(result['records'])}
    report['review_component_label_policy']=review_component_label_policy
    if literature_manifest:
        from .literature import attach
        report=attach(report,literature_manifest)
    if output_dir:
        directory=Path(output_dir)
        for name,value in [(kind+'_master',masters),('representations',views),('embeddings',result['records']),
                           ('presence',presence),('panels',panels),('preparation',report)]:
            write_json(directory/(name+'.json'),value)
    return report


def proposals(measurements,encoder,cache_root,**kwargs):
    return _prepare(measurements,encoder,cache_root,kind='proposal',**kwargs)


def reviews(measurements,encoder,cache_root,**kwargs):
    return _prepare(measurements,encoder,cache_root,kind='review',**kwargs)
