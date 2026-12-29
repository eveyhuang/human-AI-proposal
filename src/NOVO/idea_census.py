"""Literal scientific-idea incidence, gated on external expert adjudication."""
from collections import Counter
from .novo_contracts import ContractError, validate_unique
from .provenance import canonical_hash


def validate_codebook(codebook):
    if codebook.get("expert_validated") is not True or not codebook.get("rater_ids"):
        raise ContractError("Idea census requires external expert-validated codebook and rater IDs")
    if not codebook.get("codebook_id") or not codebook.get("call_id"):
        raise ContractError("Codebook needs versioned ID and call membership")
    ideas = codebook.get("ideas", [])
    if not ideas: raise ContractError("A validated idea codebook must contain at least one type")
    validate_unique(ideas, "idea_id", "idea codebook")
    if any(not item.get("definition") for item in ideas): raise ContractError("Each idea type needs an explicit definition")
    return codebook


def build_incidence(proposals, annotations, codebook):
    """Input annotation is a complete, adjudicated list of types for each proposal.

    Unresolved types are retained separately and are never counted as absence.
    Each type counts once per proposal, regardless of repeated mentions.
    """
    validate_codebook(codebook)
    validate_unique(proposals, "proposal_uid", "census proposals")
    validate_unique(annotations, "proposal_uid", "idea annotations")
    types = {item["idea_id"] for item in codebook["ideas"]}
    annotations = {row["proposal_uid"]: row for row in annotations}
    expected = {row["proposal_uid"] for row in proposals}
    if set(annotations) != expected: raise ContractError("Every census proposal needs one complete annotation; no extra targets")
    result = []
    for proposal in proposals:
        if str(proposal["call_id"]) != str(codebook["call_id"]): raise ContractError("Idea census must be within call")
        annotation = annotations[proposal["proposal_uid"]]
        if annotation.get("complete") is not True or annotation.get("expert_validated") is not True or not annotation.get("rater_ids"):
            raise ContractError("Proposal ideas await complete expert adjudication")
        if annotation.get("codebook_id") != codebook["codebook_id"]: raise ContractError("Mismatched idea codebook version")
        present = set(annotation.get("idea_ids", [])); unresolved = set(annotation.get("unresolved_idea_ids", []))
        if (present | unresolved) - types: raise ContractError("Unknown idea type")
        if present & unresolved: raise ContractError("An idea cannot be both confirmed and unresolved")
        for idea in sorted(types):
            result.append({"schema_version": "novo_idea_incidence_v1", "proposal_uid": proposal["proposal_uid"],
                           "call_id": proposal["call_id"], "group": proposal.get("group", proposal.get("origin")),
                           "idea_id": idea, "present": None if idea in unresolved else idea in present,
                           "status": "unresolved" if idea in unresolved else "adjudicated",
                           "codebook_id": codebook["codebook_id"], "codebook_hash": canonical_hash(codebook),
                           "annotation_hash": canonical_hash(annotation)})
    return result


def frequency_spectrum(incidence, proposal_ids=None, *, unresolved="exclude"):
    if unresolved not in ("exclude", "include", "error"): raise ValueError("unresolved must be exclude, include or error")
    selected = set(proposal_ids) if proposal_ids is not None else {row["proposal_uid"] for row in incidence}
    rows = [row for row in incidence if row["proposal_uid"] in selected]
    if len({str(row['call_id']) for row in rows}) > 1: raise ContractError("Do not combine idea codebooks across calls")
    versions = {(row["codebook_id"],row.get("codebook_hash")) for row in rows}
    if len(versions) > 1: raise ContractError("Do not mix codebook versions")
    pairs=set();counts=Counter();uncertain=0
    for row in rows:
        pair=(row['proposal_uid'],row['idea_id'])
        if pair in pairs: raise ContractError("Duplicate proposal/type incidence")
        pairs.add(pair)
        if row["present"] is not None and type(row["present"]) is not bool:
            raise ContractError("Incidence must be boolean or unresolved null")
        if row["present"] is None:
            uncertain+=1
            if unresolved=="error": raise ContractError("Unresolved idea incidence")
        if row["present"] is True or (row["present"] is None and unresolved=="include"):
            counts[row["idea_id"]]+=1
    if selected - {row['proposal_uid'] for row in rows}:
        raise ContractError("Selected census proposal has no incidence record")
    return {"n_proposals":len(selected),"D":len(counts),"F":dict(sorted(Counter(counts.values()).items())),
            "type_frequencies":dict(sorted(counts.items())),"unresolved_pairs":uncertain,"unresolved_policy":unresolved}


def compare_sources(incidence, human_ids, ai_ids):
    human_ids, ai_ids = set(human_ids),set(ai_ids)
    if human_ids & ai_ids: raise ContractError("Source comparison sets must be disjoint")
    h=frequency_spectrum(incidence,human_ids,unresolved="error")
    a=frequency_spectrum(incidence,ai_ids,unresolved="error")
    hs,ais=set(h['type_frequencies']),set(a['type_frequencies'])
    return {"human":h,"ai":a,"shared":sorted(hs&ais),"human_only_in_sample":sorted(hs-ais),
            "ai_only_in_sample":sorted(ais-hs),"equal_size":len(human_ids)==len(ai_ids)}
