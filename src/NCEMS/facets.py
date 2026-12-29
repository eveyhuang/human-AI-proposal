"""NCEMS set/panel diversity with explicit support and encoder strata.

Inputs are one prepared embedding record per source/representation/component/
stance, including null vectors for genuine absence or unavailable measurements.
No claim is treated as an independent review. Imports remain network-free.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from itertools import combinations
import math
import random

from .inference import support_hash

PRESENCE = ("present", "absent", "not_applicable", "unresolved", "failure")
METRICS = {
    "spread": ("mean_pairwise_cosine_v1", "log_ratio", 2),
    "vendi_q1": ("cosine_gram_entropy_v1", "log_ratio", 2),
    "ripley_excess": ("integrated_neighbor_excess_pooled_same_size_v1", "difference", 2),
    "coverage": ("strict_knn_ball_coverage_v1", "difference", "k_plus_two"),
    "density": ("strict_knn_ball_density_v1", "cross_reference", "k_plus_one"),
    "nearest_neighbor": ("cosine_nearest_neighbor_mean_v1", "difference", 2),
    "mmd2": ("rbf_unbiased_clipped_zero_v1", "displacement", 2),
    "wasserstein": ("uniform_cosine_optimal_assignment_v1", "displacement", 2),
    "participation_ratio": ("centered_spectrum_participation_ratio_v1", "difference", 2),
    "effective_rank": ("centered_spectrum_entropy_rank_v1", "difference", 2),
    "simpson_similarity": ("cosine_spectrum_gini_v1", "difference", 2),
    "simpson_categorical": ("category_gini_v1", "difference", 2),
    "region_coverage": ("occupied_compatible_regions_fraction_v1", "difference", 2),
    "mesh_coverage": ("unique_mesh_descriptors_v1", "difference", 2),
}
VIEW = ("task", "encoder_key", "representation", "component", "stance")
CELL = ("model", "condition", "replicate")


def _finite(x):
    return float(x) if x is not None and math.isfinite(float(x)) else None


def normalize_records(records):
    """Validate one vector per source/view; keep encoder spaces separate."""
    import numpy as np
    result, seen, dimensions = [], set(), {}
    for original in records:
        row = dict(original)
        row["sample_uid"] = row.get("sample_uid", row.get("source_uid"))
        if not row["sample_uid"]:
            raise ValueError("A source/sample UID is required")
        row["task"] = row.get("task", "reviews" if row.get("entity_kind") == "review" else "proposals")
        if row["task"] not in {"proposals", "reviews"}:
            raise ValueError("Unknown task")
        row["origin"] = "human" if row.get("origin") in {"human", "applicant"} else row.get("origin")
        if row["origin"] not in {"human", "ai"}:
            raise ValueError("Unknown source origin")
        row["target_uid"] = row.get("target_uid", row.get("proposal_uid")) if row["task"] == "reviews" else None
        if row["task"] == "reviews" and not row["target_uid"]:
            raise ValueError("Review representation needs target UID")
        row["replicate"] = row.get("replicate", row.get("replicate_id", 1))
        row["encoder_key"] = row.get("encoder_key") or row.get("provenance", {}).get("encoder_key")
        if not row["encoder_key"]:
            raise ValueError("Explicit encoder_key is required; spaces cannot be mixed")
        for name in ("representation", "component", "stance"):
            row[name] = row.get(name) or ("whole" if name != "representation" else "unspecified")
        row["presence_state"] = row.get("presence_state", row.get("presence_status", "present" if row.get("vector") is not None else "unresolved"))
        if row["presence_state"] not in PRESENCE:
            raise ValueError("Unknown presence state")
        if row["origin"] == "ai" and (not row.get("model") or not row.get("condition")):
            raise ValueError("AI records need model and condition")
        identity = (row["sample_uid"],) + tuple(row[k] for k in VIEW)
        if identity in seen:
            raise ValueError("Duplicate source/view; claims must be aggregated before analysis")
        seen.add(identity)
        vector = row.get("vector", row.get("embedding"))
        if row["presence_state"] == "present":
            a = np.asarray(vector, dtype=float)
            if a.ndim != 1 or not len(a) or not np.isfinite(a).all() or np.linalg.norm(a) <= 0:
                raise ValueError("Present rows require finite nonzero vectors")
            key = row["encoder_key"]
            if key in dimensions and dimensions[key] != len(a):
                raise ValueError("Inconsistent dimensions inside one encoder branch")
            dimensions[key] = len(a)
            row["vector"] = (a / np.linalg.norm(a)).tolist()
        elif vector is not None:
            raise ValueError("Nonpresent rows must have null vectors")
        result.append(row)
    return result


def _settings(config):
    c = dict(config or {})
    nested = c.get("analysis", {})
    c = {**nested, **c}
    c.setdefault("seed", 20261120)
    c.setdefault("matching_draws", 32)
    c.setdefault("reference_draws", 64)
    c.setdefault("neighborhood_k", 3)
    c.setdefault("metrics", list(METRICS))
    for key in ("matching_draws", "reference_draws", "neighborhood_k"):
        if not isinstance(c[key], int) or c[key] < 1:
            raise ValueError(key + " must be a positive integer")
    if any(m not in METRICS for m in c["metrics"]):
        raise ValueError("Unknown metric ID")
    return c


def _presence(rows, expected_ids=None):
    counts = Counter(r["presence_state"] for r in rows)
    observed = {r["sample_uid"] for r in rows}
    expected = set(expected_ids) if expected_ids is not None else observed
    if not observed <= expected:
        raise ValueError("Observed records outside declared eligible support")
    missing = len(expected - observed)
    counts["unresolved"] += missing
    resolved = counts["present"] + counts["absent"]
    return {"native_n": len(expected), "observed_n": len(rows), "missing_record_n": missing,
            **{name: counts[name] for name in PRESENCE},
            "present_fraction_eligible": counts["present"] / len(expected) if expected else None,
            "present_fraction_resolved_applicable": counts["present"] / resolved if resolved else None,
            "denominator_status": "declared_eligible" if expected_ids is not None else "available_source_inventory"}


def _effect(human, ai, kind):
    if ai is None or (kind not in {"displacement", "cross_reference"} and human is None):
        return None, "undefined_metric", None
    if kind == "log_ratio":
        if human <= 0 or ai <= 0:
            return None, "nonpositive_log_ratio", ai - human
        return math.log(ai / human), "supported", ai - human
    if kind in {"displacement", "cross_reference"}:
        return ai, "supported", None
    return ai - human, "supported", ai - human


def _compare(human, ai, metadata, config, registry, *, support_mode="presence_conditioned", seed_key=None):
    import numpy as np
    import diversity_facets as df
    from scipy.optimize import linear_sum_assignment
    h = sorted((r for r in human if r["presence_state"] == "present"), key=lambda r: r["sample_uid"])
    a = sorted((r for r in ai if r["presence_state"] == "present"), key=lambda r: r["sample_uid"])
    n = min(len(h), len(a)); k = config["neighborhood_k"]
    seed_metadata = {k: v for k, v in metadata.items() if k != "encoder_key"}
    seed = support_hash([config["seed"], seed_key or seed_metadata, support_mode])
    rng = random.Random(seed)
    draw_n = config["matching_draws"] if n and (len(h) > n or len(a) > n) else 1
    samples = [(rng.sample(h, n), rng.sample(a, n)) for _ in range(draw_n)]
    support = {"human_available": [r["sample_uid"] for r in h], "ai_available": [r["sample_uid"] for r in a],
               "draws": [{"human": [r["sample_uid"] for r in hs], "ai": [r["sample_uid"] for r in ass]} for hs, ass in samples],
               "seed": seed, "mode": support_mode}
    sh = support_hash(support); registry[sh] = support
    # Frozen within this comparison, shared across all size-matching draws.
    null_mean = radii = sigma = None
    if n >= 2 and any(m in config["metrics"] for m in ("ripley_excess", "mmd2")):
        pooled = np.asarray([r["vector"] for r in h + a])
        if "ripley_excess" in config["metrics"] and config.get("ripley_radii") is not None:
            radii = np.asarray(config["ripley_radii"], dtype=float)
            if len(radii) < 2 or not np.isfinite(radii).all() or np.any(np.diff(radii) <= 0):
                raise ValueError("Ripley radii must be finite and strictly increasing")
            radius_policy = "frozen_explicit_radii"
        elif "ripley_excess" in config["metrics"]:
            distances = df.cosine_dist(pooled)[np.triu_indices(len(pooled), 1)]
            lo, hi = np.quantile(distances, [.01, .5])
            radii = np.linspace(lo, hi, 32)
            radius_policy = "comparison_pooled_cosine_q01_q50_32"
        if "ripley_excess" in config["metrics"]:
            nullrng = random.Random(support_hash([seed, "ripley_null"]))
            null_mean = np.mean([df.ripley_K(pooled[nullrng.sample(range(len(pooled)), n)], radii)
                                 for _ in range(config["reference_draws"])], axis=0)
        if "mmd2" in config["metrics"]:
            sigma = config.get("rbf_sigma") or df.median_pairwise_distance(pooled)
            if not math.isfinite(float(sigma)) or sigma <= 0:
                raise ValueError("Positive frozen RBF bandwidth required")
    output = []
    for metric in config["metrics"]:
        formula, kind, minimum = METRICS[metric]
        minimum = k + 2 if minimum == "k_plus_two" else k + 1 if minimum == "k_plus_one" else minimum
        values, effects, differences, reason = [], [], [], None
        if n < minimum:
            reason = "insufficient_support"
        else:
            for hs, ass in samples:
                H, A = np.asarray([r["vector"] for r in hs]), np.asarray([r["vector"] for r in ass])
                hv = av = None
                if metric == "spread": hv, av = df.mean_pairwise(H), df.mean_pairwise(A)
                elif metric == "vendi_q1": hv, av = df.vendi_scores(H, qs=(1,))[1], df.vendi_scores(A, qs=(1,))[1]
                elif metric == "ripley_excess": hv, av = df.ripley_excess_area(H, radii, null_mean), df.ripley_excess_area(A, radii, null_mean)
                elif metric == "coverage": hv, av = df.loo_self_coverage(H, k=k), df.coverage_density(H, A, k=k)["coverage"]
                elif metric == "density": av = df.coverage_density(H, A, k=k)["density"]
                elif metric == "nearest_neighbor": hv, av = df.nn_isolation(H), df.nn_isolation(A)
                elif metric == "mmd2": av = df.mmd2_rbf(H, A, sigma=float(sigma))
                elif metric == "wasserstein":
                    cost = df.cosine_dist(H, A); ii, jj = linear_sum_assignment(cost); av = float(cost[ii, jj].mean())
                elif metric == "participation_ratio": hv, av = df.participation_ratio(H), df.participation_ratio(A)
                elif metric == "effective_rank": hv, av = df.effective_rank(H), df.effective_rank(A)
                elif metric == "simpson_similarity": hv, av = df.simpson_similarity(H), df.simpson_similarity(A)
                elif metric in {"simpson_categorical", "region_coverage", "mesh_coverage"}:
                    compatibility = config.get("literature_compatibility", {}).get(metadata["encoder_key"], {})
                    field = "mesh_terms" if metric == "mesh_coverage" else "region_id"
                    if not compatibility.get("corpus_hash") or not compatibility.get("map_hash") or any(r.get(field) is None for r in hs + ass):
                        reason = "compatible_literature_mapping_unavailable"; break
                    if metric == "mesh_coverage":
                        hv, av = (df.mesh_coverage([r[field] for r in rs])["n_mesh"] for rs in (hs, ass))
                    elif metric == "simpson_categorical":
                        hv, av = (df.simpson_categorical([r[field] for r in rs])["gini"] for rs in (hs, ass))
                    elif compatibility.get("n_regions_total", 0) > 0:
                        hv, av = (df.region_coverage([r[field] for r in rs], compatibility["n_regions_total"])["frac_regions"] for rs in (hs, ass))
                    else:
                        reason = "region_denominator_unavailable"; break
                hv, av = _finite(hv), _finite(av)
                effect, status, difference = _effect(hv, av, kind)
                values.append((hv, av)); effects.append(effect); differences.append(difference)
                if status != "supported": reason = status
        mean = lambda xs: sum(v for v in xs if v is not None) / sum(v is not None for v in xs) if any(v is not None for v in xs) else None
        valid = [e for e in effects if e is not None]
        row = {**metadata, "metric": metric, "formula_version": formula, "effect_type": kind,
               "status": "supported" if valid and len(valid) == len(effects) else "unsupported",
               "reason": reason, "support_mode": support_mode, "human_native_n": len(human), "ai_native_n": len(ai),
               "human_present_n": len(h), "ai_present_n": len(a), "matched_n": n,
               "human_value": mean([v[0] for v in values]), "ai_value": mean([v[1] for v in values]),
               "effect": mean(valid) if valid and len(valid) == len(effects) else None,
               "difference_sensitivity": mean(differences), "draw_effects": effects,
               "support_hash": sh, "seed": config["seed"], "draw_count": draw_n,
               "p_value": None, "primary": False}
        independent = metadata.get("condition") in {"G-independent", "R-independent"}
        whole = metadata.get("component") in {"whole", "all"} and metadata.get("stance") in {"whole", "all"}
        primary_view = metadata.get("representation") == (config.get("primary_representation", "scientific_abstract_v1") if metadata["task"] == "proposals" else config.get("review_representation", "appraisal_provisional"))
        row["primary"] = bool(metadata.get("encoder_key") == config.get("primary_encoder", "biolinkbert") and independent and whole and primary_view and
                              (metric == "spread" or metric == "vendi_q1" and metadata["task"] == "proposals") and support_mode == "presence_conditioned")
        if metric == "ripley_excess" and radii is not None:
            row.update(radii=radii.tolist(), null_mean=null_mean.tolist(), reference_draws=config["reference_draws"],
                       reference_policy="pooled_without_replacement_same_matched_n", radius_policy=radius_policy)
        if metric == "mmd2": row.update(rbf_sigma=float(sigma) if sigma is not None else None)
        if metric == "wasserstein": row["solver"] = "scipy_linear_sum_assignment_uniform_equal_n_exact"
        if metric in {"coverage", "density"}: row["neighborhood_k"] = k
        output.append(row)
    return output


def _aggregate_reviews(rows, registry):
    groups = defaultdict(list)
    for row in rows:
        key = tuple(row[k] for k in VIEW + CELL) + (row["metric"], row["support_mode"])
        groups[key].append(row)
    output = []
    for group in groups.values():
        supported = [r for r in group if r["effect"] is not None]
        row = dict(group[0]); row["target_uid"] = None
        row["supported_target_ids"] = sorted(r["target_uid"] for r in supported)
        row["eligible_target_ids"] = sorted(r["target_uid"] for r in group)
        row["target_n"] = len(supported); row["eligible_target_n"] = len(group)
        row["status"] = "supported" if supported else "unsupported"
        row["reason"] = None if supported else "no_supported_target_panels"
        for key in ("effect", "human_value", "ai_value", "difference_sensitivity"):
            vals = [r[key] for r in supported if r.get(key) is not None]
            row[key] = sum(vals) / len(vals) if vals else None
        row["draw_effects"] = []  # targets are paired units, not independent matching draws
        row["aggregation"] = "equal_supported_target_weight"
        row["matched_n"] = None
        for key in ("human_native_n", "ai_native_n", "human_present_n", "ai_present_n"):
            row[key] = sum(r[key] for r in group)
        support = {"target_support": {r["target_uid"]: r["support_hash"] for r in supported}}
        row["support_hash"] = support_hash(support); registry[row["support_hash"]] = support
        row["target_effects"] = [{"target_uid": r["target_uid"], "effect": r["effect"]} for r in supported]
        target_fields = ("radii", "null_mean", "rbf_sigma", "radius_policy", "reference_draws", "neighborhood_k")
        row["target_metric_metadata"] = {r["target_uid"]: {k: r[k] for k in target_fields if k in r} for r in group}
        for key in target_fields: row.pop(key, None)
        output.append(row)
    return output


def compute(records, *, config=None, expected_members=None):
    """Compute proposal comparisons and target-paired review facets.

