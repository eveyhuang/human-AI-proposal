"""Exact-identity generation boundary. Importing this module is offline and SDK-free."""
import importlib
import json

MODEL_REGISTRY = {
    'gemini-3.8-flash': {'provider':'google','key_env':'GEMINI_API_KEY'},
    'gpt-5.6-sol': {'provider':'openai','key_env':'OPENAI_API_KEY'},
    'gpt-6.2-astra': {'provider':'openai','key_env':'OPENAI_API_KEY'},
    'gemini-4-carbon': {'provider':'google','key_env':'GEMINI_API_KEY'},
    'claude-fable-5-2': {'provider':'anthropic','key_env':'ANTHROPIC_API_KEY'},
    'claude-opus-5-5': {'provider':'anthropic','key_env':'ANTHROPIC_API_KEY'},
}
ALLOWED_SETTINGS = {
    'openai': {'max_output_tokens','reasoning_effort'},
    'google': {'max_output_tokens','thinking_level'},
    'anthropic': {'max_output_tokens','effort'},
}

class ModelConfigurationError(ValueError):
    pass

class ResponseValidationError(ValueError):
    retryable = True

class ModelIdentityError(ResponseValidationError):
    retryable = False

class ProviderError(RuntimeError):
    def __init__(self, message, *, retryable=False, uncertain=False, status_code=None):
        super().__init__(message)
        self.retryable, self.uncertain, self.status_code = retryable, uncertain, status_code
        self.ambiguous = uncertain


def validate_settings(model, settings):
    if model not in MODEL_REGISTRY:
        raise ModelConfigurationError(f'Unknown model ID; no aliases/substitution allowed: {model}')
    provider = MODEL_REGISTRY[model]['provider']
    unsupported = set(settings) - ALLOWED_SETTINGS[provider]
    if unsupported:
        raise ModelConfigurationError(f'Unsupported/unverified settings for {model}: {sorted(unsupported)}')
    maximum = settings.get('max_output_tokens')
    if not isinstance(maximum,int) or isinstance(maximum,bool) or maximum <= 0:
        raise ModelConfigurationError('A positive max_output_tokens is required')
    ranges = {'reasoning_effort':{'low','medium','high','xhigh','max'},
              'thinking_level':{'low','medium','high'}, 'effort':{'low','medium','high','max'}}
    for key,values in ranges.items():
        if key in settings and settings[key] not in values:
            raise ModelConfigurationError(f'Invalid {key}: {settings[key]}')
    return dict(settings)


