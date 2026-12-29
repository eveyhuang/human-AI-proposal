"""Conservative, offline JSON syntax repair for proposal generation responses.

Unlike permissive JSON parsers, this preserves prose before repairing container
punctuation. No generated replacement text, metadata or memory quotations.
"""
import collections
import hashlib
import json
import re

VERSION = 'novo_proposal_json_repair_v1'
FIELDS = re.compile(r'"(title|section_id|heading|text|quote)"\s*:\s*"')
VALUE_END = re.compile(r'"(?=\s*(?:,\s*"[A-Za-z_][A-Za-z_0-9]*"\s*:|}\s*(?:[,}\]]|$)|$))')
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|[{}\[\],:]')


def _hash(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _values(value):
    if isinstance(value, dict):
        for child in value.values(): yield from _values(child)
    elif isinstance(value, list):
        for child in value: yield from _values(child)
    elif isinstance(value, str): yield value


def repair_proposal_json(raw):
    """Return (object, audit), retaining raw-response hashes and every correction.

    Only recognized syntax defects are repaired; strict parsing/schema checks
    still follow. The caller must preserve the original response unchanged.
    """
    if not isinstance(raw, str): raise TypeError('Provider text must be a string')
    text = raw.strip(); changes = []; spans = []; duplicates = []
    def pairs(items):
        result = {}; overwritten = {}
        for key, value in items:
            if key in result:
                overwritten.setdefault(key, []).append(result[key]); duplicates.append(key)
            result[key] = value
        if overwritten: result['_novo_overwritten_values'] = overwritten
        return result
    if text.startswith('```json\n') and text.endswith('\n```'):
        text = text[8:-4].strip(); changes.append({'rule':'remove_markdown_wrapper'})
    try:
        result = json.loads(text, object_pairs_hook=pairs)
        return result, {'version':VERSION, 'syntax_repaired':False, 'changes':changes,
                        'protected_text_preserved':True, 'duplicate_keys_preserved':duplicates}
    except json.JSONDecodeError as exc:
        original_error = str(exc)
    duplicates.clear()

    # An interrupted document occasionally restarts verbatim with the same title.
    # Select only a unique, complete replacement object with that identical title;
    # preserve the incomplete prefix verbatim in the audit, never concatenate it.
    starts = list(re.finditer(r'\{\s*"title"\s*:', text))
    if len(starts) > 1:
        decoder = json.JSONDecoder()
        def title_at(start):
            return decoder.raw_decode(text[start.end():].lstrip())[0]
        first_title = title_at(starts[0])
        candidates = []
        for start in starts[1:]:
            if title_at(start) != first_title: continue
            try:
                candidate, audit = repair_proposal_json(text[start.start():])
                required = {'title','sections','completion_flags','resource_assumptions','cited_source_ids','memory_summary'}
                if isinstance(candidate,dict) and required <= candidate.keys(): candidates.append((start,candidate,audit))
            except (ValueError, TypeError): continue
        if len(candidates) == 1:
            start, result, audit = candidates[0]
            audit = {**audit, 'syntax_repaired':True, 'original_error':original_error,
                     'raw_sha256':_hash(raw), 'changes':[
                         {'rule':'retain_interrupted_same_title_prefix', 'before':text[:start.start()], 'after':''},
                         *audit['changes']]}
            return result, audit
        raise ValueError('Ambiguous restarted proposal JSON; original text retained')

    # A non-JSON prefix or stray token outside the closed scientific-text value
    # is recorded verbatim; it is never silently appended to the scientific prose.
    if not text.startswith('{'):
        match = re.match(r'([^{}]{1,20})(?=\{\s*"title"\s*:)', text)
        if match:
            changes.append({'rule':'retain_non_json_prefix', 'before':match[1], 'after':''})
            text = text[match.end():]
    stray = re.compile(r'"(\s+[\u0900-\u097F]+)(?=\s*}\s*]\s*,\s*"completion_flags"\s*:)')
    def remove_stray(match):
        changes.append({'rule':'retain_stray_outside_string_token', 'position':match.start()+1,
                        'before':match[1], 'after':''})
        return '"'
    text = stray.sub(remove_stray, text)

    # Protect source-bearing string values before touching braces or commas.
    pos = 0
    while (match := FIELDS.search(text, pos)):
        start = match.end(); end = None
        for candidate in VALUE_END.finditer(text, start):
            k = candidate.start(); backslashes = 0
            while k and text[k-1] == '\\': backslashes += 1; k -= 1
            if backslashes % 2 == 0: end = candidate.start(); break
        if end is None: raise ValueError('No unambiguous closing boundary for '+match[1])
        body = text[start:end]; out = []; i = 0
        while i < len(body):
            char = body[i]; rule = None; width = 1
            if char == '"': replacement = '\\"'; rule = 'escape_inner_quote'
            elif char == '\\':
                following = body[i+1:i+2]
                if following and following in '"\\/bfnrt': replacement = body[i:i+2]; width = 2
                elif following == 'u' and re.fullmatch('[0-9a-fA-F]{4}', body[i+2:i+6]):
                    replacement = body[i:i+6]; width = 6
                else: replacement = '\\\\'; rule = 'escape_literal_backslash'
            elif ord(char) < 32: replacement = json.dumps(char)[1:-1]; rule = 'escape_control_character'
            else: replacement = char
            if rule: changes.append({'rule':rule, 'position':start+i, 'before':char, 'after':replacement})
            out.append(replacement); i += width
        fixed = ''.join(out); value = json.loads('"'+fixed+'"')
        spans.append((start,end,fixed,value)); pos = end+1
    for start,end,fixed,_ in reversed(spans): text = text[:start]+fixed+text[end:]

    # A stray null placeholder was emitted as an object member inside the section
    # array. Move the array delimiter, retaining the placeholder as root metadata.
    pattern = re.compile(r'(}\s*),(\s*"placeholder_check_removed"\s*:\s*null\s*)](?=\s*,\s*"completion_flags"\s*:)')
    def move_placeholder(match):
        replacement = match[1]+'],'+match[2]
        changes.append({'rule':'close_sections_before_root_placeholder', 'position':match.start(),
                        'before':match[0], 'after':replacement})
        return replacement
    text = pattern.sub(move_placeholder, text)

    # Only infer the missing sections-array delimiter at the known root metadata
    # transition and with the expected token nesting. Strings are skipped intact.
    stack = []
    for match in TOKEN.finditer(text):
        token = match[0]
        if token == '"completion_flags"' and text[match.end():].lstrip().startswith(':'):
            prefix = text[:match.start()].rstrip(); comma = len(prefix)-1
            if stack == ['{','['] and prefix.endswith(','):
                changes.append({'rule':'close_sections_array','position':comma,'before':'','after':']'})
                text = text[:comma]+']'+text[comma:]; break
        if token in ('{','['): stack.append(token)
        elif token in ('}',']') and stack: stack.pop()
    for _ in range(10):
        try:
            duplicates.clear(); result = json.loads(text, object_pairs_hook=pairs); break
        except json.JSONDecodeError as error:
            if error.msg == 'Extra data' and re.match(r',\s*"completion_flags"\s*:', text[error.pos:]):
                k = len(text[:error.pos].rstrip())-1
                if text[k] == '}':
                    changes.append({'rule':'remove_premature_root_close','position':k,'before':'}','after':''})
                    text = text[:k]+text[k+1:]; continue
            # Covers both CPython's newer explicit trailing-comma message and
            # older versions that point to the following closing bracket.
            k = error.pos
            if text[k:k+1] in (']','}'):
                k = len(text[:k].rstrip())-1
            if text[k:k+1] == ',' and re.match(r',\s*[\]}]', text[k:]):
                changes.append({'rule':'remove_trailing_comma','position':k,'before':',','after':''})
                text = text[:k]+text[k+1:]; continue
            raise ValueError('Unresolved proposal JSON syntax: '+str(error)) from error
    else: raise ValueError('Too many proposal JSON structural repairs')
    before = collections.Counter(span[3] for span in spans)
    after = collections.Counter(_values(result))
    if before-after: raise ValueError('Repair would lose a protected proposal string')
    return result, {'version':VERSION, 'syntax_repaired':True, 'original_error':original_error,
                    'raw_sha256':_hash(raw), 'repaired_json_sha256':_hash(text), 'changes':changes,
                    'protected_text_preserved':True, 'protected_value_count':len(spans),
                    'duplicate_keys_preserved':duplicates}
