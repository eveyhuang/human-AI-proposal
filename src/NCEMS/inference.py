"""Explicit single-call inference contracts; descriptive is the default.

Size-matching draws are sensitivity distributions, never independent samples
or population confidence intervals. No endpoint acquires a p-value implicitly.
"""
from __future__ import annotations

import hashlib
import json
import math
import random


def support_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str,
                                    separators=(",", ":")).encode()).hexdigest()


def _adjust(values, method, family_size=None):
    """Multiplicity with unavailable cells retained in the declared family."""
    n = max(len(values), family_size or 0)
    ordered = sorted((p, i) for i, p in enumerate(values) if p is not None)
    result = [None] * len(values)
    if method == "holm":
        previous = 0.0
        for rank, (p, i) in enumerate(ordered):
            previous = max(previous, min(1.0, p * (n - rank)))
            result[i] = previous
    elif method == "bh":
        previous = 1.0
        for rank in range(len(ordered) - 1, -1, -1):
            p, i = ordered[rank]
            previous = min(previous, p * n / (rank + 1))
            result[i] = min(1.0, previous)
    else:
        raise ValueError("Unsupported multiplicity method")
    return result


def validate_policy(policy):
    policy = {"name": policy} if isinstance(policy, str) else dict(policy)
    name = policy.get("name", "descriptive_v1")
    if name not in {"descriptive_v1", "paired_sign_flip_v1"}:
        raise ValueError("Unsupported single-call inference policy: " + name)
    if name == "paired_sign_flip_v1":
        for field in ("exchangeability", "unit", "reviewer_dependence", "estimand", "null"):
            if not policy.get(field):
                raise ValueError("Paired sign-flip requires explicit " + field)
        if policy["unit"] not in {"independent_target", "independent_replicate"}:
            raise ValueError("Individual sequential slots and matched draws are not independent units")
        if not isinstance(policy.get("draws", 9999), int) or policy.get("draws", 9999) < 1:
            raise ValueError("Positive sign-flip draw count required")
    policy["name"] = name
    return policy


def evaluate(metric_rows, policy="descriptive_v1", support_registry=None):
    """Return rows with honest uncertainty and declared family corrections.

Optional paired sign-flip operates ONLY on caller-supplied independent scalar
unit effects with unique unit IDs and an explicit exchangeability declaration.
It does not treat generated size-matching draws as replicates.
"""
    policy = validate_policy(policy)
    registry = support_registry or {}
    result = []
    for original in metric_rows:
        row = dict(original)
        effect = row.get("effect")
        supported = effect is not None and math.isfinite(float(effect))
        support = registry.get(row.get("support_hash"), {})
        row.update(inference_policy=policy["name"], p_value=None, p_adjusted=None,
                   interval=None, interval_type=None,
                   estimand=policy.get("estimand", "observed_matched_human_ai_effect"),
                   method="descriptive", unit="realized_panel" if row.get("task") == "reviews" else "realized_proposal_set",
                   null=policy.get("null"), assumptions=[], seed=policy.get("seed", 20261120),
                   draw_count=len(row.get("draw_effects", [])),
                   inference_status="descriptive" if supported else "unsupported")
        if not row.get("support_hash"):
            row["support_hash"] = support_hash(support)
        draws = [float(x) for x in row.get("draw_effects", []) if x is not None and math.isfinite(float(x))]
        if supported and len(draws) > 1:
            # Empirical quantile without importing numerical libraries at import time.
            ordered = sorted(draws)
            row["interval"] = [ordered[int((len(ordered) - 1) * .025)],
                               ordered[int((len(ordered) - 1) * .975)]]
            row["interval_type"] = "matched_without_replacement_sensitivity_range"
        sequential = row.get("condition") == "G-sequential-different" or "sequential" in row.get("contrast", "")
        if row.get('task')=='reviews' and (row.get('condition')=='R-focus-diverse' or 'R-focus-diverse' in row.get('contrast','')):
            row['within_panel_dependence']='sequential_previous_review_context'
            row['review_resampling_unit']='target_panel_or_independent_chain_replicate'
        if sequential:
            row["between_chain_variance_status"] = "between_chain_variance_unavailable"
        if policy["name"] == "paired_sign_flip_v1" and supported:
            units = row.get("independent_unit_effects", [])
            if sequential and policy["unit"] != "independent_replicate":
                row["inference_status"] = "unsupported_sequential_unit"
            elif len(units) < 2:
                row["inference_status"] = "independent_unit_effects_unavailable"
            else:
                ids = [u["unit_id"] for u in units]
                if len(set(ids)) != len(ids):
                    raise ValueError("Independent unit IDs must be unique")
                values = [float(u["effect"]) for u in units]
                if not all(math.isfinite(v) for v in values):
                    raise ValueError("Nonfinite independent unit effects")
                if not math.isclose(float(effect), sum(values) / len(values), rel_tol=1e-9, abs_tol=1e-12):
                    raise ValueError("Reported effect must equal the mean of supplied independent unit effects")
                if sequential:
                    row["between_chain_variance_status"] = "independent_replicates_supplied"
                rng = random.Random(policy.get("seed", 20261120))
                observed = abs(sum(values) / len(values))
                b = policy.get("draws", 9999)
                hits = sum(abs(sum(v * rng.choice((-1, 1)) for v in values) / len(values)) >= observed
                           for _ in range(b))
                row.update(p_value=(hits + 1) / (b + 1), method="paired_sign_flip_monte_carlo",
                           unit=policy["unit"], assumptions=[policy["exchangeability"], policy["reviewer_dependence"]],
                           draw_count=b, inference_status="supported", interval=None, interval_type=None)
        result.append(row)
    # Only explicitly tagged aggregate primary cells enter the nine-cell family.
    primary = [i for i, r in enumerate(result) if r.get("primary") and not r.get("target_uid")]
    if len(primary) > 9:
        raise ValueError("Primary family contains more than nine endpoint/model cells; stratify replicates first")
    for i, adjusted in zip(primary, _adjust([result[i]["p_value"] for i in primary], "holm", 9)):
        result[i].update(p_adjusted=adjusted, multiplicity_family="primary_biolinkbert_nine", family_size=9,
                         correction="holm")
    secondary = {}
    for i, r in enumerate(result):
        family = r.get("secondary_family")
        if family and i not in primary:
            secondary.setdefault(family, []).append(i)
    for family, indices in secondary.items():
        for i, adjusted in zip(indices, _adjust([result[i]["p_value"] for i in indices], "bh")):
            result[i].update(p_adjusted=adjusted, multiplicity_family=family, family_size=len(indices), correction="bh")
    return result
