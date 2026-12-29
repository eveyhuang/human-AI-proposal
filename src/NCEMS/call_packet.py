"""NCEMS call/rubric evidence, with unresolved form rules kept explicit."""
import json
import math
from statistics import median
from pathlib import Path
from .contracts import file_hash, canonical_hash, CRITERIA
from .paths import resolve_path

def _length_policy(records,kind):
    counts=[]
    for row in records:
        if not row.get('eligibility',{}).get('eligible',True):continue
        if kind=='proposal':
            raw=row.get('raw_record',{})
            text=raw.get('full_draft') or raw.get('abstract') or ''
        else:
            text='\n'.join(section['text'] for section in row.get('review_sections',[]))
        words=len(text.split())
        if words:counts.append(words)
    if not counts:return {'status':'unresolved','reason':'No eligible human length reference'}
    target=median(counts)
    return {'policy':'pooled_human_median_soft20_v1','status':'available','target_words':target,
            'soft_min_words':math.floor(target*.8),'soft_max_words':math.ceil(target*1.2),
            'hard_limit':False,'reference_n':len(counts),
            'counted_text':'original main proposal text' if kind=='proposal' else 'all substantive criterion rationales and overall narrative; no numeric ratings',
            'instruction':'Aim for the target word count, approximately within the soft range. Preserve substantive scientific content; this is guidance, not a hard limit. '+('Count the full proposal narrative, excluding the title and memory summary.' if kind=='proposal' else 'Count all criterion rationales plus the overall assessment together; do not repeat them to meet the target.')}

def build_packet(config, sources, *, bundle=None):
    root=Path(config["project_root"])
    call_path=resolve_path(root,sources["call_path"])
    criteria_path=resolve_path(root,sources["criteria_path"])
    call=json.loads(call_path.read_text()); criteria=json.loads(criteria_path.read_text())
    rubric=[]
    for i,category in enumerate(criteria["categories"]):
        entry={**category,"criterion_id":CRITERIA[i][0],"source_category_id":str(category["id"])}
        # Subcriterion scales are archival evidence. An overall aggregation rule is not inferred.
        entry["subcriteria_scales_verified"]=all(s.get("scale",{}).get("levels") for s in category.get("subcriteria",[]))
        rubric.append(entry)
    rules=config.get("scoring_policy",{})
    unresolved=[]
    for name in ("category_score_rule","category_allowed_values","overall_score_rule","overall_allowed_values","favorable_direction"):
        if not rules.get(name): unresolved.append("scoring_policy."+name)
    if rules and not rules.get("source_reference"): unresolved.append("scoring_policy.source_reference")
    packet={"call_id":"ncems_pooled","scientific_scope":call["call"],"background":call.get("info",""),
            "rubric":rubric,"review_criteria":rubric,"score_anchors":rules,
            "scoring_policy":rules,"numeric_scores_required":True,"score_rules_verified":not unresolved,
            "proposal_format":{"policy":"study_defined_v1","sections":["research_question","scientific_background","methods","datasets","contribution","feasibility","open_science"],"instruction":"Write one complete coherent scientific proposal following the NCEMS scope. Use existing public data; do not invent evidence, resources or citations."},
            "review_format":{"policy":"ncems_scored_form_v1","criterion_ids":[k for k,_ in CRITERIA],"overall_assessment_required":True,"scores_required":True},
            "source_evidence":[{"path":sources["call_path"],"sha256":file_hash(call_path),"field":"call","quote":call["call"]},
                               {"path":sources["criteria_path"],"sha256":file_hash(criteria_path),"field":"categories"}],
            "unresolved_inputs":unresolved}
    if bundle is not None:
        packet['length_limits']=_length_policy(bundle['proposals'],'proposal')
        packet['review_format']['length_policy']=_length_policy(bundle['reviews'],'review')
        packet['instruction_provenance']={
            'scientific_scope':'archive call_and_info.json',
            'format':'study-defined NCEMS sections; not asserted historical headings',
            'length':'NOVO soft within-call human-median +/-20% policy, applied to the pooled NCEMS call',
        }
    packet["packet_hash"]=canonical_hash(packet)
    return packet
