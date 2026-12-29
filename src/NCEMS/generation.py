"""NCEMS one-pass schedules; planning never dispatches a provider request."""
from __future__ import annotations
import copy
import re
from pathlib import Path
from collections import Counter
from NOVO.artifacts import digest
from NOVO.ai_models_interface import MODEL_REGISTRY, validate_settings, validate_response as shared_validate
from NOVO.proposal_generation import _request, build_request as _build_proposal_request
from NOVO.prompt_templates import PromptManager
from NOVO.proposal_memory import POLICY

PROPOSAL_CONDITIONS = ('G-independent', 'G-sequential-different', 'G-persona')
REVIEW_CONDITIONS = ('R-independent', 'R-focus-diverse', 'R-persona')
MODELS = ('gpt-5.6-sol', 'claude-opus-5-5', 'gemini-4-carbon')
PACKET_FIELDS = ('scientific_scope','permitted_project_types','language','required_sections','length_limits',
                 'evaluation_criteria','score_scale','score_anchors','criterion_weights','future_data_collection','instruction_provenance')

def persona_source_ids(payload):
    """Only PMIDs in the actual supplied profile qualify, with a standard alias."""
    ids=set()
    profile=payload.get('SANITIZED_PERSONA_PROFILE',{})
    for member in profile.get('members',[]):
        for paper in member.get('publication_evidence',[]):
            value=str(paper.get('pmid','')).strip()
            match=re.fullmatch(r'(?:PMID:\s*)?([0-9]+)',value,re.IGNORECASE)
            if match:ids.update((match[1],'PMID:'+match[1]))
    return sorted(ids)


def _job(config,task,call_id,condition,model,target,slot,replicate,request,dependencies=()):
    identity = dict(study='NCEMS',run_id=config['run_id'],task=task,call_id=str(call_id),condition=condition,
                    model=model,target_id=target,slot_index=slot,replicate_id=replicate)
    return {**identity,'job_id':'ncems-'+digest(identity)[:32],'dependencies':list(dependencies),'request':request,
            'provider':MODEL_REGISTRY[model]['provider'],
            'execution_route':'standard' if condition in {'G-sequential-different','R-focus-diverse'} else 'batch'}


def _profile(bundle, config, task, target, slot):
    assignments = bundle.get('persona_assignments',config.get('persona_assignments',[]))
    profiles = bundle.get('profiles',bundle.get('persona_profiles',config.get('persona_profiles',{})))
    if isinstance(assignments,dict): assignments=assignments.get('assignments',[])
    rows=[r for r in assignments if r.get('task')==task and r.get('slot_index',r.get('slot_id',r.get('slot')))==slot
          and (task=='proposal' or r.get('proposal_uid',r.get('target_id'))==target)]
    if len(rows)!=1: raise ValueError('Missing or ambiguous sanitized persona assignment')
    row=rows[0]
    if task=='review':
        panel=[r for r in assignments if r.get('task')=='review' and r.get('proposal_uid',r.get('target_id'))==target]
        ids=[r.get('persona_id',r.get('profile_id')) for r in panel]
        known=[x for x in ids if x is not None]
        if len(known)!=len(set(known)):raise ValueError('Reviewer personas must be distinct within a panel')
        chosen=row.get('persona_id',row.get('profile_id'))
        sources=list(profiles.values()) if isinstance(profiles,dict) else profiles
        source=next((p for p in sources if p.get('persona_id',p.get('profile_id'))==chosen),{}) if chosen else {}
        if source.get('source_target_uid')==target:raise ValueError('Target applicant team cannot review its own proposal')
    if row.get('eligible') is False or row.get('blocked_reason'): raise ValueError(row.get('blocked_reason') or ', '.join(row.get('reasons',[])) or 'Persona evidence unavailable')
    payload=row.get('payload',row.get('sanitized_profile',row.get('profile')))
    if payload is None:
        source=profiles.get(row.get('persona_id',row.get('profile_id')),{}) if isinstance(profiles,dict) else next((p for p in profiles if p.get('persona_id',p.get('profile_id'))==row.get('persona_id',row.get('profile_id'))), {})
        payload=source.get('payload',source.get('sanitized_profile'))
    if not isinstance(payload,dict) or not payload: raise ValueError('Sanitized persona payload unavailable')
    # Expertise sanitization belongs to NCEMS.personas; never pass admin IDs.
    forbidden={'proposal_uid','proposal_id','human_proposal_id','human_proposal_title','proposal_title','funding','ranking','team_id','persona_id'}
    def check(value):
        if isinstance(value,dict):
            if forbidden.intersection(value): raise ValueError('Administrative/target identity in persona payload')
            for v in value.values():check(v)
        elif isinstance(value,list):
            for v in value:check(v)
    check(payload)
    return copy.deepcopy(payload)


