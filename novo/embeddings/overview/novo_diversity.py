"""
NOVO diversity battery: human proposals vs AI proposals (independent / sequential / persona / pooled),
adapted from diversity_facets.py, diversity_inference.py, figure3_regions.py and core_edge_analysis.py.

Data: SPECTER2 title+abstract embeddings (full 768-d space, L2-normalised; the 2D map is never used).

Equal-n design. The original project compared 23 humans with AI subsamples of 23. Here the groups are
large and unequal (human 958; AI independent ~946, persona ~913, sequential ~286), and every set-level
metric depends on n. So in each of N draws, BOTH a human subsample and an AI subsample of size n are drawn
(n = smallest group, by default), and all metrics are computed on both. Draws are paired: AI/human ratios
and differences are taken within each draw. p = share of draws in which AI >= human (one-sided, in the
direction "AI less diverse"). A group whose size equals n is used whole in every draw.

Metrics per set (same definitions as diversity_facets.py):
  spread        mean_pairwise        mean pairwise cosine distance
                nn_isolation         mean nearest-neighbour cosine distance
  richness      vendi_q1             Vendi score (cosine kernel), effective number of distinct proposals
  evenness      vendi_slope          (VS0 - VS2) / VS0; larger = a few dominant modes
                ripley_excess        area of Ripley-K above the null of that comparison's pooled cloud
                                     (human + that condition's AI), as in the original; > 0 = clumped
  dimensionality participation_ratio effective number of dimensions used
  regions       eff_regions          inverse Simpson over the 12 literature topics (nearest-paper topic)
                regions_touched      number of topics with >= 1 proposal
  wording       distinct_2           unique word bigrams / all bigrams, whitespace tokens (as in the original)

Core vs edge (Figure 3B), as in core_edge_analysis.py: in each draw a human subsample of size n is compared
with an AI pool of size n; the yardstick is the q90 nearest-neighbour distance within that human subsample.
A human proposal is "missed" if the pool has nothing within the yardstick; its miss rate is the share of its
draws in which it was missed. Human reference: a disjoint human subsample of size n in place of the AI pool
(the original's "~10% chance" line, measured rather than assumed).

Outputs (overview/diversity/): draws.csv, summary.csv, core_edge.csv, core_edge_summary.json
Then run novo_diversity_figs.py for the figures.

Place in NOVO/embeddings/overview/ and run with the embeddings environment (CPU; ~5-15 min).
"""
import argparse
import json
import pickle
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr, mannwhitneyu

BASE_DIR = Path(__file__).resolve().parent.parent
E = BASE_DIR / "data" / "embeddings"
OUT = Path(__file__).resolve().parent / "diversity"
CONDS = ["independent", "sequential", "persona"]
AI_GROUPS = [f"AI {c}" for c in CONDS] + ["AI pooled"]
EPS = 1e-12
TRAPZ = getattr(np, "trapezoid", None) or np.trapz

ap = argparse.ArgumentParser()
ap.add_argument("--n-draws", type=int, default=1000)
ap.add_argument("--n", type=int, default=None, help="subsample size (default: smallest group)")
ap.add_argument("--k-region", type=int, default=1, help="1 = nearest paper's topic (as figure3_regions.py)")
ap.add_argument("--seed", type=int, default=42)
args = ap.parse_args()
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(args.seed)
t0 = time.time()


def log(msg):
    print(f"[{time.time() - t0:6.0f}s] {msg}", flush=True)


def load_emb(path):
    obj = pickle.load(open(path, "rb"))
    if isinstance(obj, dict):
        return next(v for v in obj.values() if isinstance(v, np.ndarray) and v.ndim == 2)
    return np.asarray(obj)


def unit(x):
    x = np.asarray(x, dtype=np.float64)
    n = np.linalg.norm(x, axis=1, keepdims=True)
    n[n < EPS] = 1.0
    return x / n


# ---- data -------------------------------------------------------------------
hdf = pd.read_parquet(BASE_DIR / "data" / "bioscience_proposals.parquet")
adf = pd.read_parquet(BASE_DIR / "data" / "ai_proposals_parsed.parquet")
H = unit(load_emb(E / "bioscience_proposal_embeddings.pkl"))
A = unit(load_emb(E / "ai_proposal_embeddings.pkl"))
assert len(H) == len(hdf) and len(A) == len(adf)
nH, nA = len(H), len(A)
X = np.vstack([H, A])
D = np.clip(1.0 - X @ X.T, 0.0, 2.0)
np.fill_diagonal(D, 0.0)
log(f"loaded: human {nH}, AI {nA}")

