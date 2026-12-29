"""Deterministic, balanced focus allocation at each target's native panel size."""
import random
from .novo_contracts import ContractError
from .provenance import canonical_hash

FOCUS_CATALOG = {
    "novelty": "Novelty relative to relevant prior scientific knowledge.",
    "feasibility": "Feasibility of the proposed methods, resources and schedule.",
    "domain_concern": "The call-specific scientific concern defined in the checked catalog.",
    "emerging_directions": "Scientific relevance to emerging directions, without rewarding hype.",
    "generalizability": "Scope and transferability of proposed conclusions.",
    "clinical_relevance": "Clinical or translational relevance where applicable to this call.",
    "mechanistic_insight": "Explanatory or mechanistic insight where appropriate.",
    "reproducibility": "Reproducibility and transparency of proposed research.",
    "risk_benefit": "Scientific risk and potential benefits under the call.",
    "measurement_validity": "Validity and reliability of proposed measurement and inference.",
}


def assign_focus_panels(targets, applicable_focuses, *, seed, allow_repeats=False, call_id=None):
    """Catalog applicability is a supplied scientific decision, never inferred here."""
    if not applicable_focuses or len(set(applicable_focuses)) != len(applicable_focuses):
        raise ContractError("Supply a nonempty unique call-applicable focus catalog")
    for focus in applicable_focuses:
        if focus not in FOCUS_CATALOG: raise ContractError(f"Unknown focus: {focus}")
    rng = random.Random(seed)
    counts = {focus: 0 for focus in applicable_focuses}
    records = []
    seen_targets = set()
    for target in sorted(targets, key=lambda row: row["proposal_uid"]):
        target_uid = target["proposal_uid"]
        if target_uid in seen_targets: raise ContractError("Duplicate target in focus schedule")
        seen_targets.add(target_uid)
        size = target.get("R_ci", target.get("R_ci_text"))
        if type(size) is not int or size < 0: raise ContractError("R_ci must be a nonnegative integer")
        if size > len(applicable_focuses) and not allow_repeats: raise ContractError("Panel exceeds applicable catalog; explicit repeat policy required")
        used = set()
        for slot in range(1, size + 1):
            if len(used) == len(applicable_focuses): used.clear()
            available = [focus for focus in applicable_focuses if focus not in used]
            smallest = min(counts[focus] for focus in available)
            selected = rng.choice(sorted(focus for focus in available if counts[focus] == smallest))
            used.add(selected); counts[selected] += 1
            records.append({"schema_version": "novo_focus_assignment_v1", "call_id": call_id,
                            "proposal_uid": target_uid, "slot_id": slot, "focus_id": selected,
                            "seed": seed, "algorithm_version": "balanced_least_used_v1",
                            "catalog_hash": canonical_hash(applicable_focuses)})
    return records
