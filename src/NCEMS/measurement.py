"""One-pass P05/P10 planning, provisional acceptance and source-linked views.

No audit, score text, model-origin label, outcome or author identity is sent to
the measurement model. Full original sources and responses remain in records.
"""
import copy
from NOVO.provenance import canonical_hash
from NOVO.measurement_acceptance import accept_payload, accept_response, accepted
from NOVO.scientific_components import PRIMARY_COMPONENTS

STAGES={'P05':'extract-components','P10':'extract-review-claims',
        'extract-components':'extract-components','extract-review-claims':'extract-review-claims'}


def _uid(row,kind):
    uid=row.get('review_uid' if kind=='review' else 'proposal_uid') or row.get('source_uid') or row.get('record_id')
    if not uid:raise ValueError('Measurement source requires a stable UID')
    return str(uid)


def plan_sources(proposals=(),reviews=()):
    """Deduplicate sources, preserving human metadata once across all conditions."""
    result={'P05':[],'P10':[]}
    for kind,records,stage in [('proposal',proposals,'P05'),('review',reviews,'P10')]:
        seen={}
        for original in records:
            row=copy.deepcopy(original);uid=_uid(row,kind)
            if row.get('origin')=='ai' and row.get('status') in {'failed','blocked','pending','cancelled'}:
                continue
            sections=row.get('review_sections' if kind=='review' else 'source_sections',row.get('sections'))
            if not isinstance(sections,list):raise ValueError('Source sections required for '+uid)
            # Keep immutable text exactly. Criterion labels may be headings; numeric
            # rating values remain in separate source metadata, never this payload.
            source_sections=[]
            for section in sections:
                if not isinstance(section,dict) or not isinstance(section.get('text'),str) or not section.get('section_id'):
                    raise ValueError('Invalid immutable source section for '+uid)
                clean={k:section[k] for k in ('section_id','heading','text') if k in section}
                if 'heading' not in clean and section.get('criterion_id'):
                    clean['heading']=str(section['criterion_id'])
                source_sections.append(clean)
            if len({x['section_id'] for x in source_sections})!=len(source_sections):
                raise ValueError('Duplicate immutable section ID for '+uid)
            if not source_sections or not any(x['text'].strip() for x in source_sections):
                raise ValueError('No substantive measurement text for '+uid)
            hashed=canonical_hash(source_sections)
            if uid in seen:
                if seen[uid]!=hashed:raise ValueError('Conflicting source snapshots for '+uid)
                continue
            seen[uid]=hashed
            row.update(record_id=uid,source_uid=uid,entity_kind=kind,stage=stage,
                       raw_source_hash=row.get('source_hash'),source_hash=hashed,source_sections=source_sections)
            row['review_sections' if kind=='review' else 'sections']=source_sections
            row.setdefault('call_id','ncems_pooled')
            result[stage].append(row)
    return result


def plan_jobs(config,stage,records):
    """Return NOVO-compatible jobs plus explicit blocking reasons; never dispatch."""
    from NOVO.measurement_jobs import planning_report
    if stage not in STAGES:raise ValueError('Only P05/P10 are active NCEMS measurement stages')
    cfg=copy.deepcopy(config)
    cfg.setdefault('measurement_validation_version','novo_measurement_validation_v2')
    cfg.setdefault('measurement_acceptance_policy','accept_all_returned_v1')
    cfg.setdefault('review_mapping_mode','optional')
    cfg.setdefault('abstract_policy',{'target_min_words':300,'target_max_words':450})
    cfg.setdefault('measurement_models',{}).setdefault(STAGES[stage],'gemini-3.8-flash')
    cfg.setdefault('provider_settings',{}).setdefault('gemini-3.8-flash',
        {'max_output_tokens':32768,'thinking_level':'medium'})
    normalized=[]
    for original in records:
        row=copy.deepcopy(original)
        if STAGES[stage]=='extract-components':row.setdefault('sections',row.get('source_sections'))
        else:row.setdefault('review_sections',row.get('source_sections'))
        row.setdefault('record_id',_uid(row,'proposal' if STAGES[stage]=='extract-components' else 'review'))
        normalized.append(row)
    report=planning_report(cfg,STAGES[stage],normalized)
    by_uid={r['record_id']:r for r in normalized}
    for job in report['jobs']:
        source=by_uid[job['target_id']]
        # Mapping-context and prompt/model hashes belong to measurement identity.
        key=canonical_hash({'source_uid':job['target_id'],'source_hash':canonical_hash(job['request']['source_sections']),
                            'request_hash':job['request']['input_hash'],'stage':STAGES[stage]})
        job.update(job_id='ncems-'+canonical_hash([cfg['run_id'],key])[:32],
                   execution_route='batch',provider='google',measurement_key=key)
        job['source_metadata']={k:copy.deepcopy(v) for k,v in source.items() if k not in {'component_record','sections','review_sections','source_sections'}}
    return report


