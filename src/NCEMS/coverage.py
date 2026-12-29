"""Disjoint calibrated geometry, explicitly distinct from scientific matching."""
from __future__ import annotations

import random
from NOVO.core_edge_analysis import partitions
from .inference import support_hash


def calibrate_threshold(human_records, *, calibration_n, reference_n, quantile=0.9, seed=20261120):
    """Calibrate with C against H; neither held-out T nor AI informs the cutoff."""
    import numpy as np
    from diversity_facets import cosine_dist
    rows = {r.get('sample_uid', r.get('source_uid')): r for r in human_records if r.get('vector') is not None}
    if len(rows) <= calibration_n + reference_n:
        return None
    split = partitions(list(rows), calibration_n=calibration_n, reference_n=reference_n, seed=seed)
    c = np.asarray([rows[uid]['vector'] for uid in split['C']])
    h = np.asarray([rows[uid]['vector'] for uid in split['H']])
    threshold = float(np.quantile(cosine_dist(c, h).min(axis=1), quantile))
    provenance = {'rule':'human_calibration_to_reference_nn_q90_v1', 'quantile':quantile,
                  'calibration_ids':split['C'], 'reference_ids':split['H'], 'seed':seed,
                  'calibration_vector_hash':support_hash({'C':c.tolist(), 'H':h.tolist()})}
    return {'threshold':threshold, 'threshold_provenance':provenance}


def geometric_omission(human_records, ai_records, *, calibration_n, reference_n,
                       threshold, threshold_provenance, seed=20261120):
    import numpy as np
    from diversity_facets import cosine_dist
    if not threshold_provenance:
        raise ValueError("Freeze threshold provenance before computing omission")
    if not 0 <= threshold <= 2:
        raise ValueError("Cosine distance threshold must be in [0,2]")
    def index(rows):
        result, seen = {}, set()
        for row in rows:
            uid = row.get("sample_uid", row.get("source_uid"))
            if not uid or uid in seen:
                raise ValueError("Coverage IDs must be unique")
            seen.add(uid)
            vector = row.get("vector")
            # Missing representations stay unavailable, never automatic misses.
            if vector is None:
                continue
            a = np.asarray(vector, dtype=float)
            if a.ndim != 1 or not len(a) or not np.isfinite(a).all() or np.linalg.norm(a) == 0:
                raise ValueError("Invalid coverage vector")
            result[uid] = a
        return result
    human_records, ai_records = list(human_records), list(ai_records)
    encoders = {r.get("encoder_key") for r in human_records + ai_records if r.get("encoder_key")}
    if len(encoders) > 1:
        raise ValueError("Coverage must use one encoder branch")
    h, a = index(human_records), index(ai_records)
    if set(h) & set(a):
        raise ValueError("Human and AI identities overlap")
    if len(a) < reference_n or len(h) <= calibration_n + reference_n:
        return {"status": "unsupported", "reason": "insufficient_disjoint_reference_support", "rows": [],
                "available_human": len(h), "available_ai": len(a)}
    part = partitions(list(h), calibration_n=calibration_n, reference_n=reference_n, seed=seed)
    aid = random.Random(seed).sample(sorted(a), reference_n)
    c = np.asarray([h[x] for x in part["C"]]); hr = np.asarray([h[x] for x in part["H"]])
    ar = np.asarray([a[x] for x in aid]); rows = []
    for uid in part["T"]:
        target = np.asarray([h[uid]])
        hd, ad = float(cosine_dist(target, hr).min()), float(cosine_dist(target, ar).min())
        hm, am = hd > threshold, ad > threshold
        rows.append({"target_uid": uid, "peripherality": float(cosine_dist(target, c).min()),
                     "human_nearest_distance": hd, "ai_nearest_distance": ad,
                     "human_miss": hm, "ai_miss": am, "excess_omission": int(am) - int(hm),
                     "matching_status": "geometric_screening_unvalidated"})
    identities = {**part, "A": aid}
    return {"status": "supported", "matching_status": "geometric_screening_unvalidated",
            "partition": identities, "support_hash": support_hash(identities),
            "threshold": threshold, "threshold_provenance": threshold_provenance, "rows": rows,
            "scientific_matching_status": "unavailable_without_independent_reference_evidence"}


def linked_match(target_relations, candidate_relations, *, scientific_validation=None):
    """Require ONE candidate to preserve the supplied relationship code set.

Codes must be source-linked externally adjudicated relations; this helper does
not derive scientific equivalence from strings or stitch candidates together.
"""
    if scientific_validation != "validated":
        return {"status": "unavailable", "reason": "independent_reference_evidence_required", "match": None}
    required = set(target_relations)
    if not required:
        return {"status": "unavailable", "reason": "target_relations_missing", "match": None}
    matches = [uid for uid, relations in candidate_relations.items() if required <= set(relations)]
    return {"status": "supported", "match": bool(matches), "candidate_ids": matches}
