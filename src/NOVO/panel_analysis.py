"""Provenance-checked proposal/review panels and call-level estimands (RQ1/2/4/5).

Embedding record schema (one row per sample/representation/component/stance):
``sample_uid, entity_kind, call_id, family_id, origin, representation, component,
stance, presence_status, vector, audited, provenance``. Reviews also require
``proposal_uid``. AI rows require ``model, condition, replicate_id``. Provenance
pins ``model_id, encoder_revision, tokenizer_revision, pooling, extraction_version,
source_hash, content_tokens, overlap, hidden_layer, special_token_policy``;
``vector_hash`` is optional and is verified when supplied.

Presence states are present, absent, not_applicable, unresolved, failure. Only
present rows have vectors. All cohort members need explicit rows for each
requested dimension; missing rows are reported as incomplete, never as absence.
Cohorts contain call_id/family_id/model/condition/replicate_id, human_ids/ai_ids,
and N_c (proposal) or R_ci plus proposal_uid (review). These ID lists must be
frozen from eligible source and selected-output manifests. Native sizes remain
fixed. Components use deterministic without-replacement size matching, with
original presence and eligibility denominators reported separately.
"""
from collections import Counter, defaultdict
import math
import random
from .novo_contracts import ContractError
from .provenance import canonical_hash
from .diversity_inference import matched_effect

PRESENCE = {'present', 'absent', 'not_applicable', 'unresolved', 'failure'}
PINNED = ('encoder_revision', 'tokenizer_revision', 'pooling', 'extraction_version',
          'model_id', 'content_tokens', 'overlap', 'special_token_policy', 'hidden_layer')


def validate_embedding_records(records, *, require_scientific_audit=False):
    """Validate representation provenance and reject placeholder/invalid vectors."""
    seen = set()
    families, samples = {}, {}
    encoder_signature=None;vector_dimension=None
    for row in records:
        required = ('sample_uid','entity_kind','call_id','family_id','origin','representation','component',
                    'stance','presence_status','provenance')
        if any(not row.get(key) for key in required): raise ContractError('Incomplete embedding record metadata')
        if require_scientific_audit and row.get('audited') is not True:
            raise ContractError('Historical strict policy requires a scientific representation audit')
        if row['entity_kind'] not in ('proposal','review'): raise ContractError('Unknown embedding entity')
        if row['origin'] not in ('applicant','human','ai'): raise ContractError('Unknown embedding origin')
        if row['entity_kind']=='review' and not row.get('proposal_uid'): raise ContractError('Review needs its proposal target')
        if row['origin']=='ai' and any(not row.get(key) for key in ('model','condition','replicate_id')):
            raise ContractError('AI representation needs model, condition and replicate')
        if row['call_id'] in families and families[row['call_id']]!=row['family_id']:
            raise ContractError('Inconsistent call-family membership')
        families[row['call_id']]=row['family_id']
        key=(row['sample_uid'],row['representation'],row['component'],row['stance'])
        if key in seen: raise ContractError('More than one vector/status per sample and analysis dimension')
        seen.add(key)
        provenance=row['provenance']
        if not isinstance(provenance,dict) or any(key not in provenance or provenance[key] is None for key in (*PINNED,'source_hash')):
            raise ContractError('Pinned encoder/tokenizer/pooling/extraction/source provenance required')
        if any(not provenance[key] for key in (*[key for key in PINNED if key not in ('overlap','content_tokens')],'source_hash')):
            raise ContractError('Empty embedding provenance identifier')
        if type(provenance['content_tokens']) is not int or type(provenance['overlap']) is not int or not 0<=provenance['overlap']<provenance['content_tokens']:
            raise ContractError('Invalid pinned chunk size/overlap')
        signature=tuple(provenance.get(k) for k in PINNED if k!='extraction_version')+(provenance.get('descriptor_hash'),)
        if encoder_signature is not None and signature!=encoder_signature:
            raise ContractError('Partition embedding records by encoder before panel analysis')
        encoder_signature=signature
        if provenance.get('encoder_descriptor') is not None:
            if canonical_hash(provenance['encoder_descriptor'])!=provenance.get('descriptor_hash'):
                raise ContractError('Encoder descriptor hash mismatch')
            if row.get('encoder_key')!=provenance['encoder_descriptor'].get('encoder_key'):
                raise ContractError('Encoder branch identity mismatch')
        stable=tuple(row.get(key) for key in ('entity_kind','call_id','family_id','origin','model','condition','replicate_id','proposal_uid'))+(provenance['source_hash'],)
        if row['sample_uid'] in samples and samples[row['sample_uid']]!=stable:
            raise ContractError('Sample identity/source provenance changes across representations')
        samples[row['sample_uid']]=stable
        status=row['presence_status']
        if status not in PRESENCE: raise ContractError('Unknown component presence status')
        vector=row.get('vector')
        if status=='present':
            if not isinstance(vector,(list,tuple)) or not vector or any(type(v) not in (int,float) or not math.isfinite(v) for v in vector):
                raise ContractError('Present representation needs a finite numeric vector')
            if sum(v*v for v in vector)<=0: raise ContractError('Zero vectors cannot represent component absence')
            if vector_dimension is not None and len(vector)!=vector_dimension:
                raise ContractError('Embedding dimensions differ within encoder branch')
            vector_dimension=len(vector)
            if provenance.get('vector_hash') and canonical_hash(vector)!=provenance['vector_hash']:
                raise ContractError('Vector provenance hash mismatch')
        elif vector is not None:
            raise ContractError('Absent/unresolved/failed components must have null vectors')
    return records


