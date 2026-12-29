from .common import as_dict, get, normalize_error


def generate(request, *, client=None, timeout_seconds=120):
    if client is None:
        from anthropic import Anthropic
        client=Anthropic(max_retries=0,timeout=timeout_seconds)
    settings=request['settings']
    kwargs={'model':request['model'],'messages':[{'role':'user','content':request['prompt']}],
            'max_tokens':settings['max_output_tokens']}
    if settings.get('effort'): kwargs['output_config']={'effort':settings['effort']}
    try:
        response=client.messages.create(**kwargs)
    except Exception as exc:
        raise normalize_error(exc) from exc
    text='\n'.join(get(block,'text','') for block in get(response,'content',[]) if get(block,'type')=='text')
    return {'raw_response':text,'returned_model':get(response,'model'),
            'request_id':get(response,'id'),'usage':as_dict(get(response,'usage')),
            'finish_reason':get(response,'stop_reason','unknown'),'provider':'anthropic',
            'provider_envelope':as_dict(response)}
