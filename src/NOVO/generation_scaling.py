"""Finite-budget accumulation; sequential deployment uses actual prefixes."""
import random
from .novo_contracts import ContractError, validate_unique
from .idea_census import frequency_spectrum


def accumulation_curve(proposals, incidence, *, checkpoints, condition, target_count=None, target_vendi=None, vendi_fn=None,
                       heldout_human_idea_ids=None, attempts_by_checkpoint=None):
    validate_unique(proposals,"proposal_uid","generation stream")
    if not proposals: raise ContractError("No generated proposals")
    if condition not in ('G-independent','G-persona','G-sequential-different'): raise ContractError("Unknown generation condition")
    if any(row.get('condition',condition)!=condition for row in proposals): raise ContractError("Mixed conditions in generation stream")
    if len({str(row['call_id']) for row in proposals})!=1: raise ContractError("Scaling operates within a call")
    for key in ('model','replicate_id'):
        if len({row.get(key) for row in proposals})>1: raise ContractError(f"Do not mix {key} in a stream")
    if condition=='G-sequential-different':
        if len({row.get('chain_id') for row in proposals})!=1 or not proposals[0].get('chain_id'):
            raise ContractError("Sequential curve needs exactly one identified chain")
        orders=[row.get('order',row.get('slot_id')) for row in proposals]
        if orders!=list(range(1,len(proposals)+1)): raise ContractError("Sequential deployment must use complete chronological prefixes")
    if not checkpoints or any(type(m)is not int or m<1 or m>len(proposals) for m in checkpoints):
        raise ContractError("Checkpoints must be measured prefix sizes within finite budget")
    rows=[]
    for m in sorted(set(checkpoints)):
        prefix=proposals[:m];ids=[row['proposal_uid'] for row in prefix]
        census=frequency_spectrum(incidence,ids,unresolved='error')
        vs=vendi_fn(ids) if vendi_fn else None
        known_cost=all(row.get('cost') is not None for row in prefix)
        human_types=set(heldout_human_idea_ids) if heldout_human_idea_ids is not None else None
        attempts=(attempts_by_checkpoint or {}).get(m)
        if attempts is not None and (type(attempts)is not int or attempts<m):
            raise ContractError("Recorded attempt count cannot be smaller than accepted count")
        rows.append({'m':m,'condition':condition,'proposal_ids':ids,'D':census['D'],'vendi':vs,
                     'reaches_count_target':None if target_count is None else census['D']>=target_count,
                     'reaches_vendi_target':None if target_vendi is None or vs is None else vs>=target_vendi,
                     'heldout_human_type_coverage':len(human_types & set(census['type_frequencies']))/len(human_types) if human_types else None,
                     'attempt_count':attempts,'accepted_yield':m/attempts if attempts else None,
                     'cumulative_cost':sum(row['cost'] for row in prefix) if known_cost else None})
    def crossing(field):
        hits=[row['m'] for row in rows if row[field] is True]
        first=min(hits) if hits else None
        measured=any(row[field] is not None for row in rows)
        return {'first_measured_crossing':first,'remains_above_at_later_checkpoints':
                all(row[field] is True for row in rows if row['m']>=first) if first is not None else None,
                'status':'crossed' if first is not None else ('not_reached_within_measured_budget' if measured else 'not_evaluated')}
    return {'curve':rows,'max_measured_m':max(checkpoints),'count_crossing':crossing('reaches_count_target'),
            'vendi_crossing':crossing('reaches_vendi_target')}


def rarefaction_orders(proposals, *, draws, seed, condition):
    if condition=='G-sequential-different': raise ContractError("Shuffling P03 is not a deployment trajectory; use chronological prefixes")
    if type(draws)is not int or draws<1: raise ContractError("draws must be positive")
    rng=random.Random(seed)
    orders=[]
    for _ in range(draws):
        rows=list(proposals);rng.shuffle(rows);orders.append(rows)
    return orders