def plan(config, manifests):
    """Retain every scheduled slot, marking unresolved inputs rather than shrinking cells."""
    cfg=copy.deepcopy(config);bundle=manifests.get('records',manifests)
    if not cfg.get('run_id'):cfg['run_id']='planned'
    cfg.setdefault('proposal_memory_policy',copy.deepcopy(POLICY))
    root=Path(cfg.get('project_root',Path(__file__).resolve().parents[2]))
    cfg['prompt_root']=str(root/Path(cfg.get('prompt_root','prompts/ncems/v2_sequential_reviews')))
    models=cfg.get('models',list(MODELS))
    if len(models)!=3 or set(models)!=set(MODELS):raise ValueError('NCEMS requires exactly the three selected generation models')
    for model in models:validate_settings(model,cfg.get('provider_settings',{}).get(model,{}))
    replicates=cfg.get('replicate_count',1)
    if type(replicates) is not int or replicates<1:raise ValueError('Positive replicate_count required')
    conditions=cfg.get('enabled_proposal_conditions',list(PROPOSAL_CONDITIONS))
    rconditions=cfg.get('enabled_review_conditions',list(REVIEW_CONDITIONS))
    if set(conditions)!=set(PROPOSAL_CONDITIONS) or set(rconditions)!=set(REVIEW_CONDITIONS):raise ValueError('All three proposal and review conditions must remain enabled')
    calls=bundle.get('calls',[{'call_id':cfg.get('call_id','ncems_pooled'),'N_c':len(bundle.get('proposals',[]))}])
    if len(calls)!=1:raise ValueError('NCEMS is one analytical call')
    call=calls[0];call_id=call['call_id'];size=call.get('N_c',23)
    if type(size) is not int or size<1:raise ValueError('Positive native proposal size required')
    packet=bundle.get('call_packet',call.get('call_packet',call.get('packet',{})))
    packet=copy.deepcopy(packet)
    if 'required_sections' not in packet:
        packet['required_sections']=[{'section_id':x,'heading':x.replace('_',' ').title()} if isinstance(x,str) else x for x in packet.get('proposal_format',{}).get('sections',[])]
    packet.setdefault('evaluation_criteria',packet.get('rubric',[]))
    scoring=packet.get('scoring_policy',{})
    if 'score_scale' not in packet:
        values=scoring.get('overall_allowed_values',[])
        packet['score_scale']={'checked':packet.get('score_rules_verified',False),'allowed_values':values,
                               'unrateable_allowed':scoring.get('unrateable_allowed',False)}
    visible={k:copy.deepcopy(packet[k]) for k in PACKET_FIELDS if k in packet}
    visible['proposal_format']=packet.get('proposal_format',{})
    visible['scoring_policy']=scoring
    jobs=[];blocked=[]
    def append(task, condition, model, target, slot, replicate, dependencies, payload, prompt, metadata, error=None):
        request={}
        try:
            if error:raise ValueError(error)
            # Match Gemini Batch's JSON output constraint on standard sequential calls.
            if MODEL_REGISTRY[model]['provider']=='google':
                metadata={**metadata,'response_mime_type':'application/json'}
            request=_request(cfg,model,task,prompt,payload,**metadata)
        except (ValueError,KeyError,TypeError,OSError) as exc:error=str(exc)
        job=_job(cfg,task,call_id,condition,model,target,slot,replicate,request,dependencies)
        if error:
            job['blocked_reason']=error
            blocked.append({'job_id':job['job_id'],'task':task,'condition':condition,'target_id':target,'slot_index':slot,'reason':error})
        jobs.append(job)
        return job
    base={'CALL_PACKET':visible,'BACKGROUND_PACKET_OR_EMPTY':packet.get('background',''),'OUTPUT_LANGUAGE':packet.get('language','English'),
          'PROPOSAL_FORMAT_AND_LENGTH_RULES':{'sections':packet.get('required_sections',[]),'length_limits':packet.get('length_limits',{})}}
    for model in models:
        for condition in conditions:
            for replicate in range(1,replicates+1):
                history=[]
                for slot in range(1,size+1):
                    payload=copy.deepcopy(base);prompt='P01';error=None
                    if condition=='G-persona':
                        prompt='P02'
                        try:payload['SANITIZED_PERSONA_PROFILE']=_profile(bundle,cfg,'proposal',None,slot)
                        except ValueError as exc:error=str(exc)
                    if condition=='G-sequential-different' and slot>1:prompt='P03';payload['ORDERED_PREVIOUS_PROPOSALS']=[]
                    metadata={'expected_sections':packet.get('required_sections',[]),'allowed_source_ids':sorted(set(packet.get('allowed_source_ids',[]))|set(persona_source_ids(payload))),
                              'memory_policy':copy.deepcopy(cfg['proposal_memory_policy']),'history_pending':condition=='G-sequential-different' and slot>1}
                    job=append('proposal',condition,model,None,slot,replicate,history if condition=='G-sequential-different' else [],payload,prompt,metadata,error)
                    job.update(native_size=size,scheduled_set_size=size)
                    if condition=='G-sequential-different':job['chain_id']=digest([cfg['run_id'],model,condition,replicate])[:24]
                    history.append(job['job_id'])
    proposals={p['proposal_uid']:p for p in bundle.get('proposals',[])}
    panels=bundle.get('review_panels',[])
    criteria=packet.get('evaluation_criteria',[])
    if isinstance(criteria,dict):criteria=criteria.get('categories',list(criteria))
    criterion_ids=[x.get('criterion_id',x.get('id')) if isinstance(x,dict) else x for x in criteria]
    scale=packet.get('score_scale') or {};overall_allowed=scale.get('allowed_values',[])
    categories=scoring.get('category_allowed_values',overall_allowed)
    criterion_allowed={key:(categories.get(key,[]) if isinstance(categories,dict) else categories) for key in criterion_ids}
    allowed=sorted(set(overall_allowed).union(*(set(v) for v in criterion_allowed.values())))
    for panel in panels:
        target=panel['proposal_uid'];proposal=proposals.get(target,{});n=panel.get('R_i_text',panel.get('R_ci_text',0))
        if type(n) is not int or n<0:raise ValueError('Panel size must be a nonnegative integer')
        dossier=proposal.get('admissible_dossier',{})
        if isinstance(dossier,list):dossier={'sections':dossier,'title':proposal.get('title','')}
        dossier={k:copy.deepcopy(dossier[k]) for k in ('title','sections','limitations') if k in dossier}
        if not dossier.get('title') and proposal.get('title'):dossier['title']=proposal['title']
        for model in models:
            for condition in rconditions:
                for replicate in range(1,replicates+1):
                    review_history=[]
                    for slot in range(1,n+1):
                        review_packet={**visible,'background':packet.get('background','')}
                        payload={'CALL_PACKET':review_packet,'PROPOSAL_DOSSIER':dossier,'REVIEW_FORMAT_POLICY':cfg.get('review_format_policy',packet.get('review_format',{}))};prompt='P08';error=None
                        if not dossier.get('sections'):error='Complete scientific dossier unavailable'
                        if not overall_allowed or not all(criterion_allowed.values()) or scale.get('checked') is not True:
                            unresolved=packet.get('unresolved_inputs',[])
                            error='NCEMS scored-form policy unresolved: '+(', '.join(unresolved) if unresolved else 'explicit category/overall allowed values and checked scale required')
                        if condition=='R-persona':
                            prompt='P09'
                            try:payload['SANITIZED_REVIEWER_PROFILE']=_profile(bundle,cfg,'review',target,slot)
                            except ValueError as exc:error=str(exc)
                        elif condition=='R-focus-diverse':
                            if slot>1:
                                prompt='P13';payload['ORDERED_PREVIOUS_REVIEWS']=[]
                        sequential=condition=='R-focus-diverse'
                        job=append('review',condition,model,target,slot,replicate,review_history if sequential else [],payload,prompt,
                               {'criterion_ids':criterion_ids,'allowed_scores':allowed,'criterion_allowed_scores':criterion_allowed,
                                'overall_allowed_scores':overall_allowed,'required_scores':True,
                                'review_history_policy':'full_prior_reviews_v1' if sequential else None,
                                'history_pending':sequential and slot>1,'require_evaluation_focus':sequential and slot>1,
                                'unrateable_allowed':scale.get('unrateable_allowed',False)},error)
                        if sequential:
                            job['chain_id']=digest([cfg['run_id'],model,condition,target,replicate])[:24]
                            review_history.append(job['job_id'])
    counts=dict(Counter(j['task'] for j in jobs))
    return {'jobs':jobs,'blocked':blocked,'counts':{**counts,'total':len(jobs),'blocked':len(blocked)}}


