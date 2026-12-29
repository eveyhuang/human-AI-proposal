"""Explicit, offline-plannable measurement tasks through the durable generation runner.

Records are supplied explicitly for each stage; successful API output never marks
scientific fidelity, completeness, or matching validity as externally validated.
"""
import copy
import json
from .proposal_generation import _request, _job, PlanningError, digest
from .scientific_components import validate_components, validate_evidence, PRIMARY_COMPONENTS, STATUSES
from .review_components import validate_review_claims
from .workflow_policy import RETIRED_STAGES

STAGES = {'extract-components':('P05','component_extraction'),
          'rephrase':('P07','neutral_rephrase'),
          'extract-review-claims':('P10','review_extraction'),
          'match-components':('P12','scientific_match')}
MEASUREMENT_TASKS = frozenset(v[1] for v in STAGES.values())
COMPONENT_SCHEMA = {
    'schema_version':'novo_components_v1',
    'aims':[{'aim_id':'unique string','scientific_text':'source-faithful aim'}],
    'components':{name:{'status':'|'.join(sorted(STATUSES)),
        'items':[{'item_id':'unique string','aim_ids':[], 'scientific_text':'source-faithful statement',
                  'knowledge_status':'background_knowledge|preliminary_results|proposed_work|prediction|intended_contribution|unresolved',
                  'evidence':[{'section_id':'source ID','quote':'exact source substring','start':'optional character offset','end':'optional exclusive character offset'}]}]}
                  for name in PRIMARY_COMPONENTS},
    'optional_components':['system_scope','validation','preliminary_evidence','feasibility','resources'],
    'links':[{'source_item_id':'item ID','target_item_id':'item ID','relationship':'source-supported relationship',
              'evidence':[{'section_id':'source ID','quote':'exact source substring'}]}],
    'unresolved':[]}


def _science(record):
    """Never give the measurement model origin, condition, funding, or author data."""
    return {k:copy.deepcopy(record[k]) for k in ('schema_version','aims','components','links','unresolved') if k in record}


def _sections(record,key='sections'):
    sections=record.get(key)
    if not isinstance(sections,list) or not sections: raise PlanningError('Immutable source sections are required')
    result=[]
    for row in sections:
        if not isinstance(row.get('section_id'),str) or not isinstance(row.get('text'),str): raise PlanningError('Invalid immutable source section')
        result.append({k:row[k] for k in ('section_id','heading','text') if k in row})
    if len({s['section_id'] for s in result})!=len(result): raise PlanningError('Duplicate source section IDs')
    return result


def _component_record(record,sections,require_external=False):
    original=record.get('component_record')
    if not isinstance(original,dict): raise PlanningError('Component artifact is missing')
    from .measurement_acceptance import accepted
    if accepted(original) and not require_external:return _science(original)
    checked=validate_components(original,sections)
    if not checked['verification']['structural_valid']: raise PlanningError('Component artifact fails source/schema validation')
    if require_external and original.get('verification',{}).get('scientific_validation')!='validated':
        raise PlanningError('Externally validated component record is required before neutral rephrasing')
    return _science(original)


