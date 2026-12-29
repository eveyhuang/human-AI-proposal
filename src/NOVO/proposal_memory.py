"""Bounded, source-linked generation memory; not a measurement representation."""
import json
import random
from .provenance import canonical_hash

LEGACY_POLICY = {'version':'compact_all_predecessors_v1','max_proposals':20,
          'target_min_words':150,'max_words':250,'max_serialized_bytes':6000}
POLICY = {'version':'compact_random_predecessors_v2','max_memory_proposals':20,
          'sampling_seed':20261120,'sampling':'uniform_without_replacement_per_step',
          'target_min_words':150,'max_words':250,'max_serialized_bytes':6000}

def supported(policy):
    return policy == POLICY or policy == LEGACY_POLICY

def history_count(policy, predecessor_count):
    return min(predecessor_count, policy['max_memory_proposals']) if policy == POLICY else predecessor_count

def select_history(job, policy):
    """Sample all earlier slots uniformly; freeze order and identities in request."""
    predecessors = job['dependencies']
    if policy != POLICY:
        return list(predecessors), None
    seed = canonical_hash([policy['sampling_seed'], job['job_id'], 'proposal_memory_v2'])
    indices = sorted(random.Random(seed).sample(range(len(predecessors)), history_count(policy, len(predecessors))))
    selected = [predecessors[i] for i in indices]
    return selected, {'policy_version':policy['version'], 'base_seed':policy['sampling_seed'],
                      'step_seed':seed, 'eligible_predecessor_count':len(predecessors),
                      'selected_job_ids':selected, 'sampling':policy['sampling']}

def validate_memory(proposal, policy):
    card=proposal.get('memory_summary')
    if not isinstance(card,dict) or not isinstance(card.get('text'),str) or not card['text'].strip():
        raise ValueError('A compact scientific memory_summary is required')
    if len(card['text'].split())>policy['max_words']:
        raise ValueError('Memory summary exceeds hard word limit')
    quotes=card.get('source_quotes')
    if not isinstance(quotes,list) or not 1<=len(quotes)<=3:
        raise ValueError('Memory summary needs 1–3 exact source quotes')
    sources={s['section_id']:s['text'] for s in proposal['sections']}
    for q in quotes:
        if not isinstance(q,dict) or not isinstance(q.get('quote'),str) or not 1<=len(q['quote'])<=300:
            raise ValueError('Memory source quote must contain 1–300 characters')
        if q.get('section_id') not in sources or q['quote'] not in sources[q['section_id']]:
            raise ValueError('Memory quote is not in its proposal section')
    # Whitelist only the title, summary and evidence; never forward full sections.
    memory={'title':proposal['title'],'summary':card['text'],
            'source_quotes':[{'section_id':q['section_id'],'quote':q['quote']} for q in quotes]}
    if len(json.dumps(memory,ensure_ascii=False,sort_keys=True,indent=2).encode())>policy['max_serialized_bytes']:
        raise ValueError('Memory card exceeds frozen serialized byte bound')
    return memory