def _presence(rows, expected):
    counts=Counter(row['presence_status'] for row in rows)
    resolved=counts['present']+counts['absent']
    return {'native_size':expected,'observed_records':len(rows),'status_counts':dict(counts),
            'present':counts['present'],'applicable_resolved':resolved,
            'present_fraction_resolved_applicable':counts['present']/resolved if resolved else None,
            'present_fraction_native_lower_bound':counts['present']/expected if expected else None,
            'unresolved':counts['unresolved']+counts['failure']+expected-len(rows)}


def _cohort_panels(records, cohorts, *, kind, dimensions=None, seed=0, support='present_conditioned'):
    validate_embedding_records(records)
    records=[row for row in records if row['entity_kind']==kind]
    lookup={(row['sample_uid'],row['representation'],row['component'],row['stance']):row for row in records}
    dimensions=dimensions or sorted({(row['representation'],row['component'],row['stance']) for row in records})
    if support not in ('present_conditioned','common_support'): raise ContractError('Unknown comparison support stratum')
    if support=='common_support' and len(dimensions)<2: raise ContractError('Common support requires at least two explicit dimensions')
    results=[]; seen=set()
    for cohort in cohorts:
        native=cohort.get('N_c' if kind=='proposal' else 'R_ci')
        if type(native)is not int or native<1: raise ContractError('Eligible native sample size must be a positive integer')
        human_ids,ai_ids=cohort['human_ids'],cohort['ai_ids']
        if len(set(human_ids))!=len(human_ids) or len(set(ai_ids))!=len(ai_ids) or set(human_ids)&set(ai_ids):
            raise ContractError('Cohort IDs must be unique and source sets disjoint')
        if len(human_ids)!=native or len(ai_ids)!=native:
            raise ContractError('Native matched cohorts cannot silently shrink to successful yield')
        target=cohort.get('proposal_uid') if kind=='review' else None
        if kind=='review' and not target: raise ContractError('Review cohort requires target proposal')
        group=tuple(cohort.get(key) for key in ('call_id','family_id','model','condition','replicate_id'))+(target,)
        if any(value is None for value in group[:5]): raise ContractError('Incomplete cohort grouping metadata')
        if group in seen: raise ContractError('Duplicate cohort')
        seen.add(group)
        common_h,common_a=[],[]
        if support=='common_support':
            common_h=[uid for uid in human_ids if all(lookup.get((uid,*dimension),{}).get('presence_status')=='present' for dimension in dimensions)]
            common_a=[uid for uid in ai_ids if all(lookup.get((uid,*dimension),{}).get('presence_status')=='present' for dimension in dimensions)]
            common_n=min(len(common_h),len(common_a))
            rng=random.Random(canonical_hash([seed,group,'common_support',dimensions]))
            common_h=common_h if len(common_h)==common_n else rng.sample(common_h,common_n)
            common_a=common_a if len(common_a)==common_n else rng.sample(common_a,common_n)
        for representation,component,stance in dimensions:
            h=[lookup[(uid,representation,component,stance)] for uid in human_ids if (uid,representation,component,stance) in lookup]
            a=[lookup[(uid,representation,component,stance)] for uid in ai_ids if (uid,representation,component,stance) in lookup]
            for source,rows in [('human',h),('ai',a)]:
                for row in rows:
                    if row['call_id']!=cohort['call_id'] or row['family_id']!=cohort['family_id']:
                        raise ContractError('Cohort source belongs to a different call/family')
                    if source=='human' and row['origin']=='ai' or source=='ai' and row['origin']!='ai':
                        raise ContractError('Cohort source origin mismatch')
                    if kind=='review' and row['proposal_uid']!=target: raise ContractError('Review target mismatch')
                    if source=='ai' and any(row[key]!=cohort[key] for key in ('model','condition','replicate_id')):
                        raise ContractError('AI model/condition/replicate mismatch')
            signatures={tuple(row['provenance'][key] for key in PINNED) for row in h+a}
            if len(signatures)>1: raise ContractError('Mixed encoder/tokenizer/pooling/extraction policies in matched panel')
            hp,ap=[row for row in h if row['presence_status']=='present'],[row for row in a if row['presence_status']=='present']
            if len({len(row['vector']) for row in hp+ap})>1: raise ContractError('Embedding dimensions differ')
            if support=='common_support':
                hp=[row for row in hp if row['sample_uid'] in common_h]
                ap=[row for row in ap if row['sample_uid'] in common_a]
            output={key:cohort[key] for key in ('call_id','family_id','model','condition','replicate_id')}
            if h+a:
                output['encoder_key']=(h+a)[0].get('encoder_key','biolinkbert')
                output['encoder_descriptor_hash']=(h+a)[0]['provenance'].get('descriptor_hash')
            output.update(entity_kind=kind,proposal_uid=target,representation=representation,component=component,stance=stance,
                          native_size=native,human_presence=_presence(h,native),ai_presence=_presence(a,native),
                          presence_endpoint='component_attention' if kind=='review' else 'component_presence',
                          comparison_stratum=support,
                          estimand='common_support_sensitivity' if support=='common_support' else 'native_whole_or_conditional_component',
                          matched_size=min(len(hp),len(ap)),seed=seed,cohort_hash=canonical_hash(cohort),
                          input_hash=canonical_hash(h+a),effect=None)
            if len(h)!=native or len(a)!=native:
                output.update(status='incomplete_component_records',reason='Missing status must not be interpreted as absence')
            elif support=='present_conditioned' and component=='whole' and stance=='whole' and (len(hp)!=native or len(ap)!=native):
                output.update(status='incomplete_whole_support',reason='Whole-text primary sets retain their native size')
            elif min(len(hp),len(ap))<2:
                output.update(status='insufficient_support',reason='At least two substantive representations per source are required')
            else:
                n=min(len(hp),len(ap))
                rng=random.Random(canonical_hash([seed,group,representation,component,stance]))
                selected_h=hp if len(hp)==n else rng.sample(hp,n)
                selected_a=ap if len(ap)==n else rng.sample(ap,n)
                effect=matched_effect([row['vector'] for row in selected_h],[row['vector'] for row in selected_a])
                output.update(status='valid',effect=effect,selected_human_ids=[row['sample_uid'] for row in selected_h],
                              selected_ai_ids=[row['sample_uid'] for row in selected_a])
            results.append(output)
    return results


