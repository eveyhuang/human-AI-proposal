"""Explicit NCEMS pure-function bridge; call-specific support and nulls remain inputs.

These diagnostics do not redefine the primary spread/Vendi endpoints. Geometric
coverage is not scientific idea matching. Domain maps are never inherited from
NCEMS. Every metric requires a frozen minimum support chosen in development.
"""
import math
from .diversity_inference import _matrix


def secondary_facets(human, ai, *, support_policy, rbf_sigma=None, evenness_reference=None):
    import diversity_facets as shared
    h,a=_matrix(human),_matrix(ai)
    if len(h)!=len(a) or h.shape[1]!=a.shape[1]:
        raise ValueError('Matched-size, compatible embeddings required')
    functions={'centroid_dispersion':shared.centroid_dispersion_loo,
               'sparseness':shared.sparseness,'nearest_neighbor_isolation':shared.nn_isolation,
               'spherical_variance':shared.spherical_variance,
               'participation_ratio':shared.participation_ratio,'effective_rank':shared.effective_rank}
    known=set(functions)|{'vendi_profile','geometric_coverage','mmd2_rbf','evenness_excess'}
    unknown=set(support_policy)-known
    if unknown: raise ValueError('Unknown facet support policy: '+str(sorted(unknown)))
    result={}
    for metric,minimum in support_policy.items():
        if type(minimum) is not int or minimum<2: raise ValueError('Explicit minimum support >=2 required')
        if len(h)<minimum:
            result[metric]={'status':'insufficient_support','minimum':minimum,'n':len(h)};continue
        if metric in functions:
            hv,av=float(functions[metric](h)),float(functions[metric](a))
            result[metric]={'status':'diagnostic','human':hv if math.isfinite(hv) else None,
                            'ai':av if math.isfinite(av) else None}
        elif metric=='vendi_profile':
            result[metric]={'status':'diagnostic','human':{str(q):v for q,v in shared.vendi_scores(h).items()},
                            'ai':{str(q):v for q,v in shared.vendi_scores(a).items()}}
        elif metric=='geometric_coverage':
            if len(h)<4: result[metric]={'status':'insufficient_support','minimum':4};continue
            result[metric]={'status':'secondary_geometric_not_scientific_matching',
                            **shared.coverage_density(h,a,k=3)}
        elif metric=='mmd2_rbf':
            if rbf_sigma is None or not math.isfinite(rbf_sigma) or rbf_sigma<=0:
                raise ValueError('Displacement needs a positive, independently frozen RBF bandwidth')
            result[metric]={'status':'secondary','value':float(shared.mmd2_rbf(h,a,sigma=rbf_sigma)),
                            'rbf_sigma':rbf_sigma}
        else:
            if not evenness_reference or not {'human','ai','reference_id'}<=evenness_reference.keys():
                raise ValueError('Evenness needs a separately declared matched-size reference/null')
            hv=shared.vendi_evenness_slope(shared.vendi_scores(h));av=shared.vendi_evenness_slope(shared.vendi_scores(a))
            hr,ar=evenness_reference['human'],evenness_reference['ai']
            if not all(math.isfinite(x) for x in (hr,ar)):raise ValueError('Finite reference evenness required')
            result[metric]={'status':'secondary','human_excess':float(hv-hr),'ai_excess':float(av-ar),
                            'difference':float((av-ar)-(hv-hr)),'reference_id':evenness_reference['reference_id']}
    return {'n':len(h),'metrics':result,'bridge':'src/diversity_facets.py'}
