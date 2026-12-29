"""Validate supplied publication evidence; never fabricate or infer a persona."""
from datetime import date
from .novo_contracts import ContractError, nonblank
from .provenance import canonical_hash

PROFILE_FIELDS = ("persona_id", "knowledge_cutoff", "domains", "systems", "methods", "data_experience", "research_questions")
PUBLICATION_FIELDS = ("source_id", "date", "title", "abstract", "supported_expertise")


def sanitize_persona(profile, *, call_deadline):
    errors = []
    try:
        deadline = date.fromisoformat(str(call_deadline)[:10])
        cutoff = date.fromisoformat(str(profile.get("knowledge_cutoff", ""))[:10])
        if cutoff > deadline: errors.append("profile_cutoff_after_call_deadline")
    except ValueError:
        raise ContractError("Persona and call need verified ISO dates")
    if profile.get("checked") is not True: errors.append("persona_not_checked")
    if not nonblank(profile.get("persona_id")): errors.append("missing_persona_id")
    publications = []
    for publication in profile.get("publications", []):
        try:
            publication_date = date.fromisoformat(str(publication.get("date", ""))[:10])
            if publication_date > cutoff or publication_date > deadline: errors.append("publication_after_cutoff")
        except ValueError:
            errors.append("publication_date_unresolved")
        if not publication.get("source_id") or not publication.get("supported_expertise"):
            errors.append("publication_evidence_incomplete")
        publications.append({k: publication[k] for k in PUBLICATION_FIELDS if k in publication})
    if not publications: errors.append("no_dated_publication_evidence")
    if errors: raise ContractError("Invalid persona: " + ", ".join(sorted(set(errors))))
    sanitized = {k: profile[k] for k in PROFILE_FIELDS if k in profile}
    sanitized["publications"] = publications
    return sanitized


def validate_assignments(assignments, profiles, *, expected_slots, call_deadline):
    if len(assignments) != expected_slots: raise ContractError("Persona assignment count does not equal eligible native size")
    seen, personas, validated = set(), set(), []
    for row in assignments:
        slot = row.get("slot_id")
        if slot is None or slot in seen: raise ContractError("Missing/duplicate persona slot")
        seen.add(slot)
        persona_id = row.get("persona_id")
        if persona_id not in profiles: raise ContractError("Assignment references unknown persona")
        if persona_id in personas: raise ContractError("Matched persona panels require distinct profiles; do not recycle")
        personas.add(persona_id)
        profile = sanitize_persona(profiles[row["persona_id"]], call_deadline=call_deadline)
        validated.append({**row, "payload": profile, "payload_hash": canonical_hash(profile)})
    return validated