def import_results(sources,results,stage):
    """Join returned results by source UID, retaining missing results as failures.

    ``results`` is a mapping UID->payload or rows with source_uid/record_id/
    target_id and ``payload`` (parsed) or ``response`` (provider envelope).
    A previously accepted ``record``/``result`` is also supported. No positional
    matching and no selection among duplicate responses is permitted.
    """
    if stage not in STAGES:raise ValueError('Only P05/P10 results are supported')
    sources=list(sources)
    task='component_extraction' if STAGES[stage]=='extract-components' else 'review_extraction'
    if isinstance(results,dict):
        rows=[{'source_uid':k,'payload':v} for k,v in results.items()]
    else:rows=list(results)
    by_uid={}
    source_ids={_uid(s,'proposal' if task=='component_extraction' else 'review') for s in sources}
    for row in rows:
        uid=row.get('source_uid') or row.get('record_id') or row.get('target_id')
        if not uid or uid not in source_ids:raise ValueError('Unknown measurement result source: '+str(uid))
        if uid in by_uid:raise ValueError('Duplicate returned result for '+uid)
        by_uid[uid]=row
    output=[]
    for source in sources:
        uid=_uid(source,'proposal' if task=='component_extraction' else 'review')
        sections=source.get('source_sections',source.get('sections' if task=='component_extraction' else 'review_sections'))
        request={'task':task,'source_sections':sections,'proposal_sections':source.get('proposal_sections',[]),
                 'component_record':source.get('component_record'),'abstract_policy':{'target_min_words':300,'target_max_words':450},
                 'measurement_acceptance_policy':'accept_all_returned_v1'}
        returned=by_uid.get(uid)
        record=None
        if returned is not None:
            supplied_request=returned.get('request')
            if supplied_request:
                if supplied_request.get('task')!=task or canonical_hash(supplied_request.get('source_sections'))!=canonical_hash(sections):
                    raise ValueError('Returned request task/source identity mismatch for '+uid)
                request=copy.deepcopy(supplied_request)
            if returned.get('proposal_uid') and returned['proposal_uid']!=source.get('proposal_uid'):
                raise ValueError('Returned review/proposal target mismatch for '+uid)
            payload=returned.get('payload',returned.get('record',returned.get('result')))
            if isinstance(payload,dict) and accepted(payload):record=copy.deepcopy(payload)
            elif 'response' in returned:record=accept_response(request,returned['response'])
            elif 'raw_response' in returned:record=accept_response(request,returned)
            elif payload is not None:
                record=accept_payload(request,payload)
                record['returned_payload']=copy.deepcopy(payload)
            else:raise ValueError('Measurement result needs payload or response for '+uid)
        row=copy.deepcopy(source)
        row.update(record_id=uid,source_uid=uid,stage='P05' if task=='component_extraction' else 'P10',
                   source_sections=copy.deepcopy(sections),source_hash=canonical_hash(sections),
                   measurement=record,measurement_status='accepted_unverified' if record else 'unavailable',
                   measurement_hash=canonical_hash(record),returned_result=copy.deepcopy(returned))
        row['measurement_provenance']={k:copy.deepcopy(request[k]) for k in
            ('model','settings','prompt_version','prompt_hash','template_hash','input_hash','measurement_acceptance_policy') if k in request}
        row['measurement_provenance']['request_metadata_available']=bool(returned and returned.get('request'))
        output.append(row)
    return output