def proposal_panels(records, cohorts, *, dimensions=None, seed=0, support='present_conditioned'):
    """One call/model/condition/replicate result per full/component representation.

    support='common_support' uses the same size-matched proposal IDs across all
    explicit dimensions; this sensitivity estimand retains native denominators.
    """
    return _cohort_panels(records,cohorts,kind='proposal',dimensions=dimensions,seed=seed,support=support)


def review_panels(records, cohorts, *, dimensions=None, seed=0, support='present_conditioned'):
    """One target/model/condition/replicate result; component attention is separate."""
    return _cohort_panels(records,cohorts,kind='review',dimensions=dimensions,seed=seed,support=support)


def aggregate_call_effects(panels, *, metric='spread'):
    """Equal target weights within call/replicate, then equal replicate weights.

    Return one effect per call within each model/condition/dimension. Invoke
    family_bootstrap separately for each such endpoint; never pool these rows
    across models or representations. Counts make incomplete support visible.
    """
    if metric not in ('spread','vendi_q1'): raise ContractError('Unknown diversity endpoint')
    keys=('call_id','family_id','model','condition','representation','component','stance','entity_kind','comparison_stratum','encoder_key')
    grouped=defaultdict(lambda:defaultdict(list));seen=set()
    for row in panels:
        group=tuple(row.get(key,'present_conditioned') if key=='comparison_stratum' else row.get(key,'biolinkbert') if key=='encoder_key' else row[key] for key in keys)
        unit=group+(row['replicate_id'],row.get('proposal_uid'))
        if unit in seen: raise ContractError('Duplicate target/replicate effect')
        seen.add(unit)
        grouped[group][row['replicate_id']].append(row)
    result=[]
    for group,replicates in sorted(grouped.items()):
        means=[];support=[]
        for replicate,rows in sorted(replicates.items()):
            effects=[row['effect'][metric]['log_ratio'] for row in rows if row.get('effect') is not None and row['effect'][metric]['log_ratio'] is not None]
            support.append({'replicate_id':replicate,'targets_total':len(rows),'targets_supported':len(effects)})
            if effects: means.append(sum(effects)/len(effects))
        result.append({**dict(zip(keys,group)),'metric':metric,'effect':sum(means)/len(means) if means else None,
                       'replicates_total':len(replicates),'replicates_supported':len(means),'support':support,
                       'weighting':'equal_targets_within_call_then_equal_replicates',
                       'status':'valid' if means else 'insufficient_support'})
    return result