texts = (hdf["project_title"].fillna("").astype(str) + " " + hdf["proposal_brief"].fillna("").astype(str)).tolist() \
      + (adf["title"].fillna("").astype(str) + " " + adf["abstract"].fillna("").astype(str)).tolist()
tok = [t.lower().split() for t in texts]          # whitespace tokens, as in the original _lexical_rows
bigrams = [set(zip(t, t[1:])) for t in tok]
n_bigrams = np.array([max(len(t) - 1, 0) for t in tok], dtype=float)

# literature region of each proposal
topics = pd.read_csv(E / "bioscience_lit_bertopic_assignments.csv")
lit_topic = topics["bertopic_topic"].to_numpy()
L = unit(load_emb(E / "bioscience_literature_embeddings.pkl")).astype(np.float32)
region = np.empty(len(X), dtype=int)
Xf = X.astype(np.float32)
for b in range(0, len(X), 512):
    sims = Xf[b:b + 512] @ L.T
    k = args.k_region
    nn = np.argpartition(-sims, k, axis=1)[:, :k] if k > 1 else sims.argmax(1)[:, None]
    for i, row in enumerate(lit_topic[nn]):
        row = row[row >= 0] if (row >= 0).any() else row
        vals, cnt = np.unique(row, return_counts=True)
        region[b + i] = vals[cnt.argmax()]
del L
n_regions = len(np.unique(lit_topic[lit_topic >= 0]))
log(f"regions assigned (k={args.k_region}), {n_regions} literature topics")

groups = {"Human": np.arange(nH)}
for c in CONDS:
    groups[f"AI {c}"] = nH + np.where(adf["condition"].to_numpy() == c)[0]
groups["AI pooled"] = nH + np.arange(nA)
n_eq = args.n or min(len(v) for v in groups.values())
print("Group sizes:", {g: len(v) for g, v in groups.items()}, f"| n per draw = {n_eq}")

# Ripley-K evenness, as in diversity_inference.py: for each comparison, radii and the chance null come from
# that comparison's own pooled cloud (human + that condition's AI), drawn at the same n (M = 999).
def ripley(idx, radii):
    Ds = D[np.ix_(idx, idx)].copy()
    np.fill_diagonal(Ds, np.inf)
    return np.array([(Ds < r).sum(1).mean() for r in radii])


RIPLEY = {}
for g in AI_GROUPS:
    cloud = np.concatenate([groups["Human"], groups[g]])
    Dc = D[np.ix_(cloud, cloud)]
    tri = Dc[np.triu_indices(len(cloud), 1)]
    radii_g = np.unique(np.quantile(tri[tri > 0], np.linspace(0.01, 0.50, 20)))
    null_g = np.array([ripley(rng.choice(cloud, n_eq, replace=False), radii_g) for _ in range(999)]).mean(0)
    RIPLEY[g] = (radii_g, null_g)
    del Dc, tri
log("Ripley nulls done (one per condition)")


def ripley_excess(idx, g):
    radii_g, null_g = RIPLEY[g]
    return float(TRAPZ(ripley(idx, radii_g) - null_g, radii_g))


# ---- set metrics -----------------------------------------------------------
def set_metrics(idx):
    n = len(idx)
    Ds = D[np.ix_(idx, idx)]
    tri = Ds[np.triu_indices(n, 1)]
    off = Ds + np.diag(np.full(n, np.inf))
    w = np.linalg.eigvalsh((1.0 - Ds) / n)
    w = w[w > EPS]
    vs0, vs1, vs2 = float(len(w)), float(np.exp(-np.sum(w * np.log(w)))), float(1.0 / np.sum(w ** 2))
    Xs = X[idx] - X[idx].mean(0)
    s = np.linalg.eigvalsh(Xs @ Xs.T)
    s = s[s > EPS]
    reg = region[idx]
    p = np.bincount(reg - reg.min()) / n
    p = p[p > 0]
    bg = set().union(*[bigrams[i] for i in idx])
    return {
        "mean_pairwise": float(tri.mean()),
        "nn_isolation": float(off.min(1).mean()),
        "vendi_q1": vs1,
        "vendi_slope": (vs0 - vs2) / vs0,
        "participation_ratio": float(s.sum() ** 2 / np.sum(s ** 2)),
        "eff_regions": float(1.0 / np.sum(p ** 2)),
        "regions_touched": int(len(p)),
        "distinct_2": len(bg) / max(n_bigrams[idx].sum(), 1.0),
    }