REVIEW_COMPONENT_ALIASES={'method':'methods','dataset':'datasets','resource':'resources',
                          'other_scientific_detail':'other_scientific_details'}

def _claim_views(record,label_policy='literal_v1'):
    if label_policy not in ('literal_v1','canonical_plural_aliases_v1'):
        raise ValueError('Unknown review component label policy')
    claims=[];seen=set()
    for claim in record.get('claims',[]):
        if not isinstance(claim,dict) or not isinstance(claim.get('appraisal_text'),str) or not claim['appraisal_text'].strip():continue
        key=canonical_hash(claim)
        if key not in seen:
            if label_policy=='canonical_plural_aliases_v1':
                claim={**claim,'component_types':list(dict.fromkeys(REVIEW_COMPONENT_ALIASES.get(c,c) for c in claim.get('component_types',[])))}
            claims.append(claim);seen.add(key)
    components=set(PRIMARY_COMPONENTS)
    components.update(c for row in claims for c in row.get('component_types',[]) if isinstance(c,str))
    for component in ['whole',*sorted(components)]:
        for stance in ['whole','strength','weakness','neutral','mixed']:
            selected=[c for c in claims if (component=='whole' or component in c.get('component_types',[]))
                      and (stance=='whole' or c.get('stance')==stance)]
            yield component,stance,'\n'.join(c['appraisal_text'] for c in selected) or None


def build_views(measurements,*,review_component_label_policy='literal_v1'):
    """One row per sample/component/stance, including genuinely missing views."""
    rows=[];seen=set()
    for source in measurements:
        kind='review' if source.get('stage')=='P10' else 'proposal'
        uid=_uid(source,kind)
        if uid in seen:raise ValueError('Duplicate measured source '+uid)
        seen.add(uid)
        record=source.get('measurement')
        if record is None and source.get('verification'):record=source
        available=isinstance(record,dict) and accepted(record)
        record=record or {}
        verification=copy.deepcopy(record.get('verification',{}))
        metadata={k:copy.deepcopy(source[k]) for k in ('proposal_uid','review_uid','origin','model','condition','replicate_id','slot_index','cohort','dataset','raw_source_hash') if k in source}
        metadata.setdefault('origin','human')
        if metadata.get('origin')=='applicant':metadata['origin']='human'
        metadata.update(sample_uid=uid,source_uid=uid,entity_kind=kind,task=kind+'s',
                        call_id=source.get('call_id','ncems_pooled'),family_id=source.get('call_id','ncems_pooled'),
                        source_sections=copy.deepcopy(source['source_sections']),
                        source_hash=canonical_hash(source['source_sections']),
                        extraction_version=source.get('extraction_version','ncems_p05_p10_v1'),
                        verification=verification,measurement_hash=source.get('measurement_hash',canonical_hash(record)),
                        measurement_provenance=copy.deepcopy(source.get('measurement_provenance',{})),
                        target_uid=source.get('proposal_uid') if kind=='review' else None)
        metadata['replicate']=metadata.get('replicate_id',source.get('replicate'))
        if kind=='proposal':
            views=[('whole','whole',record.get('analysis_views',{}).get('abstract'),
                    'scientific_abstract_v1','unresolved')]
            components=record.get('components',{})
            names=sorted(set(PRIMARY_COMPONENTS)|set(components))
            for name in names:
                text=record.get('analysis_views',{}).get('components',{}).get(name)
                component=components.get(name,{})
                status=component.get('status','unresolved') if isinstance(component,dict) else 'unresolved'
                if status not in {'not_stated','explicitly_absent','not_applicable','unresolved'}:status='unresolved'
                views.append((name,'whole',text,'extracted_provisional',status))
        else:
            views=[(c,s,text,'appraisal_provisional','not_stated' if available and 'unparsed_returned_text' not in record else 'unresolved')
                   for c,s,text in _claim_views(record,review_component_label_policy)]
        for component,stance,text,representation,missing in views:
            text=text if isinstance(text,str) and text.strip() else None
            rows.append({**metadata,'record_id':uid+':'+representation+':'+component+':'+stance,
                         'component':component,'stance':stance,'representation':representation,'text':text,
                         'component_status':'present' if text is not None else missing,
                         'measurement_available':available,'measurement_failure':not available})
    return rows