``expected_members`` may map a group hash (task,origin,model,condition,replicate,
target) to eligible source IDs; otherwise denominators are explicitly labeled
the available source inventory. Missing per-view rows become unresolved.
"""
    records = normalize_records(records); config = _settings(config)
    expected_members = expected_members if expected_members is not None else config.get("expected_members")
    if isinstance(expected_members, list):
        # These are analysis availability rows, never fabricated source text or
        # embedding inputs. Preserve scheduled cells even with no returned text.
        view_list = {tuple(r[k] for k in VIEW) for r in records}
        identities = {(r["sample_uid"],) + tuple(r[k] for k in VIEW) for r in records}
        additional = []
        for member in expected_members:
            if not isinstance(member, dict):
                raise ValueError("Expected member lists require metadata, not bare IDs")
            uid = member.get("sample_uid", member.get("source_uid"))
            task = member.get("task", "reviews" if member.get("entity_kind") == "review" else "proposals")
            for view in view_list:
                if view[0] != task or (member.get("encoder_key") and member["encoder_key"] != view[1]): continue
                identity = (uid,) + view
                if identity in identities: continue
                additional.append({**member, **dict(zip(VIEW, view)), "sample_uid": uid,
                                   "presence_state": "unresolved", "vector": None,
                                   "availability_reason": "scheduled_source_not_available_in_this_view"})
                identities.add(identity)
        records.extend(normalize_records(additional))
        config["expected_members"] = {}
        declared = True
    else:
        declared = False
    groups, inventory = defaultdict(list), defaultdict(set)
    for row in records:
        groups[tuple(row[k] for k in VIEW)].append(row)
        key = (row["task"], row["origin"], row.get("model") if row["origin"] == "ai" else None,
               row.get("condition") if row["origin"] == "ai" else None,
               row["replicate"] if row["origin"] == "ai" else None, row["target_uid"])
        inventory[key].add(row["sample_uid"])
    all_rows, presence, attention, registry = [], [], [], {}
    for view, group in sorted(groups.items(), key=lambda x: str(x[0])):
        base = dict(zip(VIEW, view)); by_source = defaultdict(list)
        for row in group:
            key = (row["origin"], row.get("model") if row["origin"] == "ai" else None,
                   row.get("condition") if row["origin"] == "ai" else None,
                   row["replicate"] if row["origin"] == "ai" else None, row["target_uid"])
            by_source[key].append(row)
        # Include source groups that have no row at all in this view.
        for invkey, ids in inventory.items():
            if invkey[0] != base["task"]: continue
            skey = invkey[1:]
            rows = by_source.get(skey, [])
            explicit = config.get("expected_members", {}).get(support_hash(invkey))
            counts = _presence(rows, explicit if explicit is not None else ids)
            if explicit is None: counts["denominator_status"] = "declared_eligible" if declared else "available_source_inventory"
            entry = {**base, **dict(zip(("origin", "model", "condition", "replicate", "target_uid"), skey)), **counts}
            presence.append(entry)
            if base["task"] == "reviews": attention.append({**entry, "attention_fraction": counts["present_fraction_eligible"]})
        ai_cells = sorted({tuple(r[k] for k in CELL) for r in group if r["origin"] == "ai"}, key=str)
        for cell in ai_cells:
            targets = sorted({r["target_uid"] for r in group if r["task"] == "reviews"}) if base["task"] == "reviews" else [None]
            panel_rows = []
            for target in targets:
                h = [r for r in group if r["origin"] == "human" and r["target_uid"] == target]
                a = [r for r in group if r["origin"] == "ai" and tuple(r[k] for k in CELL) == cell and r["target_uid"] == target]
                meta = {**base, **dict(zip(CELL, cell)), "target_uid": target}
                panel_rows.extend(_compare(h, a, meta, config, registry))
            all_rows.extend(panel_rows)
            if base["task"] == "reviews": all_rows.extend(_aggregate_reviews(panel_rows, registry))
    # Multi-call callers can run a separately declared contrast family after
    # saving the per-call facets; existing NCEMS behavior remains the default.
    contrasts = direct_contrasts(records, config=config, registry=registry) if config.get('include_contrasts', True) else []
    fixture_only = any(r.get("fixture_only") or r.get("provenance", {}).get("encoder_descriptor", {}).get("fixture_only") for r in records)
    return {"schema_version": "ncems_facets_v1", "fixture_only": fixture_only, "metric_rows": all_rows, "presence": presence,
            "attention": attention, "contrasts": contrasts, "support_registry": registry,
            "settings": {k: config[k] for k in ("seed", "matching_draws", "reference_draws", "neighborhood_k")}}


def direct_contrasts(records, *, config=None, registry=None):
    """Direct condition and component/stance differences on explicit support.

