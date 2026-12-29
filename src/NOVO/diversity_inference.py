"""Explicit within-call estimands. Heavy numerical imports occur only when used."""
from __future__ import annotations
import math


def _matrix(values):
    import numpy as np
    x=np.asarray(values,dtype=float)
    if x.ndim!=2 or not len(x) or not x.shape[1] or not np.isfinite(x).all():
        raise ValueError('Finite nonempty row-wise embedding matrix required')
    norms=np.linalg.norm(x,axis=1)
    if (norms<=0).any(): raise ValueError('Zero vectors are not scientific representations')
    return x/norms[:,None]


def set_metrics(vectors):
    import numpy as np
    x=_matrix(vectors)
    if len(x)<2: return {'n':len(x),'spread':None,'vendi_q1':None,'status':'insufficient_support'}
    kernel=x@x.T
    eigen=np.linalg.eigvalsh(kernel/len(x))
    if eigen.min() < -1e-10 or abs(eigen.sum()-1)>1e-8:
        raise ValueError('Invalid normalized similarity kernel')
    eigen=np.maximum(eigen,0)
    positive=eigen[eigen>0]
    spread=float((1-np.clip(kernel,-1,1))[np.triu_indices(len(x),1)].mean())
    return {'n':len(x),'spread':spread,'vendi_q1':float(np.exp(-(positive*np.log(positive)).sum())),
            'status':'valid','kernel':kernel.tolist(),'eigenvalues':eigen.tolist()}


def matched_effect(human,ai,*,seed=0,require_equal=True):
    import numpy as np
    h,a=_matrix(human),_matrix(ai)
    if h.shape[1]!=a.shape[1]: raise ValueError('Embedding dimensions differ')
    original=(len(h),len(a))
    if len(h)!=len(a):
        if require_equal: raise ValueError('Primary sets must have equal native size')
        rng=np.random.default_rng(seed); n=min(len(h),len(a))
        h=h[rng.choice(len(h),n,replace=False)]; a=a[rng.choice(len(a),n,replace=False)]
    hm,am=set_metrics(h),set_metrics(a)
    result={'n':len(h),'human_present':original[0],'ai_present':original[1], 'human':hm,'ai':am}
    for key in ('spread','vendi_q1'):
        hv,av=hm.get(key),am.get(key)
        if hv is None or av is None or hv<=0 or av<=0:
            result[key]={'log_ratio':None,'reason':'insufficient_support_or_zero_metric'}
        else: result[key]={'log_ratio':math.log(av/hv),'reason':None}
    return result


def adjust_pvalues(values,*,method='holm',family_size=None):
    """None denotes unsupported; retain it while counting the declared family."""
    n=family_size if family_size is not None else len(values)
    if n<len(values): raise ValueError('Declared family smaller than submitted endpoints')
    for p in values:
        if p is not None and (not math.isfinite(p) or not 0<=p<=1): raise ValueError('Invalid p value')
    valid=sorted((p,i) for i,p in enumerate(values) if p is not None)
    out=[None]*len(values)
    if method=='holm':
        previous=0
        for rank,(p,i) in enumerate(valid):
            previous=max(previous,min(1.,(n-rank)*p));out[i]=previous
    elif method=='bh':
        previous=1.
        for rank in range(len(valid)-1,-1,-1):
            p,i=valid[rank];previous=min(previous,p*n/(rank+1));out[i]=previous
    else: raise ValueError('Unknown correction method')
    return out


