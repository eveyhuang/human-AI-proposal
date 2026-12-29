"""User-authorized provisional acceptance of every returned measurement.

Acceptance is not validation. Scientific text is retained, not regenerated;
missing representations remain missing rather than being invented.
"""
import copy
from .json_repairs import repair_returned_json
from .scientific_components import PRIMARY_COMPONENTS

POLICY = 'accept_all_returned_v1'
VERSION = 'novo_measurement_acceptance_v3'
RESERVED = {'aims','links','claims','sentences','scientific_abstract','optional_components','components'}


def accepted(record):
    v=record.get('verification', {})
    return v.get('accepted_for_analysis') is True and v.get('acceptance_policy') == POLICY


def nodes(value, path=()):
    yield path, value
    if isinstance(value,dict):
        for key,child in value.items(): yield from nodes(child,path+(key,))
    elif isinstance(value,list):
        for i,child in enumerate(value): yield from nodes(child,path+(i,))


def texts(value, field):
    """Read only the explicitly named scientific field; never embed metadata."""
    if isinstance(value,str): return [value] if value.strip() else []
    if isinstance(value,list): return [s for item in value for s in texts(item,field)]
    if isinstance(value,dict):
        result=texts(value.get(field),field) if field in value else []
        result+=texts(value.get('_novo_overwritten_values',{}).get(field),field)
        return result
    return []


def normalize_returned_payload(payload, task):
    record=copy.deepcopy(payload) if isinstance(payload,dict) else {}
    transformations=[]
    if not isinstance(payload,dict): transformations.append('adapt_nonobject_root_without_discarding_payload')
    if task=='component_extraction':
        components={}; paths={}
        for path,node in nodes(payload):
            if not path or not isinstance(path[-1],str):continue
            name=path[-1]
            candidate=(name in PRIMARY_COMPONENTS or
                       (name not in RESERVED and isinstance(node,dict) and 'items' in node and 'status' in node))
            if not candidate or not isinstance(node,(dict,list)):continue
            item=copy.deepcopy(node) if isinstance(node,dict) else {'items':copy.deepcopy(node)}
            if isinstance(item.get('items'),dict): item['items']=[item['items']]
            if name in components:
                transformations.append('multiple_returned_component_nodes:'+name)
                components[name].setdefault('additional_returned_nodes',[]).append(item)
            else: components[name]=item
            paths.setdefault(name,[]).append(list(path))
            if path != ('components',name): transformations.append('adapt_component_location:'+str(path))
        record['components']=components
        if not isinstance(record.get('aims'),list):
            record['aims']=[copy.deepcopy(v) for _,v in nodes(payload) if isinstance(v,dict) and 'aim_id' in v and 'scientific_text' in v]
        component_text={}
        for name,c in components.items():
            values=texts(c.get('items',[]),'scientific_text')
            for additional in c.get('additional_returned_nodes',[]):values+=texts(additional.get('items',[]),'scientific_text')
            component_text[name]='\n'.join(values) or None
        abstracts=[v for p,v in nodes(payload) if p and p[-1]=='scientific_abstract']
        abstract=copy.deepcopy(abstracts[0]) if abstracts else None
        if isinstance(abstract,dict):
            prose=abstract.get('text')
            if not isinstance(prose,str) or not prose.strip():prose=' '.join(texts(abstract.get('sentences',[]),'text'))
            abstract['text']=prose or None
            abstract['word_count']=len(prose.split()) if prose else 0
        elif isinstance(abstract,(str,list)):
            prose=' '.join(texts(abstract,'text'));abstract={'text':prose or None,'word_count':len(prose.split()),'returned_form':abstract}
        else:abstract={'text':None,'word_count':0}
        record['scientific_abstract']=abstract
        record['analysis_views']={'components':component_text,'abstract':abstract['text']}
        record['representation_availability']={'component_texts':sum(bool(t) for t in component_text.values()),'abstract':bool(abstract['text'])}
    elif task=='review_extraction':
        claims=[copy.deepcopy(v) for _,v in nodes(payload) if isinstance(v,dict) and 'appraisal_text' in v]
        for c in claims:
            if not isinstance(c.get('appraisal_text'),str):c['appraisal_text']='\n'.join(texts(c.get('appraisal_text'),'appraisal_text'))
            if isinstance(c.get('component_types'),str):c['component_types']=[c['component_types']]
            elif not isinstance(c.get('component_types'),list):c['component_types']=[]
        record['claims']=claims
        record['analysis_views']={'whole':'\n'.join(c['appraisal_text'] for c in claims if c['appraisal_text']) or None}
        record['representation_availability']={'review_text':bool(record['analysis_views']['whole']),'claim_count':len(claims)}
    else:raise ValueError('Accept-all policy applies to P05/P10 measurements only')
    record['schema_adaptations']=transformations
    return record


def accept_payload(request,payload,*,repair=None):
    record=normalize_returned_payload(payload,request['task'])
    from .measurement_validation import validate_parts
    try:
        diagnostics=validate_parts(request,record)['verification']
    except (KeyError,TypeError,AttributeError,ValueError) as exc:
        diagnostics={'structural_valid':False,'errors':[type(exc).__name__+': '+str(exc)]}
    record['verification']={**diagnostics,'accepted_for_analysis':True,'acceptance_policy':POLICY,
        'acceptance_version':VERSION,'scientific_validation':'unverified','recognition_validity':'unverified'}
    record['measurement_input_hash']=request.get('input_hash')
    if repair:record['json_repair']=repair
    return record


def accept_response(request,response):
    raw=response.get('raw_response','')
    try:payload,repair=repair_returned_json(raw)
    except (ValueError,TypeError,RecursionError) as exc:
        payload={'unparsed_returned_text':raw}
        repair={'syntax_repaired':False,'unresolved_parse_error':str(exc),'raw_retained':True}
    record=accept_payload(request,payload,repair=repair)
    record['provider_finish_reason']=response.get('finish_reason')
    # Keep the complete parsed payload, including malformed-schema/extra fields.
    record['returned_payload']=payload
    return record