Condition comparisons align generated *slot identities*, not source IDs from
different interventions. Components/stances align the same source IDs. Human
support is intersected before any draw; review effects retain target pairing.
"""
    config = _settings(config); registry = registry if registry is not None else {}
    # Inputs from compute are normalized; normalize independent calls as well.
    records = normalize_records(records)
    buckets = defaultdict(list)
    for r in records:
        key = (r["task"], r["encoder_key"], r["target_uid"])
        buckets[key].append(r)
    output = []
    for (task, encoder, target), group in buckets.items():
        human_views, ai_views = defaultdict(list), defaultdict(list)
        for row in group:
            if row['presence_state'] != 'present': continue
            view = tuple(row[k] for k in ('representation', 'component', 'stance'))
            if row['origin'] == 'human': human_views[view].append(row)
            else: ai_views[(tuple(row[k] for k in CELL), view)].append(row)
        cells = {tuple(r[k] for k in CELL) for r in group if r["origin"] == "ai"}
        views = sorted({tuple(r[k] for k in ("representation", "component", "stance")) for r in group})
        if config.get('contrast_components') is not None:
            views=[v for v in views if v[1] in config['contrast_components']]
        baseline = "G-independent" if task == "proposals" else "R-independent"
        jobs = []
        for cell in sorted(cells, key=str):
            model, condition, replicate = cell
            if condition != baseline and (model, baseline, replicate) in cells:
                for view in views: jobs.append((cell, (model, baseline, replicate), view, view, "condition"))
            # Pair component contrasts within a representation/stance, plus W-S.
            for left, right in combinations(views, 2):
                if left[0] != right[0]: continue
                component_pair = left[2] == right[2] and left[1] != right[1] and "whole" not in (left[1], right[1])
                stance_pair = left[1] == right[1] and {left[2], right[2]} in ({"strength", "weakness"}, {"strengths", "weaknesses"})
                if stance_pair:
                    left, right = (left, right) if left[2].startswith("weak") else (right, left)
                if component_pair or stance_pair: jobs.append((cell, cell, left, right, "component" if component_pair else "stance"))
        for lc, rc, lv, rv, axis in jobs:
            lh, rh = human_views.get(lv, []), human_views.get(rv, [])
            la, ra = ai_views.get((lc, lv), []), ai_views.get((rc, rv), [])
            common_h = {r["sample_uid"] for r in lh} & {r["sample_uid"] for r in rh}
            lh = [r for r in lh if r["sample_uid"] in common_h]; rh = [r for r in rh if r["sample_uid"] in common_h]
            key = (lambda r: r.get("slot", r.get("slot_index", r.get("reviewer_slot")))) if axis == "condition" else (lambda r: r["sample_uid"])
            lm, rm = {key(r): r for r in la}, {key(r): r for r in ra}
            reason = None
            if None in lm or None in rm or len(lm) != len(la) or len(rm) != len(ra):
                reason = "comparable_unique_slot_identity_unavailable"
                common_a = set()
            else: common_a = set(lm) & set(rm)
            la = [lm[k] for k in sorted(common_a, key=str)]; ra = [rm[k] for k in sorted(common_a, key=str)]
            # Use common slot IDs for matching RNG order, preserving originals in support.
            # Equal prefiltered sizes guarantee the same source membership in both arms.
            n = min(len(lh), len(la)); seed_key = [task, target, lc, rc, lv, rv]
            rng = random.Random(support_hash([config["seed"], seed_key]))
            hkeep = set(rng.sample(sorted(common_h), n))
            akeep = set(rng.sample(sorted(common_a, key=str), n))
            lh = [r for r in lh if r["sample_uid"] in hkeep]; rh = [r for r in rh if r["sample_uid"] in hkeep]
            la = [r for r in la if key(r) in akeep]; ra = [r for r in ra if key(r) in akeep]
            meta = {"task": task, "encoder_key": encoder, "target_uid": target}
            paired_config = dict(config)
            if n >= 2 and any(m in config["metrics"] for m in ("ripley_excess", "mmd2")):
                import numpy as np
                import diversity_facets as df
                shared_pool = np.asarray([r["vector"] for r in lh + la + ra])
                if "ripley_excess" in config["metrics"] and config.get("ripley_radii") is None:
                    distances = df.cosine_dist(shared_pool)[np.triu_indices(len(shared_pool), 1)]
                    lo, hi = np.quantile(distances, [.01, .5])
                    # A zero-width integration domain means all pooled distances
                    # coincide. Use the declared [0,2] domain for this degeneracy.
                    paired_config["ripley_radii"] = np.linspace(lo, hi, 32).tolist() if hi > lo else np.linspace(0, 2, 32).tolist()
                if "mmd2" in config["metrics"] and config.get("rbf_sigma") is None:
                    paired_config["rbf_sigma"] = df.median_pairwise_distance(shared_pool)
            def compare(h, a, cell, view):
                return _compare(h, a, {**meta, **dict(zip(CELL, cell)), **dict(zip(("representation", "component", "stance"), view))}, paired_config, registry, support_mode="common_support", seed_key=seed_key)
            left, right = compare(lh, la, lc, lv), compare(rh, ra, rc, rv)
            for l, r in zip(left, right):
                effect = l["effect"] - r["effect"] if l["effect"] is not None and r["effect"] is not None else None
                support = {"left": l["support_hash"], "right": r["support_hash"], "human_ids": sorted(hkeep), "slot_or_sample_ids": sorted(akeep, key=str)}
                sh = support_hash(support); registry[sh] = support
                output.append({**meta, "model": lc[0], "replicate": lc[2], "condition": lc[1],
                               "contrast": lc[1] + " minus " + rc[1] if axis == "condition" else str(lv) + " minus " + str(rv),
                               "contrast_axis": axis, "left_view": lv, "right_view": rv,
                               "metric": l["metric"], "effect": effect, "left_effect": l["effect"], "right_effect": r["effect"],
                               "matched_n": n, "status": "supported" if effect is not None else "unsupported",
                               "reason": reason or (None if effect is not None else "insufficient_common_support_or_undefined_metric"),
                               "support_mode": "common_support", "support_hash": sh, "primary": False, "p_value": None,
                               "shared_radii": paired_config.get("ripley_radii") if l["metric"] == "ripley_excess" else None,
                               "shared_rbf_sigma": paired_config.get("rbf_sigma") if l["metric"] == "mmd2" else None})
    # Target contrasts are paired first, then averaged on their common targets.
    grouped = defaultdict(list)
    for row in output:
        if row["task"] == "reviews":
            key = (row["encoder_key"], row["model"], row["condition"], row["replicate"], row["contrast"], row["metric"],
                   tuple(row['left_view']), tuple(row['right_view']))
            grouped[key].append(row)
    for rows in grouped.values():
        supported = [r for r in rows if r["effect"] is not None]
        if len({r['target_uid'] for r in rows}) != len(rows):
            raise ValueError('A review contrast view contains duplicate targets')
        aggregate = dict(rows[0]); aggregate["target_uid"] = None
        aggregate.update(effect=sum(r["effect"] for r in supported) / len(supported) if supported else None,
                         supported_target_ids=sorted(r["target_uid"] for r in supported), target_n=len(supported),
                         aggregation="equal_common_target_weight", matched_n=None,
                         status="supported" if supported else "unsupported")
        support = {"paired_target_support": {r["target_uid"]: r["support_hash"] for r in supported}}
        aggregate["support_hash"] = support_hash(support); registry[aggregate["support_hash"]] = support
        output.append(aggregate)
    return output