def paired_panel_contrasts(panels, *, left, right, metric='spread'):
    """H2/H5 contrasts only on common supported call/target/replicate units.

    left/right are dictionaries selecting component and/or stance. A left minus
    right contrast is computed on log ratios; e.g. weakness minus strength.
    """
    def select(spec):
        selected={}
        for row in panels:
            if all(row.get(key)==value for key,value in spec.items()):
                key=tuple(row.get(k) for k in ('call_id','family_id','model','condition','replicate_id','proposal_uid','representation','entity_kind'))+(row.get('comparison_stratum','present_conditioned'),row.get('encoder_key','biolinkbert'))
                if key in selected: raise ContractError('Contrast selectors do not isolate one component/stance per unit')
                selected[key]=row
        return selected
    lhs,rhs=select(left),select(right);out=[]
    for key in sorted(set(lhs)&set(rhs),key=str):
        l,r=lhs[key],rhs[key]
        le=l.get('effect');re=r.get('effect')
        lv=le[metric]['log_ratio'] if le else None;rv=re[metric]['log_ratio'] if re else None
        out.append({**{k:l[k] for k in ('call_id','family_id','model','condition','replicate_id','representation','entity_kind')},
                    'proposal_uid':l.get('proposal_uid'),'component':'contrast','stance':'contrast','left':left,'right':right,
                    'comparison_stratum':l.get('comparison_stratum','present_conditioned'),
                    'encoder_key':l.get('encoder_key','biolinkbert'),
                    'effect':{metric:{'log_ratio':lv-rv if lv is not None and rv is not None else None}},
                    'status':'valid' if lv is not None and rv is not None else 'insufficient_common_support'})
    return out


def recognition_metrics(reference, claims):
    """Expert judgments, not similarity matches, establish scientific correctness.

    Precision is supported adjudicated claims / all adjudicated claims. Recall
    is unique independently validated issues recognized / opportunity-set size.
    Unresolved claims remain outside those denominators and are counted. Each
    supplied claim has claim_id, review_uid, proposal_uid, expert_validated,
    rater_ids, supported (bool or null), and matched_issue_ids.
    """
    if reference.get('expert_validated') is not True or reference.get('independent_reference') is not True or not reference.get('rater_ids') or not reference.get('opportunity_set_id'):
        raise ContractError('Recognition needs an independently expert-validated opportunity set')
    issues={issue['issue_id'] for issue in reference.get('issues',[])}
    if len(issues)!=len(reference.get('issues',[])): raise ContractError('Duplicate reference issue')
    counts=Counter();seen=set();matched=set()
    for claim in claims:
        key=(claim['review_uid'],claim['claim_id'])
        if key in seen: raise ContractError('Duplicate review claim')
        seen.add(key)
        if claim.get('proposal_uid')!=reference.get('proposal_uid'): raise ContractError('Recognition target mismatch')
        if claim.get('expert_validated') is not True or not claim.get('rater_ids'):
            raise ContractError('Claims require blinded expert adjudication')
        supported=claim.get('supported')
        if supported is not None and type(supported)is not bool: raise ContractError('Claim support must be boolean or unresolved null')
        found=set(claim.get('matched_issue_ids',[]))
        if found-issues: raise ContractError('Unknown recognized reference issue')
        if supported is not True and found: raise ContractError('Unresolved/unsupported claims cannot recognize reference issues')
        counts['unresolved' if supported is None else 'supported' if supported else 'unsupported']+=1
        matched.update(found)
    denominator=counts['supported']+counts['unsupported']
    return {'opportunity_set_id':reference['opportunity_set_id'],'reference_hash':canonical_hash(reference),
            'claims_hash':canonical_hash(claims),'claims_total':len(claims),'claims_adjudicated':denominator,
            'claims_unresolved':counts['unresolved'],'supported_claims':counts['supported'],
            'unsupported_claims':counts['unsupported'],'precision':counts['supported']/denominator if denominator else None,
            'unsupported_claim_rate':counts['unsupported']/denominator if denominator else None,
            'recall':len(matched)/len(issues) if issues else None,'opportunity_count':len(issues),
            'recognized_issue_ids':sorted(matched),'omitted_issue_ids':sorted(issues-matched),
            'status':'partial_adjudication' if counts['unresolved'] else 'validated'}
