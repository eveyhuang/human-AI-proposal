"""Source-grounded component validation; never generates missing scientific content."""
from __future__ import annotations
import copy
import hashlib
import json
from typing import Any

PRIMARY_COMPONENTS = ('research_question', 'hypothesis', 'methods', 'datasets', 'contribution')
STATUSES = {'present', 'not_stated', 'not_applicable', 'explicitly_absent', 'unresolved'}


def validate_components(record: dict, sections: list[dict]) -> dict:
    """Return a checked copy plus explicit errors; input quotes are not silently repaired."""
    checked = copy.deepcopy(record)
    errors: list[str] = []
    sources = {s['section_id']: s['text'] for s in sections}
    if len(sources) != len(sections):
        errors.append('duplicate source section IDs')
    components = checked.get('components', {})
    missing = set(PRIMARY_COMPONENTS) - set(components)
    errors.extend(f'missing component: {name}' for name in sorted(missing))
    aims = {a.get('aim_id') for a in checked.get('aims', [])}
    ids: set[str] = set()
    for name, component in components.items():
        status = component.get('status')
        if status not in STATUSES:
            errors.append(f'{name}: invalid status')
        items = component.get('items', [])
        if status == 'present' and not items:
            errors.append(f'{name}: present without items')
        if status in {'not_stated', 'not_applicable', 'explicitly_absent'} and items:
            errors.append(f'{name}: absent/inapplicable with items')
        for item in items:
            item_id = item.get('item_id')
            if not isinstance(item_id, str) or not item_id or item_id in ids:
                errors.append(f'{name}: missing/duplicate item ID')
            ids.add(item_id)
            if not isinstance(item.get('scientific_text'), str) or not item['scientific_text'].strip():
                errors.append(f'{item_id}: missing scientific text')
            if not set(item.get('aim_ids', [])) <= aims:
                errors.append(f'{item_id}: unknown aim')
            if item.get('knowledge_status') not in {'background', 'background_knowledge', 'preliminary_evidence', 'preliminary_results', 'proposed_work', 'prediction', 'predictions', 'intended_contribution', 'unresolved'}:
                errors.append(f'{item_id}: missing/invalid knowledge status')
            if not item.get('evidence'):
                errors.append(f'{item_id}: missing evidence')
            for evidence in item.get('evidence', []):
                errors.extend(validate_evidence(evidence, sources, str(item_id)))
    for link in checked.get('links', []):
        refs = []
        for key in ('source_item_id', 'target_item_id', 'from_item_id', 'to_item_id'):
            if key in link:
                refs.append(link[key])
        refs.extend(link.get('item_ids', []))
        if not refs or not set(refs) <= ids:
            errors.append('link has missing/unknown item references')
        if not link.get('evidence'):
            errors.append('link has no source evidence')
        for evidence in link.get('evidence', []):
            errors.extend(validate_evidence(evidence, sources, 'link'))
    checked['source_sections_hash'] = hashlib.sha256(json.dumps(sections, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    checked['verification'] = {'structural_valid': not errors, 'errors': errors,
                               'scientific_validation': 'awaiting_external_validation'}
    return checked


def validate_evidence(evidence: dict, sources: dict[str, str], label: str = '') -> list[str]:
    section_id, quote = evidence.get('section_id'), evidence.get('quote')
    text = sources.get(section_id)
    if text is None or not isinstance(quote, str) or not quote or quote not in text:
        return [f'{label}: evidence quote not in source']
    if 'start' in evidence or 'end' in evidence:
        start, end = evidence.get('start'), evidence.get('end')
        if (not isinstance(start, int) or not isinstance(end, int) or start < 0
                or end > len(text) or end <= start or text[start:end] != quote):
            return [f'{label}: evidence offsets do not match quote']
    else:
        positions, offset = [], 0
        while True:
            start = text.find(quote, offset)
            if start < 0:
                break
            positions.append(start)
            offset = start + 1
        if len(positions) != 1:
            return [f'{label}: ambiguous repeated quote needs checked offsets']
        evidence['start'], evidence['end'] = positions[0], positions[0] + len(quote)
    return []


def component_texts(checked: dict) -> dict[str, str | None]:
    from .measurement_acceptance import accepted
    if accepted(checked):return dict(checked.get('analysis_views',{}).get('components',{}))
    if not checked.get('verification', {}).get('structural_valid'):
        raise ValueError('Component record has not passed source/schema validation')
    result = {}
    for name, component in checked['components'].items():
        if component['status'] != 'present':
            result[name] = None
        else:
            result[name] = '\n'.join(item['scientific_text'] for item in component['items'])
    return result


def assemble_verified_whole(checked: dict, verified_whole_text: str | None = None) -> str:
    """Whole narrative needs its own coverage verification; concatenation loses relations."""
    component_texts(checked)
    if not verified_whole_text or not checked.get('whole_verification', {}).get('coverage_validated'):
        raise ValueError('Whole text requires verified coverage of all items AND their relationships')
    return verified_whole_text