def planning_report(config,stage,records):
    if stage in RETIRED_STAGES: raise PlanningError(RETIRED_STAGES[stage])
    if stage not in STAGES: raise PlanningError('Unknown measurement stage: '+stage)
    prompt_id,task=STAGES[stage];jobs=[];blocked=[]
    model=config.get('measurement_models',{}).get(stage)
    if not model: return {'jobs':[],'blocked':[{'stage':stage,'reason':'Explicit measurement model is unresolved'}]}
    cfg=copy.deepcopy(config)
    if model in config.get('measurement_provider_settings',{}):
        cfg.setdefault('provider_settings',{})[model]=config['measurement_provider_settings'][model]
    for record in records:
        target=record.get('record_id',record.get('proposal_uid',record.get('review_uid')))
        try:
            if not target: raise PlanningError('Stable record ID is required')
            metadata={};payload={}
            if config.get('measurement_validation_version'):
                metadata['measurement_validation_version']=config['measurement_validation_version']
            if config.get('measurement_acceptance_policy'):
                metadata['measurement_acceptance_policy']=config['measurement_acceptance_policy']
            if stage in {'extract-components','rephrase'}:
                sections=_sections(record);metadata['source_sections']=sections
                if stage=='extract-components':
                    schema=config.get('component_schema',COMPONENT_SCHEMA)
                    if config.get('abstract_policy'):
                        from .scientific_abstract import abstract_schema
                        schema=abstract_schema(schema);metadata['abstract_policy']=config['abstract_policy']
                    payload={'PROPOSAL_SECTIONS_WITH_IDS':sections,'COMPONENT_SCHEMA':schema}
                else:
                    components=_component_record(record,sections,require_external=stage=='rephrase')
                    metadata['component_record']=components
                    output_kind=record.get('requested_output')
                    if output_kind not in {'whole',*components['components']}:
                        raise PlanningError('Explicit whole/component rephrase target required')
                    metadata['requested_output']=output_kind
                    payload={'VERIFIED_COMPONENT_RECORD':{'record':components,'supporting_source_sections':sections},'COMPONENT_OR_WHOLE':output_kind}
            elif stage=='extract-review-claims':
                sections=_sections(record,'review_sections')
                if config.get('measurement_validation_version')=='novo_measurement_validation_v2':
                    proposal_sections=[];components=None
                    if config.get('review_mapping_mode','optional')!='basic' and record.get('component_record'):
                        proposal_sections=_sections(record,'proposal_sections')
                        components=_component_record(record,proposal_sections)
                else:
                    proposal_sections=_sections(record,'proposal_sections')
                    components=_component_record(record,proposal_sections)
                metadata.update(source_sections=sections,proposal_sections=proposal_sections,component_record=components)
                payload={'REVIEW_SECTIONS':sections,'PROPOSAL_RECORD_AND_SOURCE':{'record':components,'source_sections':proposal_sections}}
            else:
                if not config.get('matching_schema'): raise PlanningError('Frozen scientific matching schema required')
                pairs={}
                for kind in ('target','candidate'):
                    source=record.get(kind,{})
                    sections=_sections(source)
                    components=_component_record(source,sections)
                    pairs[kind]={'record':components,'source_sections':sections}
                payload={'TARGET_RECORD':{**pairs['target'],'matching_schema':config['matching_schema']},'CANDIDATE_RECORD':pairs['candidate']}
                metadata.update(matching_schema=config['matching_schema'],matching_records=pairs)
            request=_request(cfg,model,task,prompt_id,payload,**metadata)
            condition=stage+':'+record['requested_output'] if stage=='rephrase' else stage
            job=_job(cfg,task,record.get('call_id','unspecified'),condition,model,target,1,1,request)
            jobs.append(job)
        except (ValueError,KeyError,TypeError) as exc:blocked.append({'stage':stage,'target_id':target,'reason':str(exc)})
    return {'jobs':jobs,'blocked':blocked}


def plan_jobs(config,stage,records):return planning_report(config,stage,records)['jobs']


def _items(components):
    return {item['item_id'] for component in components['components'].values() for item in component.get('items',[])}


