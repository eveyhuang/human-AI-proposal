"""All-target call-local geometry and exploratory funding association for saved NOVO abstracts."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import hypergeom, rankdata, spearmanr
from sklearn.metrics import roc_auc_score

from NCEMS.pooled_figures import _array_records
from .cohort_analysis import exact_family_sign_flip
from .concept_inventory import ENCODERS, GROUPS, RUN
from .diversity_inference import adjust_pvalues, family_bootstrap
from .provenance import canonical_hash

VERSION = "coverage_funding_20261210"
EARLY = "novo_12calls_20261128_v1"
BULK = "gemini_all_calls_20261120_v1"
SEED = 20261210
DRAWS = 10000
AI = GROUPS[1:]


def read(path):
    return json.loads(path.read_text())


def jsonl(path):
    with path.open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


def load_funding(prepared):
    path = prepared / BULK
    outcomes = jsonl(path / "outcomes.jsonl")
    panels = jsonl(path / "review_panels.jsonl")
    flags = {"true": True, "false": False}
    labels = {r["proposal_uid"]: flags[str(r["funded_raw"]).lower()] for r in outcomes}
    panel_ids = {r["proposal_uid"] for r in panels}
    assert len(labels) == len(outcomes) == len(panels) == len(panel_ids) and panel_ids == labels.keys()
    audit = {
        "archived_funded_labels": len(labels), "funded": sum(labels.values()),
        "unfunded": len(labels) - sum(labels.values()),
        "legacy_mean_score_present": sum(r["mean_score_legacy"] not in (None, "") for r in outcomes),
        "human_targets_with_verified_scores": sum(r["R_ci_score"] > 0 for r in panels),
    }
    return labels, audit


def load_call(path, call, encoder):
    groups = defaultdict(list)
    hashes = {}
    for row in _array_records(path):
        if row["representation"] != "scientific_abstract_v1" or row["component"] != "whole" or row["stance"] != "whole":
            continue
        if row["vector"] is None:
            continue
        uid = row["sample_uid"]
        assert uid not in hashes and row["call_id"] == call and row["encoder_key"] == encoder
        hashes[uid] = row["source_hash"]
        groups[row["condition"]].append((uid, row["vector"]))
    for rows in groups.values():
        rows.sort(key=lambda item: item[0])
    return groups, hashes


def normalized(rows):
    values = np.asarray([r[1] for r in rows])
    lengths = np.linalg.norm(values, axis=1)
    assert np.isfinite(values).all() and np.allclose(lengths, 1., atol=1e-5)
    return values / lengths[:, None]


def miss_probability(close_count, pool_size, budget):
    """Exact expectation over equal-size samples drawn without replacement."""
    return hypergeom.pmf(0, pool_size, close_count, budget)


def call_geometry(groups, labels, context, rows):
    human = groups["human"]
    n = len(human)
    if n < 4 or any(len(groups[c]) < 2 for c in AI):
        return
    budget = min(n, *(len(groups[c]) for c in AI))
    auc_budget = min(n-1, budget)
    h = normalized(human)
    hh = 1 - np.clip(h @ h.T, -1, 1)
    np.fill_diagonal(hh, 0)
    loo = hh.copy()
    np.fill_diagonal(loo, np.inf)
    cutoff = float(np.quantile(loo.min(axis=1), .9))
    centroid = np.sqrt(np.clip(2 * hh.mean(axis=1) - hh.mean(), 0, None))
    density = (loo <= cutoff).sum(axis=1)
    edge_rank = (rankdata(centroid) - .5) / n
    funded = np.asarray([labels[i] for i, _ in human])
    scores = {"human": 1 - miss_probability(density, n-1, auc_budget)}
    forward = {}
    for condition in AI:
        a = normalized(groups[condition])
        inside = 1 - np.clip(h @ a.T, -1, 1) <= cutoff
        forward[condition] = miss_probability(inside.sum(axis=1), len(a), budget)
        reverse = miss_probability(inside.sum(axis=0), n, budget)
        scores[condition] = 1 - miss_probability(inside.sum(axis=1), len(a), auc_budget)
        rows["direction"].append(dict(
            **context, condition=condition, human_targets=n, ai_targets=len(a), reference_n=budget,
            human_without_ai=float(forward[condition].mean()), ai_without_human=float(reverse.mean())))
    mean_miss = np.mean(list(forward.values()), axis=0)
    correlation = spearmanr(centroid, mean_miss).statistic if np.ptp(centroid) and np.ptp(mean_miss) else np.nan
    rng = np.random.default_rng(SEED)
    tertiary = np.asarray([[mean_miss[indices].mean() for indices in
                            np.array_split(np.lexsort((rng.random(n), -density)), 3)] for _ in range(256)])
    rows["core_edge"].append(dict(
        **context, human_targets=n, reference_n=budget, q90_cutoff=cutoff, rho_centroid=correlation,
        **{k: float(v) for k, v in zip(("core_miss", "middle_miss", "edge_miss"), tertiary.mean(axis=0))},
        edge_minus_core=float((tertiary[:, 2] - tertiary[:, 0]).mean())))
    for i, (uid, _) in enumerate(human):
        rows["targets"].append(dict(
            **context, uid=uid, funded=bool(funded[i]), centroid_distance=centroid[i],
            call_edge_percentile=edge_rank[i], neighbors=density[i], mean_ai_miss=mean_miss[i]))
    if not funded.any() or funded.all():
        return
    for group, values in scores.items():
        rows["funding"].append(dict(
            **context, group=group, funded=int(funded.sum()), unfunded=int((~funded).sum()),
            reference_n=auc_budget, auc=roc_auc_score(funded, values)))


def summarize(frame, keys, columns, null=0):
    out = []
    for group, data in frame.groupby(keys, sort=False):
        for column in columns:
            effects = [dict(call_id=r.call, family_id=r.family, effect=getattr(r, column)-null)
                       for r in data.itertuples() if np.isfinite(getattr(r, column))]
            if not effects:
                continue
            fit = family_bootstrap(effects, draws=DRAWS, seed=SEED)
            lo, hi = fit["interval"]
            out.append(dict(zip(keys, group), metric=column, estimate=fit["estimate"]+null,
                            low=lo+null, high=hi+null, calls=fit["calls"], families=fit["families"],
                            sign_flip_p=exact_family_sign_flip(effects)))
    return pd.DataFrame(out)


def build(root):
    root = Path(root)
    prepared = root / "data/NOVO-data/prepared"
    folder = root / "configs/novo"
    cfg = read(folder / f"{RUN}.json")
    early = set(read(folder / f"{EARLY}.json")["calls"])
    dest = root / "results-NOVO" / RUN / VERSION
    dest.mkdir(parents=True, exist_ok=True)
    labels, audit = load_funding(prepared)
    rows = defaultdict(list)
    previous = {}
    all_humans = set()
    for encoder in ENCODERS:
        for call in cfg["calls"]:
            path = prepared / (EARLY if call in early else RUN) / call / encoder / "proposal_embeddings.json"
            groups, hashes = load_call(path, call, encoder)
            signature = canonical_hash(hashes)
            if encoder == ENCODERS[0]:
                previous[call] = signature
                all_humans.update(x[0] for x in groups["human"])
            else:
                assert previous[call] == signature, f"Inconsistent support for {call}"
            context = dict(encoder=encoder, call=call, family=cfg["call_families"][call])
            call_geometry(groups, labels, context, rows)
    assert len(all_humans) == 2083 and all_humans <= labels.keys()
    frames = {k: pd.DataFrame(v) for k, v in rows.items()}
    assert frames["core_edge"].groupby("encoder").call.nunique().eq(49).all()
    assert frames["targets"].groupby("encoder").uid.nunique().nunique() == 1
    core = summarize(frames["core_edge"], ["encoder"], ["rho_centroid", "core_miss", "middle_miss", "edge_miss", "edge_minus_core"])
    directional = summarize(frames["direction"], ["encoder", "condition"], ["human_without_ai", "ai_without_human"])
    funding = summarize(frames["funding"], ["encoder", "group"], ["auc"], null=.5)
    funding["holm_p"] = adjust_pvalues(funding.sign_flip_p.tolist())
    audit["abstract_targets_with_label"] = len(all_humans)
    audit["original_cohort_calls"] = len(cfg["calls"])
    audit["shared_calls"] = 49
    audit["shared_abstract_targets"] = frames["targets"].uid.nunique()
    audit["shared_funded_targets"] = frames["targets"].query("funded").uid.nunique()
    audit["funding_auc_calls"] = int(funding.calls.iloc[0])
    sections = {"core_summary": core, "direction_summary": directional, "funding_summary": funding}
    for name, frame in {**frames, **sections}.items():
        frame.to_csv(dest / f"{name}.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    (dest / "manifest.json").write_text(json.dumps({
        "analysis": VERSION, "inputs": "Saved P05 abstract embeddings and archived NOVO funding outcomes",
        "status": "post_hoc_observed_archive",
        "detail": "49 shared calls, all available human targets within each call, common reference size across AI conditions.",
        "matching": "Human leave-one-out q90 cutoff; exact without-replacement reference probabilities.",
        "funding": "Geometry only, with leave-one-out human comparators, same reference sizes and same funded/unfunded targets. Review score AUC unavailable.",
        "intervals": "Equal-call 95% percentile family bootstrap; exploratory funding p-values exhaustively flip family effects and use Holm across eight tests.",
        "api_calls": 0, "funding_audit": audit, "source_support_hashes": previous,
    }, indent=2) + "\n")
    return dest