planning_report=plan

def build_request(job,selected_outputs):
    if job.get('condition')!='R-focus-diverse':
        return _build_proposal_request(job,selected_outputs)
    request=copy.deepcopy(job['request'])
    if request.get('review_history_policy')!='full_prior_reviews_v1':
        raise ValueError('Frozen review uses an older focus protocol; create a new run for sequential reviews')
    dependencies=job['dependencies']
    if len(dependencies)!=job['slot_index']-1:raise ValueError('Sequential review chain is incomplete')
    history=[];hashes=[]
    for dependency in dependencies:
        if dependency not in selected_outputs:raise ValueError('Sequential review predecessor not selected: '+dependency)
        result=selected_outputs[dependency]
        if not isinstance(result,dict) or not result.get('assessment_text') or not isinstance(result.get('criterion_scores'),list):
            raise ValueError('Selected predecessor lacks a complete review')
        visible={k:copy.deepcopy(result[k]) for k in ('assessment_text','criterion_scores','overall_score',
                   'score_unavailable_reason','dossier_limitations','evaluation_focus') if k in result}
        history.append(visible);hashes.append({'job_id':dependency,'scientific_content_hash':digest(visible)})
    if dependencies:
        request['_payload']['ORDERED_PREVIOUS_REVIEWS']=history
        request.update(PromptManager(request['_prompt_root']).render('P13',request['_payload']))
    request.update(history_pending=False,history_hashes=hashes)
    request['input_token_bound']=len(request['prompt'].encode('utf-8'))
    request['input_hash']=digest({k:v for k,v in request.items() if not k.startswith('_') and k!='input_hash'})
    return request

