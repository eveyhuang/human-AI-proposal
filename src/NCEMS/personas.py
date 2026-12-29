"""Sanitize applicant-team expertise and freeze cross-model assignments.

Reviewer personas are synthetic expertise perspectives, not reconstructed assessors.
NCEMS applies no publication-date or call-deadline cutoff. Supplied dates may
remain as source metadata; missing dates never block a supported profile.
"""
import json
import random
from pathlib import Path
from .contracts import canonical_hash
from .paths import resolve_path

def sanitize_card(card, *, deadline=None):
    # Retain the optional argument for callers of the earlier API, but do not
    # apply it: the user explicitly removed NCEMS temporal eligibility rules.
    members=[]; reasons=[]
    for member in card.get("team_member_profiles",[]):
        evidence=[]
        for paper in member.get("paper_summaries",[]):
            publication_date=paper.get("publication_date") or paper.get("year")
            item={k:paper[k] for k in ("pmid","title","summary","methods_or_data") if k in paper}
            if publication_date is not None:item['publication_date']=publication_date
            evidence.append(item)
        if evidence:
            members.append({"domains":member.get("domains",[]),"publication_evidence":evidence})
    if not members: reasons.append("missing_supported_profile")
    payload={"role":"synthetic_team_expertise","members":members}
    return {"payload":payload,"profile_hash":canonical_hash(payload),"temporal_policy":"no_cutoff",
            "eligible":not reasons,"reasons":sorted(set(reasons))}

def prepare(config, bundle, sources):
    path=resolve_path(config["project_root"],sources["personas_path"])
    cards=json.loads(path.read_text()).get("cards",[])
    profiles=[]; assignments=[]
    by_target={}
    for card in cards:
        target=f'ncems:human:{card["cohort"]}:{int(card["human_proposal_id"])}'
        profile={"profile_id":card["team_id"],"source_target_uid":target,"cohort":card["cohort"],
                 **sanitize_card(card)}
        profiles.append(profile);by_target[target]=profile
    seed=config.get("assignment_seed",20261120)
    for slot,proposal in enumerate(bundle["proposals"],1):
        profile=by_target.get(proposal["proposal_uid"])
        assignments.append({"task":"proposal","condition":"G-persona","slot":slot,"proposal_uid":proposal["proposal_uid"],
                            "profile_id":profile["profile_id"] if profile else None,"profile":profile["payload"] if profile else None,
                            "eligible":bool(profile and profile["eligible"]),"temporal_policy":"no_cutoff",
                            "reasons":profile["reasons"] if profile else ["missing_profile"]})
    for i,panel in enumerate(bundle["review_panels"]):
        target=panel["proposal_uid"]
        candidates=[c for c in cards if f'ncems:human:{c["cohort"]}:{int(c["human_proposal_id"])}'!=target]
        rng=random.Random(canonical_hash([seed,target]));rng.shuffle(candidates)
        for slot in range(1,panel["R_i_text"]+1):
            candidate=candidates[slot-1] if slot<=len(candidates) else None
            sanitized=sanitize_card(candidate) if candidate else {"payload":None,"eligible":False,"reasons":["missing_distinct_profile"]}
            assignments.append({"task":"review","condition":"R-persona","proposal_uid":target,"target_uid":target,"slot":slot,
                                "profile_id":candidate["team_id"] if candidate else None,"profile":sanitized["payload"],
                                "eligible":sanitized["eligible"],"temporal_policy":"no_cutoff","reasons":sanitized["reasons"]})
    return {"profiles":profiles,"persona_assignments":assignments,"review_focus_assignments":[],"review_focus_policy":"sequential_model_chosen_v2"}
