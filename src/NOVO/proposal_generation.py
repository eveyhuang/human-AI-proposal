"""Frozen native-size schedules and full-history proposal request construction."""
import copy
import hashlib
import json
from pathlib import Path
from .ai_models_interface import MODEL_REGISTRY, validate_settings
from .call_packets import checked_packet
from .build_persona_cards import sanitize_persona
from .prompt_templates import PromptManager

CONDITIONS = ('G-independent','G-persona','G-sequential-different')
PACKET_FIELDS = ('scientific_scope','permitted_project_types','language','required_sections','length_limits',
                 'evaluation_criteria','score_scale','score_anchors','criterion_weights','future_data_collection',
                 'instruction_provenance')

class PlanningError(ValueError): pass

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def load_manifests(prepared_dir):
    root = Path(prepared_dir)
    result = {}
    for name in ('calls','proposals','call_packets'):
        path = root / (name + '.jsonl')
        if path.exists(): result[name] = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return result

def _bundle(manifests): return manifests.get('records',manifests)

def _load(config,key,default):
    value = config.get(key)
    if value is None: return default
    if isinstance(value,(list,dict)): return value
    path = Path(value)
    if not path.is_absolute(): path = Path(config.get('project_root','.')) / path
    return json.loads(path.read_text())

def _settings(config):
    if not config.get('run_id'): raise PlanningError('run_id is unresolved')
    if type(config.get('replicate_count')) is not int or config['replicate_count'] < 1:
        raise PlanningError('replicate_count must be a positive integer')
    models = config.get('models',[])
    if not models or len(set(models)) != len(models): raise PlanningError('Provide unique exact model IDs')
    return {m:validate_settings(m,config.get('provider_settings',{}).get(m,{})) for m in models}

def _packet(call,task='proposal'):
    packet = checked_packet(call.get('call_packet',{}),task=task)
    # Explicit whitelist: linkage, outcomes, original applicants/reviewers never enter a request.
    visible = {key:packet[key] for key in PACKET_FIELDS if key in packet}
    scale = packet.get('score_scale') or {}
    if not isinstance(scale,dict) or scale.get('checked') is not True:
        visible['score_scale'] = None
        visible.pop('score_anchors',None); visible.pop('criterion_weights',None)
    return packet, visible

def _persona_payloads(config,call,target,size,task):
    assignments = _load(config,'persona_assignments',[])
    if isinstance(assignments,dict): assignments = assignments.get('assignments',[])
    profiles = _load(config,'persona_profiles',{})
    selected = [r for r in assignments if str(r.get('call_id')) == str(call['call_id'])
                and r.get('task') == task and (task == 'proposal' or r.get('proposal_uid',r.get('target_id')) == target)]
    if len(selected) != size: raise PlanningError('Complete native-size persona assignment unavailable')
    by_slot = {r.get('slot_index',r.get('slot_id')):r for r in selected}
    if set(by_slot) != set(range(1,size+1)): raise PlanningError('Persona slots must be exactly 1..native size')
    ids = [r['persona_id'] for r in selected]
    if len(set(ids)) != size: raise PlanningError('Persona recycling is not permitted within a panel')
    deadline = call.get('deadline') or call.get('call_deadline') or call.get('call_packet',{}).get('deadline') or call.get('call_packet',{}).get('observed_deadline')
    payloads = {}
    for slot,row in by_slot.items():
        payload = sanitize_persona(profiles[row['persona_id']],call_deadline=deadline)
        payload.pop('persona_id',None)  # scientific payload only; assignment linkage remains outside prompt
        payloads[slot] = payload
    return payloads

def _request(config,model,task,prompt_id,payload,**metadata):
    settings = validate_settings(model,config['provider_settings'][model])
    rendered = PromptManager(config.get('prompt_root')).render(prompt_id,payload)
    request = {'model':model,'task':task,'settings':settings,'max_output_tokens':settings['max_output_tokens'],
               **rendered,**metadata,'_payload':payload,'_prompt_root':config.get('prompt_root')}
    request['input_token_bound'] = len(request['prompt'].encode('utf-8'))  # conservative byte bound, not tokenization
    request['token_bound_method'] = 'utf8_bytes_conservative_v1'
    request['input_hash'] = digest({k:v for k,v in request.items() if not k.startswith('_')})
    return request

def _job(config,task,call_id,condition,model,target,slot,replicate,request,dependencies=()):
    identity = {'study':config.get('study','NOVO'),'run_id':config['run_id'],'task':task,'call_id':str(call_id),
                'condition':condition,'model':model,'target_id':target,'slot_index':slot,'replicate_id':replicate}
    return {**identity,'job_id':'novo-'+digest(identity)[:32],'dependencies':list(dependencies),'request':request}