def validate_response(request,response):
    # Frozen requests predating the PMID registry correction remain immutable.
    # Validate against evidence actually supplied, not arbitrary returned IDs.
    effective_request=copy.deepcopy(request)
    if request.get('task')=='proposal':
        effective_request['allowed_source_ids']=sorted(set(request.get('allowed_source_ids',[]))|set(persona_source_ids(request.get('_payload',{}))))
    result=shared_validate(effective_request,response)
    repairs=[]
    if request.get('task')=='proposal':
        restored=[x for x in result['cited_source_ids'] if x not in request.get('allowed_source_ids',[])]
        if restored:repairs.append({'kind':'supplied_persona_pmid_registry','source_ids':restored})
    if request.get('task')=='review':
        for item in result['criterion_scores']:
            permitted=request.get('criterion_allowed_scores',{}).get(item['criterion_id'],request.get('allowed_scores',[]))
            if item['score'] is not None and item['score'] not in permitted:
                raise ValueError('Criterion score outside its verified category scale')
        if result['overall_score'] is not None and result['overall_score'] not in request.get('overall_allowed_scores',request.get('allowed_scores',[])):
            raise ValueError('Overall score outside its verified overall scale')
    if request.get('task')=='review' and request.get('required_scores') and not request.get('unrateable_allowed'):
        if result.get('overall_score') is None or any(x.get('score') is None for x in result['criterion_scores']):
            raise ValueError('NCEMS requires criterion and overall numeric scores')
    if request.get('require_evaluation_focus'):
        if not isinstance(result.get('evaluation_focus'),str) or not result['evaluation_focus'].strip():
            raise ValueError('Sequential differentiated review requires a stated scientific evaluation focus')
    if request.get('task')=='proposal' and request.get('memory_policy'):
        first=result['sections'][0]
        words=list(re.finditer(r'\S+',first['text']))
        anchor=first['text'][words[0].start():words[min(7,len(words)-1)].end()]
        quotes=result['memory_summary']['source_quotes']
        if not any(q['section_id']==first['section_id'] and q['quote']==anchor for q in quotes):
            # A leading, verbatim 8/9-word quote differs only in count or final
            # punctuation. Replace metadata with the exact required source span;
            # never rewrite the summary or any scientific section.
            candidate=next((q for q in quotes if q['section_id']==first['section_id']
                            and first['text'].startswith(q['quote'])
                            and 8<=len(q['quote'].split())<=9
                            and (q['quote'].startswith(anchor) or
                                 (anchor.startswith(q['quote']) and not any(c.isalnum() for c in anchor[len(q['quote']):])))),None)
            if candidate is None:raise ValueError('Memory requires the first eight words of the first scientific section')
            repairs.append({'kind':'opening_eight_word_anchor','section_id':first['section_id'],'before':candidate['quote'],'after':anchor})
            candidate['quote']=anchor
            from NOVO.proposal_memory import validate_memory
            validate_memory(result,request['memory_policy'])
    if repairs:
        result['metadata_repairs']={'version':'ncems_metadata_repair_v1','changes':repairs,
                                    'scientific_sections_changed':False,'memory_summary_text_changed':False}
    return result
