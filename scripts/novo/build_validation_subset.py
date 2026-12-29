"""Draw a reproducible nested expert-validation sample; never rate or call APIs.

The supplied records must already be restricted to prespecified validation calls.
Stratify further with validation_stratum (e.g. prespecified edge/core bands).
Sampling weights support linear summaries, not extrapolation of unique-idea counts.
"""
import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path


def select(records, *, calls, per_stratum, seed):
    if not calls or type(per_stratum) is not int or per_stratum < 1:
        raise ValueError('Explicit validation calls and positive per-stratum size required')
    calls = {str(c) for c in calls}
    groups, seen = defaultdict(list), set()
    for r in records:
        if str(r['call_id']) not in calls:
            continue
        uid = r.get('record_id') or r.get('proposal_uid')
        if not uid or uid in seen:
            raise ValueError('Each proposal needs a unique record_id/proposal_uid')
        if r.get('entity_kind', 'proposal') != 'proposal':
            raise ValueError('Only proposals can enter the expert proposal sample')
        seen.add(uid)
        key = (str(r['call_id']), r['origin'], r.get('model') or 'human',
               r.get('condition') or 'human', r.get('validation_stratum', 'unstratified'))
        groups[key].append((uid, r))
    if calls != {k[0] for k in groups}:
        raise ValueError('Some declared validation calls have no source records')
    result = []
    for key, rows in sorted(groups.items()):
        rank = lambda row: hashlib.sha256(json.dumps([seed, list(key), row[0]], ensure_ascii=False).encode()).hexdigest()
        n = min(per_stratum, len(rows))
        for uid, r in sorted(rows, key=rank)[:n]:
            result.append({'record_id': uid, 'call_id': key[0], 'origin': key[1],
                           'model': r.get('model'), 'condition': r.get('condition'),
                           'validation_stratum': key[4], 'stratum_population': len(rows),
                           'stratum_sample_n': n, 'inclusion_probability': n / len(rows),
                           'seed': seed})
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--records', required=True, type=Path)
    p.add_argument('--calls', required=True, nargs='+')
    p.add_argument('--per-stratum', required=True, type=int)
    p.add_argument('--seed', required=True, type=int)
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    raw = a.records.read_bytes()
    rows = select(json.loads(raw), calls=a.calls, per_stratum=a.per_stratum, seed=a.seed)
    result = {'status': 'sample_only_awaiting_expert_assignment_and_ratings',
              'source_sha256': hashlib.sha256(raw).hexdigest(), 'validation_calls': sorted(a.calls),
              'sampling_scope': 'conditional on these prespecified calls; no population-wide unique-idea estimate',
              'algorithm': 'stratified_sha256_rank_v1', 'records': rows}
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open('x') as f:
        json.dump(result, f, indent=2)
        f.write('\n')


if __name__ == '__main__':
    main()