def validate_measurement(request,result):
    """Validate source/structure, retaining unresolved science and marking human work."""
    from .ai_models_interface import ResponseValidationError
    task=request['task'];errors=[]
    if request.get('measurement_acceptance_policy')=='accept_all_returned_v1' and task in {'component_extraction','review_extraction'}:
        from .measurement_acceptance import accept_payload
        return accept_payload(request,result)
    if request.get('measurement_validation_version')=='novo_measurement_validation_v2' and task in {'component_extraction','review_extraction'}:
        from .measurement_validation import validate_parts
        try: result=validate_parts(request,result)
        except (KeyError,TypeError,AttributeError,ValueError) as exc: raise ResponseValidationError('Malformed split measurement schema: '+str(exc)) from exc
        if not result['verification']['structural_valid']: raise ResponseValidationError('; '.join(result['verification']['errors']))
        return result
    try:
        if task=='component_extraction':
            result=validate_components(result,request['source_sections']);errors=result['verification']['errors']
            if request.get('abstract_policy'):
                from .scientific_abstract import validate_abstract
                errors.extend(validate_abstract(result,request['source_sections'],request['abstract_policy']))
                result['verification']['structural_valid']=not errors
        elif task=='review_extraction':
            if not {'claims','administrative_content','unresolved'}<=result.keys() or any(not isinstance(result.get(k),list) for k in ('claims','administrative_content','unresolved')):
                raise ResponseValidationError('Review extraction arrays required')
            result=validate_review_claims(result,request['source_sections'],_items(request['component_record']))
            errors=result['verification']['errors']
            sources={s['section_id']:s['text'] for s in request['proposal_sections']}
            for claim in result.get('claims',[]):
                for evidence in claim.get('proposal_evidence',[]):errors.extend(validate_evidence(evidence,sources,'proposal mapping'))
        elif task=='component_audit':
            required={'item_checks','link_checks','omitted_source_content','suggested_source_supported_corrections','needs_human_resolution'}
            if not required<=result.keys():errors.append('Missing audit fields')
            if any(not isinstance(result.get(k),list) for k in required-{'needs_human_resolution'}) or type(result.get('needs_human_resolution')) is not bool:
                raise ResponseValidationError('Invalid audit array/boolean types')
            checks=result.get('item_checks',[]);ids=[x.get('item_id') for x in checks]
            if set(ids)!=_items(request['component_record']) or len(ids)!=len(set(ids)):errors.append('Audit must cover each source item once')
            sources={s['section_id']:s['text'] for s in request['source_sections']}
            for item in checks:
                if item.get('status') not in {'supported','unsupported','altered','unresolved'} or not item.get('reason'):errors.append('Invalid item audit status/reason')
                for evidence in item.get('evidence',[]):errors.extend(validate_evidence(evidence,sources,'audit'))
            for evidence in result.get('omitted_source_content',[]):errors.extend(validate_evidence(evidence,sources,'omission'))
            result['verification']={'structural_valid':not errors,'errors':errors,'scientific_validation':'awaiting_external_validation'}
        elif task=='neutral_rephrase':
            if not {'items','whole_scientific_text','unresolved'}<=result.keys():errors.append('Missing rephrase fields')
            if not isinstance(result.get('items'),list) or not isinstance(result.get('unresolved'),list):
                raise ResponseValidationError('Rephrase items/unresolved must be arrays')
            components=request['component_record'];kind=request['requested_output']
            expected=_items(components) if kind=='whole' else {i['item_id'] for i in components['components'][kind].get('items',[])}
            observed=set()
            for item in result.get('items',[]):
                refs=item.get('source_item_ids',[])
                if not isinstance(refs,list) or not refs or not set(refs)<=expected:errors.append('Invalid rephrase source-item mapping')
                if not isinstance(item.get('neutral_text'),str) or not item['neutral_text'].strip():errors.append('Missing neutral text')
                observed.update(refs)
            if observed!=expected:errors.append('Rephrase source-item coverage is incomplete')
            whole=result.get('whole_scientific_text')
            if kind=='whole' and (not isinstance(whole,str) or not whole.strip()):errors.append('Missing whole scientific narrative')
            if kind!='whole' and whole is not None:errors.append('Component task must not add whole narrative')
            result['verification']={'structural_valid':not errors,'errors':errors,'coverage_validated':False,'scientific_validation':'awaiting_external_validation'}
        elif task=='scientific_match':
            # Caller supplies the preregistered representation; do not invent a matching taxonomy.
            schema=request['matching_schema']
            for field in schema.get('required',[]):
                if field not in result:errors.append('Missing matching field: '+field)
            if not schema.get('required'):errors.append('Matching schema must declare required fields')
            judgments=result.get('component_judgments')
            sources={kind:{s['section_id']:s['text'] for s in record['source_sections']} for kind,record in request['matching_records'].items()}
            if not isinstance(judgments,list):errors.append('component_judgments must be an array')
            else:
                for row in judgments:
                    if row.get('judgment') not in {'equivalent','partially_overlapping','different','insufficient_information'}:errors.append('Invalid scientific match judgment')
                    if not row.get('reason'):errors.append('Scientific match needs evidence reasoning')
                    if row.get('component') not in PRIMARY_COMPONENTS:errors.append('Unknown component judgment')
                    for kind in ('target','candidate'):
                        evidence=row.get(kind+'_evidence',[])
                        if row.get('judgment')!='insufficient_information' and not evidence:errors.append('Scientific match requires evidence on both records')
                        for quote in evidence:errors.extend(validate_evidence(quote,sources[kind],kind+' match'))
                if {row.get('component') for row in judgments}!=set(PRIMARY_COMPONENTS) or len(judgments)!=len(PRIMARY_COMPONENTS):
                    errors.append('Matching must cover each primary component exactly once')
            linked=result.get('linked_contribution_judgment')
            if not isinstance(linked,dict) or linked.get('judgment') not in {'equivalent','partially_overlapping','different','insufficient_information'} or not linked.get('reason'):
                errors.append('Missing/invalid linked-contribution judgment')
            result['verification']={'structural_valid':not errors,'errors':errors,'scientific_validation':'awaiting_external_validation'}
        else:errors.append('Unknown measurement task')
    except (KeyError,TypeError,AttributeError) as exc:raise ResponseValidationError('Malformed measurement schema') from exc
    if errors:raise ResponseValidationError('; '.join(errors))
    result['measurement_input_hash']=request['input_hash']
    return result
