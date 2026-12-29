"""Average replicate effects within calls before family-cluster inference."""
from collections import defaultdict
from .diversity_inference import family_bootstrap


def average_replicates(rows):
    rows=list(rows)
    for key in ('model','condition','component','representation','endpoint','stance','encoder_key'):
        if len({r.get(key) for r in rows})>1:
            raise ValueError(f'Stratify {key} before averaging replicates')
    groups=defaultdict(list);families={}
    seen=set()
    for row in rows:
        if row.get('effect') is None: continue
        call=row['call_id'];family=row['family_id']
        if row.get('replicate_id') is not None:
            identity=(call,row['replicate_id'])
            if identity in seen: raise ValueError('Duplicate call replicate; average targets within call first')
            seen.add(identity)
        if call in families and families[call]!=family: raise ValueError('Call has conflicting family IDs')
        families[call]=family;groups[call].append(row['effect'])
    return [{'call_id':c,'family_id':families[c],'effect':sum(v)/len(v),'replicates':len(v)} for c,v in sorted(groups.items())]


def paired_condition_effects(left,right):
    a={r['call_id']:r for r in average_replicates(left)};b={r['call_id']:r for r in average_replicates(right)}
    rows=[]
    for call in sorted(a.keys() & b.keys()):
        if a[call]['family_id']!=b[call]['family_id']: raise ValueError('Pair has conflicting family IDs')
        rows.append({'call_id':call,'family_id':a[call]['family_id'],'effect':a[call]['effect']-b[call]['effect']})
    return {'effects':rows,'left_only':sorted(a.keys()-b.keys()),'right_only':sorted(b.keys()-a.keys())}


def synthesize(rows,**kwargs):
    return family_bootstrap(average_replicates(rows),**kwargs)
