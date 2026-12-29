"""Native review panel schedules, with fixed expertise/focus assignments across models."""
from .proposal_generation import (_settings,_bundle,_load,_packet,_persona_payloads,_request,_job,
                                  PlanningError,build_request)
from .review_focus import FOCUS_CATALOG

CONDITIONS = ('R-independent','R-persona','R-focus-diverse')

def _focus_payloads(config,call_id,target,size):
    document = _load(config,'review_focus_assignments',[])
    rows = document.get('assignments',[]) if isinstance(document,dict) else document
    catalog = _load(config,'review_focus_catalog',{})
    checked = catalog.get(str(call_id),{})
    if checked.get('checked') is not True: raise PlanningError('Call-applicable focus catalog is not checked')
    definitions = checked.get('focuses',{})
    selected = [r for r in rows if str(r.get('call_id'))==str(call_id) and r.get('proposal_uid',r.get('target_id'))==target]
    by_slot = {r.get('slot_index',r.get('slot_id')):r for r in selected}
    if len(selected)!=size or set(by_slot)!=set(range(1,size+1)): raise PlanningError('Focus assignment slots must equal native panel size')
    values=[]; result={}
    for slot,row in by_slot.items():
        focus=row['focus_id']
        if focus not in FOCUS_CATALOG or not definitions.get(focus): raise PlanningError('Unverified/inapplicable scientific focus')
        values.append(focus); result[slot]={'name':focus,'operational_definition':definitions[focus]}
    if len(set(values))<len(values) and not checked.get('allow_repeats',False): raise PlanningError('Focus repetition requires frozen policy')
    if len(set(values))!=min(size,len(definitions)):raise PlanningError('Focus panel must exhaust applicable distinct roles before repeating')
    counts=[values.count(focus) for focus in definitions]
    if max(counts)-min(counts)>1:raise PlanningError('Repeated focus roles must be balanced within the native panel')
    return result

def planning_report(config,manifests):
    jobs,blocked=[],[]
    try: settings=_settings(config)
    except (ValueError,KeyError) as exc: return {'jobs':[],'blocked':[{'reason':str(exc),'scope':'configuration'}]}
    bundle=_bundle(manifests); calls={str(c['call_id']):c for c in bundle.get('calls',[])}
    conditions=config.get('enabled_review_conditions',config.get('review_conditions',list(CONDITIONS)))
    if set(conditions)-set(CONDITIONS): raise PlanningError('Unknown review condition')
    for proposal in bundle.get('proposals',[]):
        call_id=str(proposal['call_id']); target=proposal['proposal_uid']
        for condition in conditions:
            try:
                if proposal.get('review_text_eligible') is not True: raise PlanningError('Target lacks eligible selected human review panel')
                size=proposal.get('R_ci',proposal.get('R_ci_text'))
                if type(size) is not int or size<1: raise PlanningError('R_ci is unresolved/empty')
                call=calls[call_id]; packet,visible=_packet(call,'review')
                original=proposal.get('admissible_dossier',proposal.get('dossier',{}))
                if not original.get('sections'): raise PlanningError('Complete admissible dossier is unavailable')
                dossier={'sections':[{k:s[k] for k in ('section_id','heading','text') if k in s} for s in original['sections']]}
                if original.get('title'): dossier['title']=original['title']
                if original.get('limitations'): dossier['limitations']=original['limitations']
                policy=config.get('review_format_policy')
                if policy is None: raise PlanningError('Review format/length policy is unresolved')
                profiles=_persona_payloads(config,call,target,size,'review') if condition=='R-persona' else {}
                focuses=_focus_payloads(config,call_id,target,size) if condition=='R-focus-diverse' else {}
                criteria=packet['evaluation_criteria']
                criterion_ids=[r['criterion_id'] for r in criteria] if isinstance(criteria,list) else list(criteria)
                scale=packet.get('score_scale') or {}
                scores=scale.get('allowed_values',[]) if isinstance(scale,dict) and scale.get('checked') is True else []
                for model in settings:
                    for replicate in range(1,config['replicate_count']+1):
                        for slot in range(1,size+1):
                            payload={'CALL_PACKET':visible,'PROPOSAL_DOSSIER':dossier,'REVIEW_FORMAT_POLICY':policy}; prompt_id='P08'
                            if condition=='R-persona': prompt_id='P09'; payload['SANITIZED_REVIEWER_PROFILE']=profiles[slot]
                            if condition=='R-focus-diverse': prompt_id='P13'; payload['FOCUS_NAME_AND_OPERATIONAL_DEFINITION']=focuses[slot]
                            request=_request(config,model,'review',prompt_id,payload,criterion_ids=criterion_ids,allowed_scores=scores)
                            jobs.append(_job(config,'review',call_id,condition,model,target,slot,replicate,request))
            except (ValueError,KeyError,TypeError) as exc:
                blocked.append({'call_id':call_id,'target_id':target,'condition':condition,'reason':str(exc)})
    return {'jobs':jobs,'blocked':blocked}

def plan_jobs(config,manifests): return planning_report(config,manifests)['jobs']