METRICS = list(set_metrics(groups["Human"][:5]).keys()) + ["ripley_excess"]
LESS_DIVERSE_IF_LOWER = {m: True for m in METRICS}
LESS_DIVERSE_IF_LOWER.update({"vendi_slope": False, "ripley_excess": False})   # higher = clumpier

# ---- paired equal-n draws ---------------------------------------------------
rows = []
for d in range(args.n_draws):
    h_idx = rng.choice(groups["Human"], n_eq, replace=False)
    hm = set_metrics(h_idx)
    hm.update({f"ripley_excess|{g}": ripley_excess(h_idx, g) for g in AI_GROUPS})   # human vs each condition's null
    rows.append({"draw": d, "group": "Human", **hm})
    for g in AI_GROUPS:
        a_idx = groups[g] if len(groups[g]) == n_eq else rng.choice(groups[g], n_eq, replace=False)
        rows.append({"draw": d, "group": g, **set_metrics(a_idx), "ripley_excess": ripley_excess(a_idx, g)})
    if (d + 1) % 100 == 0:
        log(f"draw {d + 1}/{args.n_draws}")
draws = pd.DataFrame(rows)
draws.to_csv(OUT / "draws.csv", index=False)

summ = []
hum = draws[draws.group == "Human"].set_index("draw")
for g in AI_GROUPS:
    ai = draws[draws.group == g].set_index("draw")
    for m in METRICS:
        h, a = (hum[f"ripley_excess|{g}"] if m == "ripley_excess" else hum[m]), ai[m]
        ratio = a / h.replace(0, np.nan)
        less = (a <= h) if LESS_DIVERSE_IF_LOWER[m] else (a >= h)
        summ.append({"group": g, "metric": m, "n_per_draw": n_eq,
                     "human_mean": h.mean(), "ai_mean": a.mean(),
                     "ratio_ai_over_human": ratio.mean(),
                     "ratio_lo": ratio.quantile(0.025), "ratio_hi": ratio.quantile(0.975),
                     "diff_ai_minus_human": (a - h).mean(),
                     "diff_lo": (a - h).quantile(0.025), "diff_hi": (a - h).quantile(0.975),
                     "share_draws_ai_less_diverse": less.mean()})
summary = pd.DataFrame(summ)
summary.to_csv(OUT / "summary.csv", index=False)
pd.set_option("display.width", 220)
print("\nSUMMARY (AI vs human at equal n; share_draws_ai_less_diverse near 1 = AI consistently less diverse)")
print(summary[["group", "metric", "human_mean", "ai_mean", "ratio_ai_over_human", "ratio_lo", "ratio_hi",
               "share_draws_ai_less_diverse"]].round(3).to_string(index=False))
log("diversity draws done")

# ---- core vs edge (Figure 3B) -------------------------------------------------
# As in core_edge_analysis.py, the yardstick is the q90 nearest-neighbour distance WITHIN the human set
# being compared, and the AI pool has the same size as that human set. Here the human set is a fresh
# n-sized subsample in every draw, so yardstick, pool and human set always share the same n.
# Human reference: a second, disjoint human subsample of the same n in place of the AI pool.
assert 2 * n_eq <= nH, "need two disjoint human subsamples of size n"
Dhh = D[:nH, :nH].copy()
np.fill_diagonal(Dhh, np.inf)
# distinctiveness of each human proposal, from the full human set (only its ranking is used)
sqE = 2.0 * D[:nH, :nH]
centroid_dist = np.sqrt(np.clip(sqE.mean(1) - 0.5 * sqE.mean(), 0, None))
knn3 = np.sort(Dhh, 1)[:, :3].mean(axis=1)
local_density = (D[:nH, :nH] <= float(np.quantile(Dhh.min(1), 0.9))).sum(1) - 1

