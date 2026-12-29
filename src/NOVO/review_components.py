"""Validate extracted reviewer claims without converting matches into truth."""
from __future__ import annotations
import copy
from .scientific_components import validate_evidence


def validate_review_claims(record: dict, review_sections: list[dict], proposal_item_ids=(), *, validate_mapping=True) -> dict:
    result = copy.deepcopy(record)
    sources = {s['section_id']: s['text'] for s in review_sections}
    allowed_items = set(proposal_item_ids)
    errors, seen = [], set()
    for claim in result.get('claims', []):
        uid = claim.get('claim_id')
        if not uid or uid in seen:
            errors.append('missing/duplicate claim ID')
        seen.add(uid)
        if claim.get('stance') not in {'strength', 'weakness', 'neutral', 'mixed'}:
            errors.append(f'{uid}: invalid stance')
        if not claim.get('appraisal_text', '').strip() or not claim.get('review_evidence'):
            errors.append(f'{uid}: appraisal/evidence missing')
        if not isinstance(claim.get('component_types', []), list) or any(not isinstance(v, str) for v in claim.get('component_types', [])):
            errors.append(f'{uid}: invalid component labels')
        for ev in claim.get('review_evidence', []):
            errors.extend(validate_evidence(ev, sources, str(uid)))
        if validate_mapping and not set(claim.get('target_item_ids', [])) <= allowed_items:
            errors.append(f'{uid}: unknown proposal target')
        if validate_mapping and claim.get('mapping_status') not in {'mapped', 'ambiguous', 'unmapped'}:
            errors.append(f'{uid}: missing/invalid mapping status')
    result['verification'] = {'structural_valid': not errors, 'errors': errors,
                              'recognition_validity': 'awaiting_external_validation'}
    return result


def appraisal_texts(checked: dict) -> dict:
    from .measurement_acceptance import accepted
    if not accepted(checked) and not checked.get('verification', {}).get('structural_valid'):
        raise ValueError('Unchecked review extraction')
    claims = checked.get('claims', [])
    result = {'whole': '\n'.join(c['appraisal_text'] for c in claims) or None}
    for stance in ('strength', 'weakness', 'neutral', 'mixed'):
        result[stance] = '\n'.join(c['appraisal_text'] for c in claims if c.get('stance') == stance) or None
    for component in sorted({v for c in claims for v in c.get('component_types', []) if isinstance(v,str)}):
        result[component] = '\n'.join(c['appraisal_text'] for c in claims if component in c.get('component_types', [])) or None
    return result
