"""Explicit score direction, matched support, and within-call outcome summaries."""
import math


def auc(scores, outcomes):
    if len(scores)!=len(outcomes): raise ValueError('Scores/outcomes mismatch')
    if any(v not in (0,1,False,True) for v in outcomes): raise ValueError('Binary outcomes required')
    if any(s is None or not math.isfinite(float(s)) for s in scores): raise ValueError('Missing scores must be excluded explicitly')
    positives=[s for s,y in zip(scores,outcomes) if y];negatives=[s for s,y in zip(scores,outcomes) if not y]
    if not positives or not negatives: return {'auc':None,'reason':'both_outcome_classes_required','n':len(scores)}
    value=sum(1 if p>n else .5 if p==n else 0 for p in positives for n in negatives)/(len(positives)*len(negatives))
    return {'auc':value,'reason':None,'n':len(scores)}


def assessment_scores(rows, *, favorable_direction, allowed_values):
    if favorable_direction not in ('higher','lower'): raise ValueError('Verified score direction required')
    result={};seen=set()
    for r in rows:
        if r.get('activity_type')!='Assessment': raise ValueError('Nonassessment activity in score panel')
        key=(r['proposal_uid'],r['reviewer_uid'])
        if key in seen: raise ValueError('Multiple versions for one assessor; select versions first')
        seen.add(key)
        score=r.get('score')
        if score is None: continue
        if score not in allowed_values: raise ValueError('Score outside verified rubric')
        result.setdefault(r['proposal_uid'],[]).append(float(score)*(1 if favorable_direction=='higher' else -1))
    return {key:{'score':sum(v)/len(v),'assessors':len(v)} for key,v in result.items()}