def planning_report(config,manifests):
    jobs,blocked = [],[]
    try: settings = _settings(config)
    except (ValueError,KeyError) as exc: return {'jobs':[],'blocked':[{'reason':str(exc),'scope':'configuration'}]}
    conditions = config.get('enabled_proposal_conditions',config.get('proposal_conditions',list(CONDITIONS)))
    if set(conditions)-set(CONDITIONS): raise PlanningError('Unknown proposal condition')
    for call in _bundle(manifests).get('calls',[]):
        call_id = str(call['call_id'])
        for condition in conditions:
            try:
                if call.get('generation_eligible') is not True: raise PlanningError('Call not scientifically generation eligible')
                size = call.get('N_c')
                if type(size) is not int or size < 1: raise PlanningError('N_c is unresolved/empty')
                memory_policy=config.get('proposal_memory_policy')
                if memory_policy:
                    from .proposal_memory import supported
                    if not supported(memory_policy):raise PlanningError('Unsupported compact memory policy')
                scheduled_size=min(size,memory_policy['max_proposals']) if memory_policy and 'max_proposals' in memory_policy and condition=='G-sequential-different' else size
                packet,visible = _packet(call)
                profiles = _persona_payloads(config,call,None,size,'proposal') if condition=='G-persona' else {}
                payload = {'CALL_PACKET':visible,'BACKGROUND_PACKET_OR_EMPTY':config.get('permitted_background',{}).get(call_id,''),
                           'OUTPUT_LANGUAGE':packet['language'],'PROPOSAL_FORMAT_AND_LENGTH_RULES':{'sections':packet['required_sections'],'length_limits':packet['length_limits']}}
                for model in settings:
                    for replicate in range(1,config['replicate_count']+1):
                        history = []
                        for slot in range(1,scheduled_size+1):
                            item = copy.deepcopy(payload)
                            prompt_id = 'P01'
                            if condition=='G-persona': prompt_id='P02'; item['SANITIZED_PERSONA_PROFILE']=profiles[slot]
                            if condition=='G-sequential-different' and slot>1:
                                prompt_id='P03'; item['ORDERED_PREVIOUS_PROPOSALS']=[]
                            request = _request(config,model,'proposal',prompt_id,item,expected_sections=packet['required_sections'],
                                               allowed_source_ids=packet.get('allowed_source_ids',[]),history_pending=bool(history and condition=='G-sequential-different'),
                                               **({'memory_policy':copy.deepcopy(memory_policy)} if memory_policy else {}))
                            job = _job(config,'proposal',call_id,condition,model,None,slot,replicate,request,
                                       history if condition=='G-sequential-different' else [])
                            jobs.append(job); history.append(job['job_id'])
                            job.update(native_size=size,scheduled_set_size=scheduled_size)
            except (ValueError,KeyError,TypeError) as exc:
                blocked.append({'call_id':call_id,'condition':condition,'reason':str(exc)})
    return {'jobs':jobs,'blocked':blocked}

def plan_jobs(config,manifests): return planning_report(config,manifests)['jobs']

def plan_generation_jobs(config,manifests):
    from .review_generation import plan_jobs as reviews
    return plan_jobs(config,manifests) + reviews(config,manifests)

def build_request(job,selected_outputs):
    """Require complete ancestry, then apply the explicitly frozen memory policy."""
    request = copy.deepcopy(job['request'])
    if job['condition']=='G-sequential-different' and job['slot_index']>1:
        history,hashes = [],[]
        if len(job['dependencies']) != job['slot_index']-1: raise PlanningError('Sequential chain is incomplete')
        for dependency in job['dependencies']:
            if dependency not in selected_outputs: raise PlanningError('Sequential predecessor not selected: '+dependency)
        from .proposal_memory import select_history
        dependencies, selection = select_history(job, request.get('memory_policy'))
        if selection is not None: request['history_selection'] = selection
        for dependency in dependencies:
            output = selected_outputs[dependency]
            if not isinstance(output,dict) or not output.get('sections') or not output.get('title'):
                raise PlanningError('Selected predecessor lacks complete scientific proposal')
            # Full proposal scientific text, without job IDs/model/administrative flags.
            if request.get('memory_policy'):
                from .proposal_memory import validate_memory
                science=validate_memory(output,request['memory_policy'])
            else:
                science = {key:output[key] for key in ('title','sections','resource_assumptions','cited_source_ids') if key in output}
            history.append(science); hashes.append({'job_id':dependency,'scientific_content_hash':digest(science)})
        request['_payload']['ORDERED_PREVIOUS_PROPOSALS'] = history
        rendered = PromptManager(request.get('_prompt_root')).render('P03',request['_payload'])
        request.update(rendered); request['history_pending']=False; request['history_hashes']=hashes
    request['input_token_bound']=len(request['prompt'].encode('utf-8'))
    request['input_hash']=digest({k:v for k,v in request.items() if not k.startswith('_') and k!='input_hash'})
    return request