def family_bootstrap(records,*,draws=10000,seed=0):
    """Input one effect per call. Resample families; retain equal-call estimand."""
    import numpy as np
    if draws<100: raise ValueError('At least 100 bootstrap draws required')
    seen=set();groups={}
    for row in records:
        if row['call_id'] in seen: raise ValueError('Average replicates before family inference')
        seen.add(row['call_id'])
        if row.get('effect') is None: continue
        if not math.isfinite(row['effect']): raise ValueError('Nonfinite effect')
        if not row.get('family_id'): raise ValueError('Known call-family grouping required')
        groups.setdefault(row['family_id'],[]).append(row['effect'])
    if len(groups)<2: return {'status':'insufficient_families','estimate':None,'interval':None,'p':None}
    arrays=[np.asarray(v) for _,v in sorted(groups.items())]
    observed=float(np.concatenate(arrays).mean());rng=np.random.default_rng(seed)
    # Resample the same family-index stream as the scalar implementation, but
    # combine family sums/counts in arrays. This preserves equal-call weighting
    # when families have different numbers of calls and avoids millions of
    # temporary concatenations in a multi-endpoint cohort run.
    chosen=rng.integers(0,len(arrays),size=(draws,len(arrays)))
    family_sums=np.asarray([v.sum() for v in arrays])
    family_sizes=np.asarray([len(v) for v in arrays])
    samples=family_sums[chosen].sum(axis=1)/family_sizes[chosen].sum(axis=1)
    null=samples-observed
    p=(1+int((abs(null)>=abs(observed)-1e-15).sum()))/(draws+1)
    return {'status':'valid','estimate':observed,'interval':np.quantile(samples,[.025,.975]).tolist(),
            'p':p,'calls':sum(len(v) for v in groups.values()),'submitted_calls':len(seen),
            'families':len(groups),'draws':draws,'seed':seed,
            'warning':'few_family_uncertainty' if len(groups)<10 else None,
            'method':'null_centered_family_cluster_bootstrap_equal_call'}


def joint_component_test(records, contrasts, *, draws=10000, seed=0):
    """Joint, family-resampled test of a frozen multivariate component contrast.

    Each call supplies a common-support `effects` vector in a frozen component
    order. `contrasts` is an explicit full-row-rank matrix, e.g. differences
    relative to one component. Unsupported/singular covariance is reported;
    counting significant univariate tests is never used as an interaction test.
    """
    import numpy as np
    if draws<100: raise ValueError('At least 100 draws required')
    c=np.asarray(contrasts,dtype=float)
    if c.ndim!=2 or not c.size or not np.isfinite(c).all() or np.linalg.matrix_rank(c)!=len(c):
        raise ValueError('Finite full-row-rank contrast matrix required')
    groups={};seen=set()
    for row in records:
        if row['call_id'] in seen:raise ValueError('One multivariate effect per call required')
        seen.add(row['call_id'])
        if not row.get('family_id'):raise ValueError('Call family is unresolved')
        vector=np.asarray(row['effects'],dtype=float)
        if vector.shape!=(c.shape[1],) or not np.isfinite(vector).all():
            raise ValueError('Complete common-support component vectors required')
        groups.setdefault(row['family_id'],[]).append(c@vector)
    if len(groups)<2:return {'status':'insufficient_families','p':None}
    arrays=[np.asarray(v) for _,v in sorted(groups.items())]
    observed=np.concatenate(arrays).mean(axis=0);rng=np.random.default_rng(seed)
    samples=np.asarray([np.concatenate([arrays[i] for i in rng.integers(0,len(arrays),len(arrays))]).mean(axis=0) for _ in range(draws)])
    centered=samples-observed
    covariance=np.atleast_2d(np.cov(centered,rowvar=False))
    if np.linalg.matrix_rank(covariance)!=len(c):
        return {'status':'singular_contrast_covariance','p':None,'estimate':observed.tolist()}
    inverse=np.linalg.inv(covariance)
    statistic=float(observed@inverse@observed)
    null=np.einsum('bi,ij,bj->b',centered,inverse,centered)
    return {'status':'valid','estimate':observed.tolist(),'statistic':statistic,
            'p':(1+int((null>=statistic-1e-15).sum()))/(draws+1),
            'contrast_matrix':c.tolist(),'covariance':covariance.tolist(),
            'calls':len(seen),'families':len(groups),'draws':draws,'seed':seed,
            'method':'null_centered_family_bootstrap_joint_quadratic_contrast',
            'warning':'few_family_uncertainty' if len(groups)<10 else None}
