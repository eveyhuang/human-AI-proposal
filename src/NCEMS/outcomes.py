"""Exploratory NCEMS scores/outcomes with matched scored panels."""
from __future__ import annotations

import math
import random
from collections import defaultdict
from NOVO.decision_outcome import auc
from .inference import support_hash


def analyze(records, funding, *, favorable_direction, allowed_values, seed=20261120):
    if favorable_direction not in {"higher", "lower"}:
        raise ValueError("Verified favorable score direction is required")
    if not allowed_values:
        raise ValueError("Verified score anchors are required")
    direction = 1 if favorable_direction == "higher" else -1
    human, ai, seen = defaultdict(list), defaultdict(lambda: defaultdict(list)), set()
    for row in records:
        target = row.get("target_uid", row.get("proposal_uid"))
        uid = row.get("review_uid", row.get("sample_uid"))
        if not target or not uid or uid in seen:
            raise ValueError("Unique review IDs and target IDs required for score analysis")
        seen.add(uid)
        raw = row.get("overall_score", row.get("score"))
        if raw is None:
            continue
        if not isinstance(raw, (int, float)) or isinstance(raw, bool) or not math.isfinite(raw) or raw not in allowed_values:
            raise ValueError("Score outside verified rubric")
        value = (uid, direction * float(raw))
        if row.get("origin") in {"human", "applicant"}:
            human[target].append(value)
        else:
            key = (row.get("model"), row.get("condition"), row.get("replicate", row.get("replicate_id", 1)))
            ai[key][target].append(value)
    summaries, panels = [], []
    for (model, condition, replicate), groups in sorted(ai.items(), key=lambda x: str(x[0])):
        hs, ass, outcomes, targets = [], [], [], []
        for target in sorted(set(human) & set(groups)):
            h, a = sorted(human[target]), sorted(groups[target])
            n = min(len(h), len(a))
            rng = random.Random(support_hash([seed, model, condition, replicate, target]))
            h = rng.sample(h, n); a = rng.sample(a, n)
            hm, am = sum(x[1] for x in h) / n, sum(x[1] for x in a) / n
            sd = lambda values: math.sqrt(sum((x[1] - sum(v[1] for v in values) / len(values)) ** 2 for x in values) / (len(values) - 1)) if len(values) >= 2 else None
            panels.append({"target_uid": target, "model": model, "condition": condition, "replicate": replicate,
                           "matched_n": n, "human_score": hm, "ai_score": am, "score_difference": am - hm,
                           "human_sd": sd(h), "ai_sd": sd(a), "human_ids": [x[0] for x in h], "ai_ids": [x[0] for x in a]})
            if target in funding and funding[target] is not None:
                hs.append(hm); ass.append(am); outcomes.append(funding[target]); targets.append(target)
        ha, aa = auc(hs, outcomes), auc(ass, outcomes)
        rank = None
        if len(hs) >= 2 and len(set(hs)) > 1 and len(set(ass)) > 1:
            from scipy.stats import spearmanr
            rank = float(spearmanr(hs, ass).statistic)
        summaries.append({"model": model, "condition": condition, "replicate": replicate,
                          "status": "supported" if ha["auc"] is not None else "unsupported",
                          "reason": ha["reason"], "human_auc": ha["auc"], "ai_auc": aa["auc"],
                          "auc_difference": aa["auc"] - ha["auc"] if ha["auc"] is not None else None,
                          "rank_spearman": rank, "target_ids": targets, "support_hash": support_hash(targets),
                          "n": len(targets), "positive_n": sum(outcomes), "negative_n": len(outcomes) - sum(outcomes),
                          "interpretation": "exploratory_institution_dependent", "favorable_direction": favorable_direction})
    return {"score_panels": panels, "outcome_summary": summaries}
