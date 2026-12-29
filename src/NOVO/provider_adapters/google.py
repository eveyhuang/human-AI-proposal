from .common import as_dict, get, normalize_error


def generate(request, *, client=None, timeout_seconds=120):
    if client is None:
        from google import genai
        # HttpOptions disables SDK retry multiplication; runtime owns retry accounting.
        from google.genai import types
        client=genai.Client(http_options=types.HttpOptions(timeout=int(timeout_seconds*1000),
            retry_options=types.HttpRetryOptions(attempts=1)))
    settings=request['settings']
    generation={'max_output_tokens':settings['max_output_tokens']}
    if settings.get('thinking_level'): generation['thinking_level']=settings['thinking_level']
    output_options={}
    if request.get('response_mime_type') is not None:
        if request['response_mime_type']!='application/json':
            raise ValueError('Unsupported explicit response MIME type')
        # Interactions uses response_format; response_mime_type is a
        # generateContent configuration field and is rejected at this endpoint.
        output_options['response_format']={'type':'text','mime_type':'application/json'}
    try:
        response=client.interactions.create(model=request['model'],input=request['prompt'],
                                             generation_config=generation,**output_options)
    except Exception as exc:
        raise normalize_error(exc) from exc
    raw_usage=as_dict(get(response,'usage'))
    usage={'input_tokens':raw_usage.get('total_input_tokens',raw_usage.get('input_tokens')),
           'output_tokens':raw_usage.get('total_output_tokens',raw_usage.get('output_tokens'))}
    # Interactions reports thought tokens separately from visible output tokens.
    # Budget accounting must include them, including incomplete responses.
    if raw_usage.get('total_thought_tokens') is not None:
        usage['reasoning_tokens']=raw_usage['total_thought_tokens']
        if usage['output_tokens'] is not None:
            usage['output_tokens']+=raw_usage['total_thought_tokens']
    if raw_usage.get('total_tokens') is not None:
        usage['total_tokens']=raw_usage['total_tokens']
    usage={k:v for k,v in usage.items() if v is not None}
    return {'raw_response':get(response,'output_text',''),'returned_model':get(response,'model'),
            'request_id':get(response,'id'),'usage':usage,'provider_usage':raw_usage,
            'finish_reason':get(response,'status','unknown'),'provider':'google',
            'provider_envelope':as_dict(response)}
