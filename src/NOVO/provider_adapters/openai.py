from .common import as_dict, get, normalize_error


def generate(request, *, client=None, timeout_seconds=120):
    if client is None:
        from openai import OpenAI
        client=OpenAI(max_retries=0,timeout=timeout_seconds)
    settings=request['settings']
    kwargs={'model':request['model'],'input':request['prompt'],
            'max_output_tokens':settings['max_output_tokens'],'store':False,
            'truncation':'disabled'}
    if settings.get('reasoning_effort'):
        kwargs['reasoning']={'effort':settings['reasoning_effort']}
    try:
        response=client.responses.create(**kwargs)
    except Exception as exc:
        raise normalize_error(exc) from exc
    usage=as_dict(get(response,'usage'))
    status=get(response,'status')
    finish='completed' if status=='completed' else status or 'unknown'
    if status=='incomplete': finish=get(get(response,'incomplete_details',{}),'reason','incomplete')
    return {'raw_response':get(response,'output_text',''),'returned_model':get(response,'model'),
            'request_id':get(response,'id'),'usage':usage,'finish_reason':finish,
            'provider':'openai','provider_envelope':as_dict(response)}