def validate_response(request, response):
    """Technical/schema validation only; never rank scientific merit or novelty."""
    finish = str(response.get('finish_reason','')).lower()
    accept_all=request.get('measurement_acceptance_policy')=='accept_all_returned_v1' and request.get('task') in {'component_extraction','review_extraction'}
    if not accept_all and finish in {'length','max_tokens','max_output_tokens','incomplete','safety','refusal','error'}:
        raise ResponseValidationError(f'Incomplete/unusable response: {finish}')
    returned = response.get('returned_model')
    permitted = {request['model'], *request.get('allowed_returned_models',[])}
    if returned and returned not in permitted:
        raise ModelIdentityError('Returned model identity is not explicitly permitted')
    raw = response.get('raw_response')
    if not isinstance(raw,str):
        raise ResponseValidationError('raw_response must be the provider text')
    if accept_all:
        from .measurement_acceptance import accept_response
        return accept_response(request,response)
    # Markdown fence normalization is mechanical, explicitly not a second generation.
    normalized = raw.strip()
    if normalized.startswith('```json\n') and normalized.endswith('\n```'):
        normalized = normalized[8:-4].strip()
    try:
        result = json.loads(normalized)
    except (ValueError,TypeError) as exc:
        if request.get('task') != 'proposal':
            raise ResponseValidationError('Response is not one valid JSON object') from exc
        from .generation_json import repair_proposal_json
        try:
            result, repair = repair_proposal_json(raw)
        except (ValueError, TypeError) as repair_error:
            raise ResponseValidationError('Response JSON could not be repaired without ambiguity: '+str(repair_error)) from repair_error
        if isinstance(result, dict): result['json_repair'] = repair
    if not isinstance(result,dict):
        raise ResponseValidationError('Expected a JSON object')
    task = request.get('task')
    if task == 'proposal':
        required = {'title','sections','completion_flags','resource_assumptions','cited_source_ids'}
        if not required <= result.keys() or not isinstance(result.get('title'),str) or not result['title'].strip():
            raise ResponseValidationError('Missing proposal fields/title')
        sections = result['sections']
        if not isinstance(sections,list) or not sections:
            raise ResponseValidationError('Complete scientific sections are required')
        for section in sections:
            if not isinstance(section,dict) or any(not isinstance(section.get(k),str) or not section[k].strip() for k in ['section_id','heading','text']):
                raise ResponseValidationError('Invalid scientific section')
        ids = [x['section_id'] for x in sections]
        if len(set(ids)) != len(ids): raise ResponseValidationError('Duplicate section IDs')
        expected = request.get('expected_sections',[])
        if expected and ids != [x['section_id'] for x in expected]:
            raise ResponseValidationError('Sections do not match call-native order/IDs')
        for actual, spec in zip(sections,expected):
            if spec.get('heading') and actual['heading'] != spec['heading']:
                raise ResponseValidationError('Section heading differs from approved call format')
            # Only explicit hard call limits are technical constraints.
            if spec.get('max_words') is not None and len(actual['text'].split()) > spec['max_words']:
                raise ResponseValidationError('Section exceeds frozen hard word limit')
            if spec.get('max_characters') is not None and len(actual['text']) > spec['max_characters']:
                raise ResponseValidationError('Section exceeds frozen hard character limit')
        for key in ['completion_flags','resource_assumptions','cited_source_ids']:
            if not isinstance(result[key],list): raise ResponseValidationError(f'{key} must be an array')
        if any(x not in request.get('allowed_source_ids',[]) for x in result['cited_source_ids']):
            raise ResponseValidationError('Unregistered cited source ID')
        if request.get('memory_policy'):
            from .proposal_memory import validate_memory
            try: validate_memory(result,request['memory_policy'])
            except ValueError as exc: raise ResponseValidationError(str(exc)) from exc
    elif task == 'review':
        required = {'assessment_text','criterion_scores','overall_score','score_unavailable_reason','dossier_limitations'}
        if not required <= result.keys() or not isinstance(result.get('assessment_text'),str) or not result['assessment_text'].strip():
            raise ResponseValidationError('Missing review fields/text')
        if not isinstance(result['criterion_scores'],list) or not isinstance(result['dossier_limitations'],list):
            raise ResponseValidationError('Review score/limitation arrays required')
        scale = request.get('allowed_scores',[])
        criteria = request.get('criterion_ids',[])
        seen = set()
        for item in result['criterion_scores']:
            if not isinstance(item,dict) or not {'criterion_id','score','rationale'} <= item.keys():
                raise ResponseValidationError('Invalid criterion score entry')
            if item['criterion_id'] in seen or item['criterion_id'] not in criteria:
                raise ResponseValidationError('Unknown/duplicate criterion')
            seen.add(item['criterion_id'])
            if not isinstance(item['rationale'],str) or not item['rationale'].strip():
                raise ResponseValidationError('Criterion score/null needs rationale')
            if item['score'] is not None and (isinstance(item['score'],bool) or item['score'] not in scale):
                raise ResponseValidationError('Criterion score outside verified scale')
        if seen != set(criteria):
            raise ResponseValidationError('Each verified criterion needs one score or explicit null rationale')
        overall = result['overall_score']
        if overall is not None and (isinstance(overall,bool) or overall not in scale):
            raise ResponseValidationError('Overall score outside verified scale')
        if overall is None and not result['score_unavailable_reason']:
            raise ResponseValidationError('Null overall score requires reason')
    else:
        from .measurement_jobs import MEASUREMENT_TASKS, validate_measurement
        if task not in MEASUREMENT_TASKS:
            raise ResponseValidationError('Unsupported output schema/task: '+str(task))
        return validate_measurement(request,result)
    return result


def validate_request(request):
    from .workflow_policy import require_active_task
    require_active_task(request.get('task'))
    validate_settings(request['model'],request['settings'])
    from .measurement_jobs import MEASUREMENT_TASKS
    if request.get('task') not in {'proposal','review',*MEASUREMENT_TASKS}:
        raise ModelConfigurationError('Unsupported generation task')
    if request.get('history_pending'):
        raise ModelConfigurationError('Sequential history must be resolved before dispatch')
    if not isinstance(request.get('prompt'),str) or not request['prompt'].strip():
        raise ModelConfigurationError('Rendered prompt is required')
    if request.get('max_output_tokens') != request['settings']['max_output_tokens']:
        raise ModelConfigurationError('Conflicting output-token budget')
    return {'valid':True,'model':request['model'],'account_access_verified':False}


class AIModelsInterface:
    def __init__(self, *, live=False, clients=None, timeout_seconds=120):
        self.live, self.clients, self.timeout_seconds = live, clients or {}, timeout_seconds

    def generate(self, request):
        validate_request(request)
        if not self.live:
            raise ModelConfigurationError('Live provider dispatch is disabled')
        provider = MODEL_REGISTRY[request['model']]['provider']
        module = importlib.import_module(f'NOVO.provider_adapters.{provider}')
        return module.generate(request, client=self.clients.get(provider), timeout_seconds=request.get('timeout_seconds',self.timeout_seconds))

    @staticmethod
    def model_metadata(model):
        if model not in MODEL_REGISTRY: raise ModelConfigurationError(f'Unknown model: {model}')
        return {'model':model, **MODEL_REGISTRY[model], 'account_access_verified':False}
