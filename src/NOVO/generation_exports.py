"""Accepted generation records -> explicit, provenance-preserving measurement inputs.

Never traverse attempts to pick text. Callers pass JobStore.export() records and
explicitly select run/model versions before combining runs.
"""
from copy import deepcopy


def build_analysis_records(records, human_proposals):
    humans = {p['proposal_uid']:p for p in human_proposals}
    proposals, reviews, proposal_inputs, review_inputs = [], [], [], []
    seen_ids, seen_slots = set(), set()
    for r in records:
        required = ('run_id','job_id','task','call_id','model','condition','slot_index','replicate_id','attempt_id','output')
        if any(k not in r for k in required):
            raise ValueError('Expected accepted generation export with provenance')
        record_id = 'novo:generated:' + r['job_id']
        slot = tuple(r.get(k) for k in ('call_id','model','condition','target_id','replicate_id','slot_index'))
        if record_id in seen_ids or slot in seen_slots:
            raise ValueError('Duplicate output/logical slot; explicitly select one run version')
        seen_ids.add(record_id); seen_slots.add(slot)
        meta = {k:deepcopy(r.get(k)) for k in ('run_id','job_id','attempt_id','call_id','model','condition','target_id','slot_index','replicate_id','request_hash','response_hash','returned_model','provider_request_id','usage','prompt_version','template_hash')}
        meta.update(record_id=record_id, origin='AI', scientific_validation='pending')
        o = r['output']
        if r['task']=='proposal':
            sections = deepcopy(o['sections'])
            row = {**meta,'proposal_uid':record_id,'title':o['title'],'sections':sections,
                   'administrative_metadata':{k:deepcopy(o.get(k)) for k in ('resource_assumptions','completion_flags','cited_source_ids')}}
            proposals.append(row)
            proposal_inputs.append({'record_id':record_id,'call_id':r['call_id'],'sections':sections})
        elif r['task']=='review':
            target = humans.get(r.get('target_id'))
            if target is None or str(target['call_id']) != str(r['call_id']):
                raise ValueError('Review target is missing or belongs to a different call')
            sections = deepcopy(target['admissible_dossier']['sections'])
            review_sections = [{'section_id':'assessment_text','heading':'Scientific assessment','text':o['assessment_text']}]
            reviews.append({**meta,'review_uid':record_id,'proposal_uid':r['target_id'],
                            'assessment_text':o['assessment_text'],'review_sections':review_sections,
                            'administrative_metadata':{k:deepcopy(o.get(k)) for k in ('criterion_scores','overall_score','score_unavailable_reason','dossier_limitations')}})
            review_inputs.append({'record_id':record_id,'call_id':r['call_id'],'proposal_uid':r['target_id'],
                                  'review_sections':review_sections,'proposal_sections':sections,
                                  'preparation_status':'requires_target_component_record'})
        else:
            raise ValueError('Only proposal/review generation records are supported')
    return {'proposals':proposals,'reviews':reviews,'proposal_component_inputs':proposal_inputs,
            'review_claim_inputs_pending_components':review_inputs}
