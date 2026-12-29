from NOVO.ai_models_interface import ProviderError


def as_dict(value):
    if value is None: return {}
    if isinstance(value,dict): return value
    if hasattr(value,'model_dump'): return value.model_dump(mode='json')
    if hasattr(value,'to_dict'): return value.to_dict()
    return {}


def get(value,key,default=None):
    return value.get(key,default) if isinstance(value,dict) else getattr(value,key,default)


def normalize_error(exc):
    code=getattr(exc,'status_code',getattr(exc,'code',None))
    body=getattr(exc,'body',{}) or {}
    detail=body.get('error',body) if isinstance(body,dict) else {}
    reason=detail.get('code') if isinstance(detail,dict) else None
    exhausted=reason in {'credit_balance_exhausted','insufficient_quota','billing_hard_limit_reached'}
    uncertain = code is None
    # Exception bodies may echo user payloads; persist classification, not credentials/text.
    return ProviderError(f'{type(exc).__name__}: provider request failed (status={code})'+(f' [{reason}]' if exhausted else ''),
                         retryable=not exhausted and code in {429,500,502,503,504}, uncertain=uncertain, status_code=code)
