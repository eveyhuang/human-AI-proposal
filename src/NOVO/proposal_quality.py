"""Blinded human rating packet export/import with explicit external validation."""
import random
from pathlib import Path
from .novo_contracts import ContractError, validate_unique, numeric_score
from .provenance import canonical_hash, write_jsonl


def _checked_rubric(rubric):
    if rubric.get('checked') is not True or not rubric.get('rubric_id') or not rubric.get('criteria'):
        raise ContractError("Quality ratings require a checked, anchored rubric")
    validate_unique(rubric['criteria'],'criterion_id','quality rubric')
    for criterion in rubric['criteria']:
        anchors=criterion.get('allowed_values',[])
        if not anchors or any(numeric_score(value) is None for value in anchors) or not criterion.get('anchors'):
            raise ContractError("Each criterion needs numeric values and explicit anchor descriptions")
    return rubric


def export_rating_packets(proposals, assignments, rubric, output_dir, *, seed):
    """No ratings are generated. Export allowed scientific fields only."""
    _checked_rubric(rubric)
    validate_unique(proposals,'proposal_uid','quality sample')
    source={row['proposal_uid']:row for row in proposals}; rows=[];linkage=[];seen=set();probabilities={}
    for assignment in assignments:
        pid=assignment['proposal_uid'];rater=assignment['rater_id']
        if (pid,rater) in seen: raise ContractError("Duplicate proposal/rater assignment")
        seen.add((pid,rater))
        if pid not in source: raise ContractError("Quality assignment references unknown proposal")
        probability=assignment.get('inclusion_probability')
        if probability is None or not 0<float(probability)<=1: raise ContractError("Store a valid sampling inclusion probability")
        if pid in probabilities and probabilities[pid]!=float(probability): raise ContractError("Proposal sampling probability must agree across raters")
        probabilities[pid]=float(probability)
        row=source[pid]
        allowed_call_fields=('scientific_scope','permitted_project_types','language','required_sections','length_limits','evaluation_criteria','score_scale')
        public_call={key:row['call_packet'][key] for key in allowed_call_fields if key in row['call_packet']}
        blind_id='q-'+canonical_hash([seed,pid])[:20]
        rows.append({'blinded_proposal_id':blind_id,'rater_id':rater,'rubric_id':rubric['rubric_id'],
                     'rubric':rubric,'call_packet':public_call,'sections':row['sections']})
        linkage.append({'blinded_proposal_id':blind_id,'rater_id':rater,'proposal_uid':pid,
                        'call_id':row['call_id'],'origin':row.get('origin'),'model':row.get('model'),
                        'condition':row.get('condition'),'inclusion_probability':float(probability)})
    random.Random(seed).shuffle(rows)
    directory=Path(output_dir)
    packets=write_jsonl(directory/'packets'/'rating_packets.jsonl',rows)
    links=write_jsonl(directory/'restricted'/'identity_linkage.jsonl',linkage)
    return {'status':'awaiting_external_validation','packets_path':str(packets),'restricted_linkage_path':str(links),
            'assignment_count':len(rows),'proposal_count':len({x['proposal_uid'] for x in linkage})}


def validate_ratings(ratings, assignments, rubric):
    """Import criterion-level human judgments; reject invented defaults/missingness."""
    _checked_rubric(rubric)
    allowed={(row['blinded_proposal_id'],row['rater_id']):row for row in assignments}
    if len(allowed)!=len(assignments): raise ContractError("Duplicate rating assignment")
    criteria={row['criterion_id']:row for row in rubric['criteria']}
    seen=set();validated=[]
    for row in ratings:
        key=(row.get('blinded_proposal_id'),row.get('rater_id'))
        criterion=row.get('criterion_id');full=(*key,criterion)
        if key not in allowed or criterion not in criteria: raise ContractError("Unknown rating assignment/criterion")
        if full in seen: raise ContractError("Duplicate criterion rating")
        seen.add(full)
        if row.get('rubric_id')!=rubric['rubric_id']: raise ContractError("Rating rubric version mismatch")
        if row.get('rater_type')!='human': raise ContractError("Primary quality validation requires human ratings")
        if not row.get('justification') or row.get('confidence') is None: raise ContractError("Evidence and confidence are required")
        if row.get('score') is None:
            if not row.get('null_reason'): raise ContractError("Null score requires explicit reason")
        else:
            score=numeric_score(row['score'])
            anchors=[numeric_score(x) for x in criteria[criterion].get('allowed_values',[])]
            if score is None or score not in anchors: raise ContractError("Score outside verified rubric anchors")
        validated.append(dict(row))
    expected={(b,r,c) for b,r in allowed for c in criteria}
    return {'ratings':validated,'complete':seen==expected,'missing_assignments':sorted(expected-seen),
            'status':'ready_for_analysis' if seen==expected else 'awaiting_external_validation'}


def weighted_score_summary(ratings, linkage, *, criterion_id):
    """Descriptive proposal-weighted means, not rater-independent inferential CIs."""
    links={row['blinded_proposal_id']:row for row in linkage}
    proposal_scores={}
    for row in ratings:
        if row['criterion_id']==criterion_id and row.get('score') is not None:
            proposal_scores.setdefault(row['blinded_proposal_id'],[]).append(float(row['score']))
    groups={}
    for bid,scores in proposal_scores.items():
        link=links[bid];group=(link['call_id'],link.get('origin'),link.get('model'),link.get('condition'))
        weight=1/link['inclusion_probability']
        values=groups.setdefault(group,{'weighted_sum':0.,'weight':0.,'n_proposals':0,'n_ratings':0})
        values['weighted_sum']+=sum(scores)/len(scores)*weight;values['weight']+=weight
        values['n_proposals']+=1;values['n_ratings']+=len(scores)
    return [{'call_id':key[0],'origin':key[1],'model':key[2],'condition':key[3],
             'mean':value['weighted_sum']/value['weight'],'n_proposals':value['n_proposals'],
             'n_ratings':value['n_ratings'],'inference_status':'descriptive_only'} for key,value in groups.items()]
