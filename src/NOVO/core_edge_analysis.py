"""Call-local disjoint partitions and calibrated omission on validated matches."""
import random


def partitions(human_ids, *, calibration_n, reference_n, seed):
    if len(set(human_ids))!=len(human_ids): raise ValueError('Duplicate proposal IDs')
    if calibration_n<2 or reference_n<1 or calibration_n+reference_n>=len(human_ids):
        raise ValueError('Insufficient support for nonempty disjoint C/H/T')
    ids=sorted(human_ids);random.Random(seed).shuffle(ids)
    return {'C':ids[:calibration_n],'H':ids[calibration_n:calibration_n+reference_n],
            'T':ids[calibration_n+reference_n:],'seed':seed}


def calibrated_omission(partition, ai_reference_ids, target_matches, *, scientific_validation):
    if scientific_validation!='validated': raise ValueError('Scientific matching validation required')
    c,h,t=(set(partition[key]) for key in ('C','H','T'))
    a=set(ai_reference_ids)
    if c&h or c&t or h&t or a&(c|h|t): raise ValueError('Partitions overlap')
    if len(a)!=len(h): raise ValueError('AI and human reference counts differ')
    result=[]
    for target in sorted(t):
        if target not in target_matches: raise ValueError('Missing target adjudication; not an automatic miss')
        matches=set(target_matches[target])
        if not matches<=h|a: raise ValueError('Match outside declared reference pools')
        human_miss=not bool(matches&h);ai_miss=not bool(matches&a)
        result.append({'target_id':target,'human_miss':human_miss,'ai_miss':ai_miss,'excess_omission':int(ai_miss)-int(human_miss)})
    return result
