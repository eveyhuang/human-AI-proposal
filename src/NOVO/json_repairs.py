"""Local, logged JSON syntax repair. Never generates scientific prose."""
import collections
import json
import re

REPAIR_VERSION = 'novo_json_syntax_v1'
TEXT_FIELD = re.compile(r'"(scientific_text|appraisal_text|text|quote)"\s*:\s*("(?:\\.|[^"\\])*")')


def string_values(value):
    if isinstance(value, dict):
        for child in value.values(): yield from string_values(child)
    elif isinstance(value, list):
        for child in value: yield from string_values(child)
    elif isinstance(value, str): yield value


def repair_returned_json(raw):
    if not isinstance(raw, str): raise TypeError('Returned text must be a string')
    text = raw.strip(); changes = []; duplicate_keys=[]
    def retain_pairs(pairs):
        obj={}; overwritten={}
        for key,value in pairs:
            if key in obj:
                overwritten.setdefault(key,[]).append(obj[key]); duplicate_keys.append(key)
            obj[key]=value
        if overwritten: obj['_novo_overwritten_values']=overwritten
        return obj
    if text.startswith('```json\n') and text.endswith('\n```'):
        text = text[8:-4].strip(); changes.append({'rule':'remove_markdown_wrapper'})
    try:
        value = json.loads(text,object_pairs_hook=retain_pairs)
        return value, {'version':REPAIR_VERSION,'syntax_repaired':False,'changes':changes,'protected_text_preserved':True,'duplicate_keys_preserved':duplicate_keys}
    except json.JSONDecodeError as original:
        original_error = str(original)

    def substitute(pattern, replacement, rule):
        nonlocal text
        def apply(match):
            new = replacement(match) if callable(replacement) else match.expand(replacement)
            changes.append({'rule':rule,'position':match.start(),'before':match[0],'after':new})
            return new
        text = re.sub(pattern, apply, text)

    # Repair explicit schema identifiers/known string boundaries, not the prose.
    substitute(r'\{\s*"(aim_[^"\n]+)"\s*,',r'{"aim_id":"\1",','restore_aim_id_key')
    substitute(r'\{\s*"(claim_[^"\n]+)"\s*,',r'{"claim_id":"\1",','restore_claim_id_key')
    substitute(r'\{\s*"(item_[^"\n]+)"\s*,\s*"reason"',r'{"item_id":"\1","reason"','restore_omitted_item_key')
    substitute(r'("knowledge_status"\s*:\s*"[a-z_]+),\s*"scientific_text"',r'\1","scientific_text"','close_knowledge_status_quote')
    substitute(r'("quote"\s*:\s*"(?:\\.|[^"\\])*")(\s+)("section_id"\s*:)',r'\1,\2\3','restore_evidence_field_comma')
    substitute(r'"\s+(his|Noah|Ancients|Whittling down epistasis under confinement\.)"(?=\s*[,}\]])',
               '"','retain_stray_outside_string_fragment_in_repair_log')
    substitute(r'"\s+typographical_variance"\s*:',r'","typographical_variance":','restore_metadata_key_delimiter')
    substitute(r'"\s+backlog\s*:',r'","backlog":','restore_metadata_key_delimiter')
    # A parser-identified stray token after an array is outside a quoted value.
    # Keep it in the log rather than letting a permissive parser absorb the next key.
    for _ in range(8):
        try: json.loads(text);break
        except json.JSONDecodeError as error:
            token=re.match(r'(his(?=\s*[},])|[扇呈足](?=\s*[},]))',text[error.pos:])
            if error.msg!="Expecting ',' delimiter" or not token or not text[:error.pos].rstrip().endswith(']'):break
            changes.append({'rule':'retain_stray_array_separator_in_repair_log','position':error.pos,'before':token[0],'after':''})
            text=text[:error.pos]+text[error.pos+len(token[0]):]
    duplicate_keys.clear()
    try: value=json.loads(text,object_pairs_hook=retain_pairs); parser_log=[]
    except json.JSONDecodeError:
        from json_repair import repair_json
        value, parser_log=repair_json(text,return_objects=True,logging=True,ensure_ascii=False)

    before=collections.Counter(json.loads(m[2]) for m in TEXT_FIELD.finditer(raw))
    after=collections.Counter(string_values(value))
    missing=list((before-after).elements())
    return value, {'version':REPAIR_VERSION,'syntax_repaired':True,'original_error':original_error,
                   'changes':changes,'parser_log':parser_log,'parser':'json-repair==0.64.9',
                   'protected_text_preserved':not missing,'unplaced_original_text':missing,'duplicate_keys_preserved':duplicate_keys}
