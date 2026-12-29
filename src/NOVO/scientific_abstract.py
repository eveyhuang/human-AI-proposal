"""Source-linked P05 abstracts; deterministic checks do not certify semantics."""
import copy


def abstract_schema(base):
    schema=copy.deepcopy(base)
    schema['schema_version']='novo_components_abstract_v1'
    schema['optional_components'].append('other_scientific_details')
    schema['scientific_abstract']={
        'sentences':[{'text':'source-faithful sentence','source_item_ids':['extracted item ID']}],
        'omitted_items':[{'item_id':'extracted item ID','reason':'why omitted'}],
        'citations':[{'section_id':'source ID','quote':'literal citation exactly as supplied'}],
        'unresolved':[]}
    return schema


def validate_abstract(record,sections,policy):
    from .scientific_components import validate_evidence
    errors=[];obj=record.get('scientific_abstract')
    if not isinstance(obj,dict):return ['Missing scientific_abstract']
    if any(not isinstance(obj.get(k),list) for k in ('sentences','omitted_items','citations','unresolved')):
        return ['Abstract arrays are required']
    ids={i['item_id'] for c in record['components'].values() for i in c.get('items',[])}
    included=set();omitted=[];texts=[]
    for sentence in obj['sentences']:
        text=sentence.get('text');refs=sentence.get('source_item_ids')
        if not isinstance(text,str) or not text.strip():errors.append('Empty abstract sentence')
        else:texts.append(text.strip())
        if not isinstance(refs,list) or not refs or any(not isinstance(x,str) for x in refs):errors.append('Abstract sentence needs item IDs')
        elif not set(refs)<=ids:errors.append('Unknown abstract source-item ID')
        else:included.update(refs)
    for item in obj['omitted_items']:
        if item.get('item_id') not in ids or not isinstance(item.get('reason'),str) or not item['reason'].strip():
            errors.append('Invalid omitted item/reason')
        omitted.append(item.get('item_id'))
    if len(omitted)!=len(set(omitted)) or included&set(omitted):errors.append('Duplicate or conflicting omission entry')
    if included|set(omitted)!=ids:errors.append('Abstract coverage ledger must account for all items')
    if not texts:errors.append('Empty abstract')
    sources={s['section_id']:s['text'] for s in sections}
    for citation in obj['citations']:errors.extend(validate_evidence(citation,sources,'citation'))
    text=' '.join(texts);words=len(text.split())
    obj['text']=text;obj['word_count']=words
    obj['length_status']='within_target' if policy['target_min_words']<=words<=policy['target_max_words'] else 'outside_target_retained'
    # Length is descriptive: never retry a scientifically usable text for brevity.
    obj['coverage_status']='source_ids_accounted' if not errors else 'invalid'
    return errors
