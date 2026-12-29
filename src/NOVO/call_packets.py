"""Candidate call extraction and fail-closed checked packet validation."""
from .novo_contracts import ContractError, nonblank
from .provenance import canonical_hash

SOURCE_FIELDS = ("guideline_purpose", "guideline_scope", "guideline_eligibility", "call_description")


def candidate_packet(call):
    """Copy source material only. This is NOT a checked scientific instruction."""
    sections = [{"section_id": field, "text": call[field]} for field in SOURCE_FIELDS if nonblank(call.get(field))]
    return {"schema_version": "novo_call_packet_v1", "call_id": str(call["call_id"]),
            "checked": False, "source_sections": sections, "source_hash": canonical_hash(call),
            "observed_deadline": call.get("call_deadline"),
            "unresolved_fields": ["scientific_scope", "permitted_project_types", "language", "required_sections", "length_limits", "evaluation_criteria", "score_scale"]}


def validate_call_packet(packet):
    errors = []
    if packet.get("checked") is not True: errors.append("packet_not_checked")
    for field in ("call_id", "scientific_scope", "permitted_project_types", "language", "required_sections", "length_limits"):
        if not packet.get(field): errors.append(f"missing:{field}")
    sections = packet.get("source_sections", [])
    sources = {x.get("section_id"): x.get("text", "") for x in sections}
    if not sources: errors.append("missing:source_sections")
    evidence = packet.get("evidence", {})
    for field in ("scientific_scope", "permitted_project_types", "required_sections", "length_limits"):
        citations = evidence.get(field, [])
        if not citations: errors.append(f"missing_evidence:{field}")
        for quote in citations:
            text = sources.get(quote.get("section_id"))
            if not text or not nonblank(quote.get("quote")) or quote["quote"] not in text:
                errors.append(f"invalid_quote:{field}")
    ids = [s.get("section_id") for s in packet.get("required_sections", []) if isinstance(s, dict)]
    if not ids or any(not x for x in ids) or len(set(ids)) != len(ids): errors.append("invalid_required_section_ids")
    review_errors = list(errors)
    if not packet.get("evaluation_criteria"): review_errors.append("missing:evaluation_criteria")
    for field in ("evaluation_criteria",):
        citations = evidence.get(field, [])
        if not citations: review_errors.append(f"missing_evidence:{field}")
        for quote in citations:
            if not nonblank(quote.get("quote")) or quote.get("quote") not in sources.get(quote.get("section_id"), ""):
                review_errors.append(f"invalid_quote:{field}")
    return {"generation_eligible": not errors, "review_eligible": not review_errors,
            "errors": errors, "review_errors": review_errors, "packet_hash": canonical_hash(packet)}


def checked_packet(packet, *, task="proposal"):
    report = validate_call_packet(packet)
    key = "review_errors" if task == "review" else "errors"
    if report[key]: raise ContractError("Unchecked call packet: " + ", ".join(report[key]))
    return packet
