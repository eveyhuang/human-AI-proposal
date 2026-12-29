"""Versioned, representation-specific validation and exact local locator repair.

Never modifies API responses. Missing or ambiguous evidence is not repaired.
Structural validity is not a scientific completeness/quality assessment.
"""
import copy
from .scientific_components import validate_components, validate_evidence
from .scientific_abstract import validate_abstract
from .review_components import validate_review_claims

VERSION = 'novo_measurement_validation_v2'


def repair_offsets(record, request):
    result = copy.deepcopy(record)
    repairs = []
    sources = {s['section_id']: s['text'] for s in request['source_sections']}
    proposal_sources = {s['section_id']: s['text'] for s in request.get('proposal_sections', [])}

    def visit(value, available, path):
        if isinstance(value, dict):
            quote = value.get('quote')
            text = available.get(value.get('section_id'))
            if isinstance(quote, str) and quote and text is not None and text.count(quote) == 1:
                start = text.find(quote); end = start + len(quote)
                if ('start' in value or 'end' in value) and (value.get('start'), value.get('end')) != (start, end):
                    repairs.append({'path': path, 'old_start': value.get('start'), 'old_end': value.get('end'),
                                    'start': start, 'end': end, 'rule': 'unique_exact_substring'})
                    value.update(start=start, end=end)
            for key, child in value.items():
                visit(child, proposal_sources if key == 'proposal_evidence' else available, path + '/' + key)
        elif isinstance(value, list):
            for i, child in enumerate(value): visit(child, available, path + '/' + str(i))
    visit(result, sources, '')
    return result, repairs


def validate_parts(request, record):
    """Return all independent validation outcomes, including failed parts."""
    result, repairs = repair_offsets(record, request)
    if not isinstance(result, dict): raise ValueError('Expected a JSON object')
    task = request['task']
    if task == 'component_extraction':
        try:
            result = validate_components(result, request['source_sections'])
            component_errors = list(result['verification']['errors'])
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            component_errors = ['Malformed component schema: ' + type(exc).__name__]
        abstract_errors = []
        if request.get('abstract_policy'):
            try: abstract_errors = validate_abstract(result, request['source_sections'], request['abstract_policy'])
            except (KeyError, TypeError, AttributeError, ValueError) as exc:
                abstract_errors = ['Malformed abstract schema: ' + type(exc).__name__]
        if component_errors: abstract_errors.append('Abstract source component record is invalid')
        abstract_valid = bool(request.get('abstract_policy')) and not abstract_errors
        result['verification'] = {'structural_valid': not component_errors, 'components_valid': not component_errors,
            'abstract_valid': abstract_valid, 'errors': component_errors, 'component_errors': component_errors,
            'abstract_errors': abstract_errors, 'scientific_validation': 'awaiting_external_validation'}
    elif task == 'review_extraction':
        if not all(isinstance(result.get(k), list) for k in ('claims', 'administrative_content', 'unresolved')):
            raise ValueError('Review extraction arrays required')
        try:
            result = validate_review_claims(result, request['source_sections'], validate_mapping=False)
            basic_errors = list(result['verification']['errors'])
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            basic_errors = ['Malformed review claim schema: ' + type(exc).__name__]
        comp = request.get('component_record')
        available = isinstance(comp, dict) and bool(request.get('proposal_sections'))
        allowed = {i['item_id'] for c in comp.get('components', {}).values() for i in c.get('items', [])} if available else set()
        sources = {s['section_id']: s['text'] for s in request.get('proposal_sections', [])}
        mapping_errors = []
        for claim in result['claims']:
            if not isinstance(claim, dict): continue
            errors = []
            refs = claim.get('target_item_ids', [])
            if not isinstance(refs, list) or any(not isinstance(i, str) for i in refs) or not set(refs) <= allowed:
                errors.append('Unknown/invalid proposal target')
            if claim.get('mapping_status') not in {'mapped', 'ambiguous', 'unmapped'}:
                errors.append('Invalid mapping status')
            evidence = claim.get('proposal_evidence', [])
            if not isinstance(evidence, list): errors.append('Invalid proposal evidence array')
            else:
                for ev in evidence:
                    if not isinstance(ev, dict): errors.append('Invalid proposal evidence object')
                    else: errors.extend(validate_evidence(ev, sources, 'proposal mapping'))
            claim['mapping_verification'] = {'available': available, 'structural_valid': available and not errors and not basic_errors,
                                             'errors': errors, 'recognition_validity': 'awaiting_external_validation'}
            mapping_errors.extend(errors)
        result['verification'] = {'structural_valid': not basic_errors, 'basic_valid': not basic_errors,
            'mapping_available': available, 'mapping_valid': available and not mapping_errors and not basic_errors,
            'errors': basic_errors, 'mapping_errors': mapping_errors,
            'recognition_validity': 'awaiting_external_validation'}
    else: raise ValueError('Unsupported split-validation task')
    result['verification']['validation_version'] = VERSION
    result['locator_repairs'] = repairs
    result['measurement_input_hash'] = request['input_hash']
    return result


def usable_abstract(record):
    from .measurement_acceptance import accepted
    if accepted(record):return bool(record.get('scientific_abstract',{}).get('text'))
    v = record.get('verification', {})
    return v.get('abstract_valid', v.get('structural_valid', False)) and bool(record.get('scientific_abstract', {}).get('text'))


def mapped_claims(record):
    """Exclude unavailable/invalid mappings from item-recognition analysis."""
    from .measurement_acceptance import accepted
    if accepted(record):return [c for c in record.get('claims',[]) if c.get('mapping_status')=='mapped' or c.get('target_item_ids')]
    if not record.get('verification', {}).get('structural_valid'): raise ValueError('Invalid basic review extraction')
    return [c for c in record.get('claims', []) if c.get('mapping_verification', {}).get('structural_valid')
            and c.get('mapping_status') == 'mapped']