CE_GROUPS = AI_GROUPS + ["Human reference"]
miss = {g: np.zeros(nH) for g in CE_GROUPS}
seen = np.zeros(nH)
asym = {g: {"human_only": [], "ai_only": []} for g in CE_GROUPS}
yqs = []
for d in range(args.n_draws):
    perm = rng.permutation(nH)
    hs, hs2 = perm[:n_eq], perm[n_eq:2 * n_eq]
    sub = Dhh[np.ix_(hs, hs)]
    yq_d = float(np.quantile(sub.min(1), 0.9))                  # yardstick at this n
    yqs.append(yq_d)
    seen[hs] += 1
    for g in CE_GROUPS:
        pool = hs2 if g == "Human reference" else (groups[g] if len(groups[g]) == n_eq
                                                   else rng.choice(groups[g], n_eq, replace=False))
        Dx = D[np.ix_(hs, pool)]
        m = Dx.min(1) > yq_d                                     # human idea with nothing in the pool within yardstick
        miss[g][hs] += m
        asym[g]["human_only"].append(m.mean())
        asym[g]["ai_only"].append(np.mean(Dx.min(0) > yq_d))     # pool item with no human within yardstick
    if (d + 1) % 250 == 0:
        log(f"core-edge draw {d + 1}/{args.n_draws}")
yq = float(np.mean(yqs))
seen_ok = seen > 0                                               # proposals drawn at least once

ce = pd.DataFrame({"row": np.arange(nH), "call_id": hdf["call_id"].astype(str).to_numpy(),
                   "centroid_dist": centroid_dist, "knn3_dist": knn3, "local_density": local_density})
for g, v in miss.items():
    ce[f"miss_{g}"] = np.where(seen_ok, v / np.maximum(seen, 1), np.nan)   # share of its draws in which it was missed
ce["n_draws_in_sample"] = seen
ce["miss_AI_mean_of_conditions"] = ce[[f"miss_AI {c}" for c in CONDS]].mean(axis=1)
fund_col = next((c for c in hdf.columns if c.lower() in ("funded", "is_funded", "is_funded_human", "granted")), None)
if fund_col:
    ce["funded"] = hdf[fund_col].astype(str).str.lower().isin(["true", "1", "yes", "funded"]).to_numpy()
ce.to_csv(OUT / "core_edge.csv", index=False)

ters = np.array_split(np.argsort(-local_density), 3)              # core (dense) -> edge (sparse)
ce_sum = {"yardstick_q90_mean": yq, "n_human": nH, "pool_size": n_eq, "groups": {}}
for g in CE_GROUPS:
    mr = ce[f"miss_{g}"].to_numpy()
    ok = np.isfinite(mr)
    rho, p = spearmanr(centroid_dist[ok], mr[ok])
    ce_sum["groups"][g] = {
        "mean_miss": float(np.nanmean(mr)),
        "rho_distinctiveness_vs_miss": float(rho), "p": float(p),
        "tertile_miss_core_mid_edge_pct": [float(100 * np.nanmean(mr[t])) for t in ters],
        "human_only_pct": float(100 * np.mean(asym[g]["human_only"])),
        "ai_only_pct": float(100 * np.mean(asym[g]["ai_only"])),
    }
if fund_col:
    f = ce["funded"].to_numpy()
    mr = ce["miss_AI_mean_of_conditions"].to_numpy()
    f, mr = f[np.isfinite(mr)], mr[np.isfinite(mr)]
    ce_sum["quality_guard"] = {"funded_col": fund_col, "n_funded": int(f.sum()), "n_not": int((~f).sum()),
                               "miss_funded": float(mr[f].mean()), "miss_not": float(mr[~f].mean()),
                               "mwu_p": float(mannwhitneyu(mr[f], mr[~f]).pvalue) if f.any() and (~f).any() else None}
json.dump(ce_sum, open(OUT / "core_edge_summary.json", "w"), indent=2)

print(f"\nCORE vs EDGE  (yardstick = human q90 NN distance at n={n_eq}, mean {yq:.4f}; pools of {n_eq})")
for g, s in ce_sum["groups"].items():
    c, m, e = s["tertile_miss_core_mid_edge_pct"]
    print(f"  {g:16s} mean miss {100 * s['mean_miss']:5.1f}%  rho={s['rho_distinctiveness_vs_miss']:+.2f}  "
          f"core/mid/edge {c:4.1f}/{m:4.1f}/{e:4.1f}%  human-only {s['human_only_pct']:4.1f}%  AI-only {s['ai_only_pct']:4.1f}%")
if fund_col:
    print("  quality guard:", ce_sum["quality_guard"])
else:
    print("  quality guard skipped: no funded column found in bioscience_proposals.parquet")
log("done")
