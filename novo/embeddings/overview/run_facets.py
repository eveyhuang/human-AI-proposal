"""
Run the original diversity scripts (diversity_facets.py, diversity_inference.py, proposal_comparison.py)
unchanged on the NOVO data. (figure3_regions.py and core_edge_analysis.py are reproduced by novo_diversity.py.)

How the NOVO data is mapped onto the original design
  original                                  NOVO
  23 human proposals                        Human, subsampled to n (default = smallest group, ~286)
  Claude / Gemini / GPT (23 each)           AI independent / AI sequential / AI persona (n each)
  pooled AI (69) subsampled to 23           pooled AI (3n) subsampled to n, 1000x
  gradient Claude < Gemini < GPT < Human    independent < sequential < persona < human
The original code is called directly; group names are mapped on the way in and renamed on the way out.
Every group is subsampled once to the same n (seeded), because the metrics are n-sensitive, the original
design is equal-n, and full-size permutation / jackknife runs at n~950 would take days.
Use --seed to repeat with a different subsample.

Small stand-ins, used only if a package is missing on Quest (each reproduces the original call):
  statsmodels.multipletests -> Benjamini-Hochberg;  lexical.self_bleu / distinct_n (file not shared);
  ot.emd2 -> exact assignment (identical for equal-size, uniform-weight clouds, which is all this uses);
  seaborn (imported but unused by these functions);  np.trapz -> np.trapezoid on NumPy >= 2.

Your three original files are embedded below, unchanged, so this is the only file needed.
Place in NOVO/embeddings/overview/. Writes to overview/facets/.
"""
import argparse
import json
import math
import pickle
import sys
import types
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
BASE_DIR = HERE.parent
E = BASE_DIR / "data" / "embeddings"
OUT = HERE / "facets"

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=None, help="per-group size (default: smallest group)")
ap.add_argument("--n-perm", type=int, default=1000, help="permutations per test (original default 10000)")
ap.add_argument("--n-boot", type=int, default=1000, help="pooled-AI subsamples / split-half draws")
ap.add_argument("--seed", type=int, default=42)
args = ap.parse_args()
OUT.mkdir(exist_ok=True)

# ---------------------------------------------------------------- stand-ins
if not hasattr(np, "trapz"):
    np.trapz = np.trapezoid


def _bh(p, method="fdr_bh"):
    p = np.asarray(p, float)
    n = len(p)
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(q, 1.0)
    return (out <= 0.05, out, None, None)


def _ngrams(t, n):
    return [tuple(t[i:i + n]) for i in range(len(t) - n + 1)]


def _distinct_n(token_lists, n):
    grams = [g for t in token_lists for g in _ngrams(t, n)]
    return len(set(grams)) / len(grams) if grams else float("nan")


def _self_bleu(token_lists, max_n=4):
    """Mean BLEU-4 of each text against all others as references (clipped counts, brevity penalty,
    +1 smoothing). Uses top-2 counts per n-gram so 'max over other references' is exact and fast."""
    m = len(token_lists)
    if m < 2:
        return float("nan")
    counts = [[Counter(_ngrams(t, n)) for n in range(1, max_n + 1)] for t in token_lists]
    tops = []
    for k in range(max_n):
        top: Dict[tuple, list] = {}
        for i in range(m):
            for g, c in counts[i][k].items():
                e = top.setdefault(g, [0, -1, 0])          # max1, holder, max2
                if c > e[0]:
                    e[2], e[0], e[1] = e[0], c, i
                elif c > e[2]:
                    e[2] = c
        tops.append(top)
    lens = np.array([len(t) for t in token_lists])
    scores = []
    for i in range(m):
        logp = 0.0
        for k in range(max_n):
            tot = sum(counts[i][k].values())
            clip = sum(min(c, tops[k][g][2] if tops[k][g][1] == i else tops[k][g][0]) for g, c in counts[i][k].items())
            logp += math.log((clip + 1) / (tot + 1)) / max_n
        others = np.delete(lens, i)
        r = others[np.argmin(np.abs(others - lens[i]))]
        bp = 1.0 if lens[i] > r else math.exp(1 - r / max(lens[i], 1))
        scores.append(bp * math.exp(logp))
    return float(np.mean(scores))


def _stub(name, **attrs):
    mod = types.ModuleType(name)
    mod.__dict__.update(attrs)
    sys.modules[name] = mod
    return mod


stand_ins = []
try:
    import statsmodels.stats.multitest  # noqa: F401
except ImportError:
    _stub("statsmodels"); _stub("statsmodels.stats"); _stub("statsmodels.stats.multitest", multipletests=_bh)
    stand_ins.append("statsmodels.multipletests -> BH")
try:
    import seaborn  # noqa: F401
except ImportError:
    _stub("seaborn"); stand_ins.append("seaborn (unused)")
try:
    import lexical  # noqa: F401
except ImportError:
    _stub("lexical", distinct_n=_distinct_n, self_bleu=_self_bleu); stand_ins.append("lexical.self_bleu/distinct_n")
try:
    import ot  # noqa: F401
except ImportError:
    from scipy.optimize import linear_sum_assignment

    def _emd2(a, b, C):
        C = np.asarray(C, float)
        assert C.shape[0] == C.shape[1] and np.allclose(a, a[0]) and np.allclose(b, b[0]), \
            "assignment stand-in needs equal-size uniform clouds; pip install pot"
        r, c = linear_sum_assignment(C)
        return float(C[r, c].mean())
    _stub("ot", emd2=_emd2); stand_ins.append("ot.emd2 -> exact assignment")
_stub("proposal_generation", find_project_root=lambda *a, **k: BASE_DIR)


# ==================================================================================================
# YOUR ORIGINAL FILES, embedded unchanged (so this one script is all you need on Quest)
# ==================================================================================================
_ORIGINAL_SOURCES = {}

_ORIGINAL_SOURCES['diversity_facets'] = r'''"""
Core diversity-facet metrics for proposal and review embedding analyses.

All public functions operate on row-wise L2-normalized embedding matrices in the
original embedding space. Plotting coordinates such as UMAP/PCA should not be
passed here.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable

import numpy as np
from scipy.spatial.distance import cdist
from scipy.sparse.csgraph import minimum_spanning_tree


EPS = 1e-12


def l2_normalize(X: np.ndarray) -> np.ndarray:
    """Return a float array with rows normalized to unit length."""
    arr = np.asarray(X, dtype=float)
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms[norms < EPS] = 1.0
    return arr / norms


def cosine_dist(X: np.ndarray, Y: np.ndarray | None = None) -> np.ndarray:
    """Cosine distance for already-normalized rows, clipped for stability."""
    Xn = l2_normalize(X)
    Yn = Xn if Y is None else l2_normalize(Y)
    return 1.0 - np.clip(Xn @ Yn.T, -1.0, 1.0)


def pairwise_sq_euclidean(X: np.ndarray, Y: np.ndarray | None = None) -> np.ndarray:
    """Squared Euclidean distance; equals 2 - 2*cos for normalized rows."""
    Xn = l2_normalize(X)
    Yn = Xn if Y is None else l2_normalize(Y)
    D2 = np.sum(Xn * Xn, axis=1)[:, None] + np.sum(Yn * Yn, axis=1)[None, :] - 2.0 * (Xn @ Yn.T)
    return np.maximum(D2, 0.0)


def median_pairwise_distance(X: np.ndarray) -> float:
    """Median nonzero pairwise Euclidean distance."""
    D2 = pairwise_sq_euclidean(X)
    tri = D2[np.triu_indices(D2.shape[0], k=1)]
    tri = tri[np.isfinite(tri) & (tri > EPS)]
    if tri.size == 0:
        return 1.0
    return float(np.sqrt(np.median(tri)))


def mean_pairwise(X: np.ndarray, metric: str = "cosine") -> float:
    """Mean upper-triangle pairwise distance."""
    D = cosine_dist(X) if metric == "cosine" else cdist(np.asarray(X, dtype=float), np.asarray(X, dtype=float), metric=metric)
    tri = D[np.triu_indices(D.shape[0], k=1)]
    return float(np.nanmean(tri)) if tri.size else np.nan


def centroid_dispersion_loo(X: np.ndarray) -> float:
    """Mean Euclidean distance to the leave-one-out centroid."""
    Xn = l2_normalize(X)
    if Xn.shape[0] < 2:
        return np.nan
    vals = []
    for i in range(Xn.shape[0]):
        centroid = np.delete(Xn, i, axis=0).mean(axis=0)
        vals.append(np.linalg.norm(Xn[i] - centroid))
    return float(np.nanmean(vals))


def mst_dispersion(X: np.ndarray) -> float:
    """Mean edge length of the cosine-distance minimum spanning tree."""
    D = cosine_dist(X)
    tree = minimum_spanning_tree(D)
    return float(np.nanmean(tree.data)) if tree.data.size else np.nan


def sparseness(X: np.ndarray) -> float:
    """Mean cosine distance from each point to the group's medoid."""
    D = cosine_dist(X)
    if D.shape[0] < 2:
        return np.nan
    medoid = int(np.argmin(D.sum(axis=1)))
    return float(np.delete(D[medoid], medoid).mean())


def nn_isolation(X: np.ndarray) -> float:
    """Mean nearest-neighbor cosine distance."""
    return float(np.nanmean(nn_distances(X)))


def spherical_variance(X: np.ndarray) -> float:
    """Directional-statistics dispersion: 1 - norm of mean resultant vector."""
    Xn = l2_normalize(X)
    if Xn.shape[0] == 0:
        return np.nan
    return float(1.0 - np.linalg.norm(Xn.mean(axis=0)))


def vendi_scores(
    X: np.ndarray,
    qs: Iterable[float] = (0, 0.5, 1, 2, 4, np.inf),
    *,
    kernel: str = "cosine",
    sigma: float | None = None,
) -> Dict[float, float]:
    """Similarity-sensitive Hill-number / Vendi diversity profile."""
    Xn = l2_normalize(X)
    n = Xn.shape[0]
    if n == 0:
        return {float(q): np.nan for q in qs}
    if kernel == "cosine":
        K = Xn @ Xn.T
    elif kernel == "rbf":
        if sigma is None:
            sigma = median_pairwise_distance(Xn)
        K = np.exp(-pairwise_sq_euclidean(Xn) / (2.0 * sigma**2))
    else:
        raise ValueError(f"Unsupported kernel: {kernel}")

    Kn = K / float(n)
    w = np.linalg.eigvalsh(Kn)
    w = np.clip(w, 0.0, None)
    w = w[w > EPS]
    if w.size == 0:
        return {float(q): np.nan for q in qs}

    out: Dict[float, float] = {}
    for q_raw in qs:
        q = float(q_raw)
        if np.isclose(q, 1.0):
            out[q_raw] = float(np.exp(-np.sum(w * np.log(w))))
        elif np.isinf(q):
            out[q_raw] = float(1.0 / np.max(w))
        else:
            out[q_raw] = float(np.sum(w**q) ** (1.0 / (1.0 - q)))
    return out


def vendi_evenness_slope(scores: Dict[Any, float], q_low: float = 0, q_high: float = 2) -> float:
    """Log-profile slope; more negative values indicate lower evenness."""
    if q_low not in scores or q_high not in scores:
        return np.nan
    low = float(scores[q_low])
    high = float(scores[q_high])
    if low <= 0 or high <= 0:
        return np.nan
    return float((np.log(high) - np.log(low)) / (q_high - q_low))


def simpson_similarity(X: np.ndarray, *, kind: str = "gini", kernel: str = "cosine",
                       sigma: float | None = None) -> float:
    """Similarity-sensitive Simpson index on the kernel eigenvalue spectrum.

    Simpson's classical index assumes discrete categories with proportions p_i and uses
    the concentration D = sum(p_i^2). Here the items are points in embedding space with no
    discrete categories, so we use the eigenvalues lambda_i of the normalized similarity
    matrix K/n (sum(lambda_i) = 1) in place of p_i -- the standard similarity-sensitive
    generalization (this is exactly the Vendi / Leinster-Cobbold construction).

        kind="concentration" -> D = sum(lambda_i^2)      Simpson's D; LOWER = more diverse.
                                 (equals the mean squared cosine similarity, (1/n^2) sum_ij K_ij^2)
        kind="gini"          -> 1 - sum(lambda_i^2)       Gini-Simpson; 0..1, HIGHER = more diverse.
        kind="inverse"       -> 1 / sum(lambda_i^2)       inverse Simpson = Vendi VS_2 (order 2);
                                 an effective count of distinct items, HIGHER = more diverse.

    When K is the hard same/different indicator (block-identical groups), lambda_i reduce to
    the category proportions p_i and these collapse to the classical Simpson quantities --
    see `simpson_categorical`.
    """
    Xn = l2_normalize(X)
    n = Xn.shape[0]
    if n == 0:
        return np.nan
    if kernel == "cosine":
        K = Xn @ Xn.T
    elif kernel == "rbf":
        if sigma is None:
            sigma = median_pairwise_distance(Xn)
        K = np.exp(-pairwise_sq_euclidean(Xn) / (2.0 * sigma**2))
    else:
        raise ValueError(f"Unsupported kernel: {kernel}")
    w = np.linalg.eigvalsh(K / float(n))
    w = np.clip(w, 0.0, None)
    w = w[w > EPS]
    if w.size == 0:
        return np.nan
    concentration = float(np.sum(w**2))
    if kind == "concentration":
        return concentration
    if kind == "gini":
        return float(1.0 - concentration)
    if kind == "inverse":
        return float(1.0 / concentration) if concentration > 0 else np.nan
    raise ValueError(f"Unknown kind: {kind}")


def simpson_categorical(labels: Iterable[Any]) -> Dict[str, float]:
    """Classical Simpson index on discrete category labels (the textbook formula).

    Given category labels (e.g. the literature region each proposal falls in), forms the
    proportions p_i = n_i / N and returns:
        concentration D = sum(p_i^2)          probability two random items share a category
        gini            = 1 - sum(p_i^2)      Gini-Simpson index (0..1, higher = more diverse)
        inverse         = 1 / sum(p_i^2)      inverse Simpson = effective number of categories
        richness        = number of occupied categories (S)
        n               = number of items counted
    Labels equal to None/NaN are dropped.
    """
    vals = [lab for lab in labels if lab is not None and not (isinstance(lab, float) and np.isnan(lab))]
    n = len(vals)
    if n == 0:
        return {"concentration": np.nan, "gini": np.nan, "inverse": np.nan, "richness": 0, "n": 0}
    counts: Dict[Any, int] = {}
    for lab in vals:
        counts[lab] = counts.get(lab, 0) + 1
    p = np.asarray(list(counts.values()), dtype=float) / float(n)
    D = float(np.sum(p**2))
    return {"concentration": D, "gini": float(1.0 - D),
            "inverse": float(1.0 / D) if D > 0 else np.nan,
            "richness": int(len(counts)), "n": int(n)}


def vendi_slope(scores: Dict[Any, float]) -> float:
    """Relative q=0 to q=2 Vendi-profile drop; larger means lower evenness."""
    if 0 not in scores or 2 not in scores:
        return np.nan
    low = float(scores[0])
    high = float(scores[2])
    if low <= 0:
        return np.nan
    return float((low - high) / low)


def _centered_spectrum(X: np.ndarray) -> np.ndarray:
    Xn = l2_normalize(X)
    if Xn.shape[0] < 2:
        return np.array([], dtype=float)
    Xc = Xn - Xn.mean(axis=0, keepdims=True)
    w = np.linalg.eigvalsh(Xc @ Xc.T)
    w = np.clip(w, 0.0, None)
    return w[w > EPS]


def participation_ratio(X: np.ndarray) -> float:
    """Effective dimensionality via participation ratio."""
    w = _centered_spectrum(X)
    if w.size == 0:
        return np.nan
    return float((w.sum() ** 2) / np.sum(w**2))


def effective_rank(X: np.ndarray) -> float:
    """Entropy effective rank of the centered covariance spectrum."""
    w = _centered_spectrum(X)
    if w.size == 0:
        return np.nan
    p = w / w.sum()
    return float(np.exp(-np.sum(p * np.log(p))))


def coverage_density(X_ref: np.ndarray, X_gen: np.ndarray, k: int = 3) -> Dict[str, float]:
    """Density-and-coverage estimator against a reference manifold."""
    Xr = l2_normalize(X_ref)
    Xg = l2_normalize(X_gen)
    if Xr.shape[0] < 2 or Xg.shape[0] == 0:
        return {"coverage": np.nan, "density": np.nan, "k": float(k)}
    k_eff = int(max(1, min(k, Xr.shape[0] - 1)))
    Dref = cosine_dist(Xr)
    np.fill_diagonal(Dref, np.inf)
    radius = np.sort(Dref, axis=1)[:, k_eff - 1]
    Dcross = cosine_dist(Xr, Xg)
    inside = Dcross < radius[:, None]
    coverage = float(np.mean(inside.any(axis=1)))
    density = float(inside.sum() / (k_eff * Xg.shape[0]))
    return {"coverage": coverage, "density": density, "k": float(k_eff)}


def loo_self_coverage(X: np.ndarray, k: int = 3) -> float:
    """Leave-one-out self-coverage of a small panel.

    Finite-sample human reference for review-panel coverage (spec 11.2): each point
    is held out and counted as covered iff it falls within the k'-NN radius of any
    remaining point, with k' = min(k, m - 2). Undefined (NaN) for m < 3.
    """
    Xn = l2_normalize(X)
    m = Xn.shape[0]
    if m < 3:
        return np.nan
    k_eff = int(max(1, min(k, m - 2)))
    covered = []
    for i in range(m):
        ref = np.delete(Xn, i, axis=0)
        Dref = cosine_dist(ref)
        np.fill_diagonal(Dref, np.inf)
        radius = np.sort(Dref, axis=1)[:, k_eff - 1]
        d_i = cosine_dist(ref, Xn[i : i + 1]).ravel()
        covered.append(bool(np.any(d_i < radius)))
    return float(np.mean(covered))


def nn_distances(X: np.ndarray, metric: str = "cosine") -> np.ndarray:
    """Per-point nearest-neighbor distance."""
    if metric != "cosine":
        D = cdist(np.asarray(X, dtype=float), np.asarray(X, dtype=float), metric=metric)
    else:
        D = cosine_dist(X)
    if D.shape[0] < 2:
        return np.full(D.shape[0], np.nan)
    np.fill_diagonal(D, np.inf)
    return D.min(axis=1)


def g_function(X: np.ndarray, radii: Iterable[float], metric: str = "cosine") -> np.ndarray:
    """Nearest-neighbor CDF evaluated at each radius."""
    nnd = nn_distances(X, metric=metric)
    return np.asarray([(nnd <= r).mean() for r in radii], dtype=float)


def ripley_K(X: np.ndarray, radii: Iterable[float], metric: str = "cosine") -> np.ndarray:
    """Mean neighbor count within each radius."""
    if metric != "cosine":
        D = cdist(np.asarray(X, dtype=float), np.asarray(X, dtype=float), metric=metric)
    else:
        D = cosine_dist(X)
    if D.shape[0] < 2:
        return np.full(len(list(radii)), np.nan)
    np.fill_diagonal(D, np.inf)
    return np.asarray([(D < r).sum(axis=1).mean() for r in radii], dtype=float)


def ripley_excess_area(X: np.ndarray, radii: Iterable[float], null_mean: np.ndarray | None = None) -> float:
    """Area under the observed K curve, optionally centered by a null mean."""
    radii_arr = np.asarray(list(radii), dtype=float)
    curve = ripley_K(X, radii_arr)
    y = curve if null_mean is None else curve - np.asarray(null_mean, dtype=float)
    if radii_arr.size < 2:
        return float(np.nanmean(y))
    return float(np.trapz(y, radii_arr))


def _rbf_kernel(X: np.ndarray, Y: np.ndarray, sigma: float) -> np.ndarray:
    return np.exp(-pairwise_sq_euclidean(X, Y) / (2.0 * sigma**2))


def mmd2_rbf(X: np.ndarray, Y: np.ndarray, sigma: float | None = None) -> float:
    """Unbiased two-sample MMD^2 with an RBF kernel."""
    Xn = l2_normalize(X)
    Yn = l2_normalize(Y)
    m, n = Xn.shape[0], Yn.shape[0]
    if m < 2 or n < 2:
        return np.nan
    if sigma is None:
        sigma = median_pairwise_distance(np.vstack([Xn, Yn]))
    sigma = float(max(sigma, EPS))
    Kxx = _rbf_kernel(Xn, Xn, sigma)
    Kyy = _rbf_kernel(Yn, Yn, sigma)
    Kxy = _rbf_kernel(Xn, Yn, sigma)
    sxx = (Kxx.sum() - np.trace(Kxx)) / (m * (m - 1))
    syy = (Kyy.sum() - np.trace(Kyy)) / (n * (n - 1))
    return float(max(0.0, sxx + syy - 2.0 * Kxy.mean()))


def wasserstein_ot(X: np.ndarray, Y: np.ndarray, metric: str = "cosine") -> float:
    """Empirical optimal-transport distance between two equally weighted clouds."""
    try:
        import ot
    except ImportError as exc:  # pragma: no cover - installation is environment-specific.
        raise ImportError("POT is required for wasserstein_ot; install with `pip install pot`.") from exc

    Xn = l2_normalize(X)
    Yn = l2_normalize(Y)
    if Xn.shape[0] == 0 or Yn.shape[0] == 0:
        return np.nan
    C = cosine_dist(Xn, Yn) if metric == "cosine" else cdist(Xn, Yn, metric=metric)
    a = np.ones(Xn.shape[0], dtype=float) / Xn.shape[0]
    b = np.ones(Yn.shape[0], dtype=float) / Yn.shape[0]
    return float(ot.emd2(a, b, C))


def region_coverage(topic_ids: Iterable[Any], n_regions_total: int) -> Dict[str, float]:
    """Coverage of BERTopic regions, excluding the -1 outlier/no-topic bin."""
    clean = {int(t) for t in topic_ids if int(t) != -1}
    denom = int(n_regions_total)
    return {
        "n_regions": int(len(clean)),
        "frac_regions": float(len(clean) / denom) if denom else np.nan,
    }


def mesh_coverage(mesh_sets: Iterable[Iterable[str]]) -> Dict[str, int]:
    """Union size of MeSH descriptors across a proposal group."""
    union = set()
    for terms in mesh_sets:
        union.update(str(term) for term in terms if str(term).strip())
    return {"n_mesh": int(len(union))}
'''

_ORIGINAL_SOURCES['diversity_inference'] = r'''"""
Inference and notebook-adapter helpers for diversity-facet analyses.

Spec: docs/plans/diversity_facets_design_spec_v2.md. All statistics operate on
L2-normalized full-space embeddings; UMAP/PCA coordinates never enter a metric.
"""

from __future__ import annotations

import itertools
import math
import os
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Sequence, Tuple

os.environ.setdefault("MPLCONFIGDIR", "/tmp/codex-matplotlib")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/codex-cache")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy.spatial.distance import squareform
from scipy.stats import norm, wilcoxon
from statsmodels.stats.multitest import multipletests

from diversity_facets import (
    centroid_dispersion_loo,
    cosine_dist,
    coverage_density,
    effective_rank,
    g_function,
    l2_normalize,
    loo_self_coverage,
    mean_pairwise,
    median_pairwise_distance,
    mmd2_rbf,
    mst_dispersion,
    nn_isolation,
    nn_distances,
    pairwise_sq_euclidean,
    participation_ratio,
    ripley_K,
    simpson_categorical,
    simpson_similarity,
    sparseness,
    spherical_variance,
    vendi_scores,
    vendi_slope,
    wasserstein_ot,
)
from lexical import distinct_n, self_bleu


GROUP_ORDER = ["Claude", "Gemini", "GPT", "Human"]
COMPARISON_TO_GROUP = {
    "human_vs_claude": "Claude",
    "human_vs_gemini": "Gemini",
    "human_vs_gpt": "GPT",
    "human_vs_pooled_ai": "All AI",
}
GROUP_TO_COMPARISON = {v: k for k, v in COMPARISON_TO_GROUP.items()}
MODEL_GROUPS = ["Claude", "Gemini", "GPT"]
PALETTE = {
    "Human": "#DC143C",
    "Claude": "#4A90E2",
    "Gemini": "#7B68EE",
    "GPT": "#3CB371",
    "All AI": "#4A90E2",
    "unknown": "#808080",
}


def label_permutation_test(
    X_a: np.ndarray,
    X_b: np.ndarray,
    stat_fn: Callable[..., float],
    *,
    B: int = 10000,
    seed: int = 42,
    mode: str = "within_diff",
) -> Dict[str, Any]:
    """Permutation test for within-group differences or two-sample distances."""
    Xa = l2_normalize(X_a)
    Xb = l2_normalize(X_b)
    combined = np.vstack([Xa, Xb])
    n_a = Xa.shape[0]
    rng = np.random.default_rng(seed)
    if mode == "within_diff":
        obs = float(stat_fn(Xa) - stat_fn(Xb))
        null = np.empty(B, dtype=float)
        for i in range(B):
            perm = rng.permutation(combined.shape[0])
            null[i] = float(stat_fn(combined[perm[:n_a]]) - stat_fn(combined[perm[n_a:]]))
        p = float((np.sum(np.abs(null) >= abs(obs)) + 1) / (B + 1))
    elif mode == "two_sample":
        obs = float(stat_fn(Xa, Xb))
        null = np.empty(B, dtype=float)
        for i in range(B):
            perm = rng.permutation(combined.shape[0])
            null[i] = float(stat_fn(combined[perm[:n_a]], combined[perm[n_a:]]))
        p = float((np.sum(null >= obs) + 1) / (B + 1))
    else:
        raise ValueError(f"Unsupported permutation mode: {mode}")
    return {"delta_obs": obs, "p_two_sided": p, "null": null}


def _mmd2_from_kernel(K: np.ndarray, idx_a: np.ndarray, idx_b: np.ndarray) -> float:
    """Unbiased MMD^2 from a precomputed kernel over the stacked sample."""
    Kaa = K[np.ix_(idx_a, idx_a)]
    Kbb = K[np.ix_(idx_b, idx_b)]
    Kab = K[np.ix_(idx_a, idx_b)]
    m, n = len(idx_a), len(idx_b)
    saa = (Kaa.sum() - np.trace(Kaa)) / (m * (m - 1))
    sbb = (Kbb.sum() - np.trace(Kbb)) / (n * (n - 1))
    return float(max(0.0, saa + sbb - 2.0 * Kab.mean()))


def mmd2_permutation_test(X: np.ndarray, Y: np.ndarray, *, B: int = 10000, seed: int = 42) -> Dict[str, Any]:
    """Two-sample MMD^2 permutation test with a kernel computed once (fast for large clouds)."""
    Xn = l2_normalize(X)
    Yn = l2_normalize(Y)
    stacked = np.vstack([Xn, Yn])
    sigma = max(median_pairwise_distance(stacked), 1e-12)
    K = np.exp(-pairwise_sq_euclidean(stacked) / (2.0 * sigma**2))
    n_a = Xn.shape[0]
    n_tot = stacked.shape[0]
    obs = _mmd2_from_kernel(K, np.arange(n_a), np.arange(n_a, n_tot))
    rng = np.random.default_rng(seed)
    null = np.empty(B, dtype=float)
    for i in range(B):
        perm = rng.permutation(n_tot)
        null[i] = _mmd2_from_kernel(K, perm[:n_a], perm[n_a:])
    p = float((np.sum(null >= obs) + 1) / (B + 1))
    return {"delta_obs": obs, "p_two_sided": p, "null": null}


def ot_permutation_test(X: np.ndarray, Y: np.ndarray, *, B: int = 1000, seed: int = 42) -> Dict[str, Any]:
    """Optimal-transport two-sample permutation test with the cost matrix computed once."""
    import ot as pot

    Xn = l2_normalize(X)
    Yn = l2_normalize(Y)
    stacked = np.vstack([Xn, Yn])
    C = cosine_dist(stacked, stacked)
    n_a = Xn.shape[0]
    n_tot = stacked.shape[0]

    def _emd(idx_a, idx_b):
        sub = C[np.ix_(idx_a, idx_b)]
        a = np.ones(len(idx_a)) / len(idx_a)
        b = np.ones(len(idx_b)) / len(idx_b)
        return float(pot.emd2(a, b, sub))

    obs = _emd(np.arange(n_a), np.arange(n_a, n_tot))
    rng = np.random.default_rng(seed)
    null = np.empty(B, dtype=float)
    for i in range(B):
        perm = rng.permutation(n_tot)
        null[i] = _emd(perm[:n_a], perm[n_a:])
    p = float((np.sum(null >= obs) + 1) / (B + 1))
    return {"delta_obs": obs, "p_two_sided": p, "null": null}


def jackknife_ci(X: np.ndarray, stat_fn: Callable[[np.ndarray], float], alpha: float = 0.05) -> Dict[str, Any]:
    """Leave-one-out jackknife point estimate and percentile interval."""
    Xn = l2_normalize(X)
    point = float(stat_fn(Xn))
    reps = []
    for i in range(Xn.shape[0]):
        reps.append(float(stat_fn(np.delete(Xn, i, axis=0))))
    reps_arr = np.asarray(reps, dtype=float)
    lo, hi = np.nanpercentile(reps_arr, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"point": point, "lo": float(lo), "hi": float(hi), "replicates": reps_arr}


def subsample_pooled(X_pool: np.ndarray, idx_cache: np.ndarray, stat_fn: Callable[[np.ndarray], float]) -> np.ndarray:
    """Evaluate a statistic over cached without-replacement pooled-AI subsamples."""
    Xn = l2_normalize(X_pool)
    return np.asarray([float(stat_fn(Xn[np.asarray(idx, dtype=int)])) for idx in idx_cache], dtype=float)


def jonckheere_terpstra(groups_ordered: Sequence[np.ndarray], *, alternative: str = "increasing") -> Dict[str, float]:
    """Jonckheere-Terpstra trend test using the large-sample normal approximation."""
    groups = [np.asarray(g, dtype=float)[np.isfinite(g)] for g in groups_ordered]
    if any(len(g) == 0 for g in groups):
        return {"JT": np.nan, "p": np.nan}
    jt = 0.0
    for i in range(len(groups) - 1):
        for j in range(i + 1, len(groups)):
            a = groups[i][:, None]
            b = groups[j][None, :]
            jt += float(np.sum(a < b) + 0.5 * np.sum(a == b))
    ns = np.asarray([len(g) for g in groups], dtype=float)
    n = ns.sum()
    mean = (n * n - np.sum(ns**2)) / 4.0
    var = (n * n * (2 * n + 3) - np.sum(ns**2 * (2 * ns + 3))) / 72.0
    if var <= 0:
        return {"JT": float(jt), "p": np.nan}
    z = (jt - mean) / math.sqrt(var)
    p = float(norm.sf(z) if alternative == "increasing" else norm.cdf(z))
    return {"JT": float(jt), "p": p}


def paired_wilcoxon(human_vals: Iterable[float], ai_vals: Iterable[float]) -> Dict[str, float]:
    """Paired Wilcoxon plus matched-pairs rank-biserial effect."""
    x = np.asarray(list(human_vals), dtype=float)
    y = np.asarray(list(ai_vals), dtype=float)
    mask = np.isfinite(x) & np.isfinite(y)
    x, y = x[mask], y[mask]
    if x.size == 0:
        return {"W": np.nan, "p": np.nan, "cliffs_delta": np.nan, "n_pairs": 0}
    diff = x - y
    if np.allclose(diff, 0):
        W, p = 0.0, 1.0
    else:
        res = wilcoxon(x, y, zero_method="wilcox", alternative="two-sided", mode="auto")
        W, p = float(res.statistic), float(res.pvalue)
    nonzero = diff[np.abs(diff) > 0]
    delta = 0.0 if nonzero.size == 0 else float((np.sum(nonzero > 0) - np.sum(nonzero < 0)) / nonzero.size)
    return {"W": W, "p": p, "cliffs_delta": delta, "n_pairs": int(x.size)}


def paired_delta_bootstrap_ci(
    human_vals: np.ndarray,
    ai_vals: np.ndarray,
    *,
    B: int = 2000,
    seed: int = 42,
    alpha: float = 0.05,
) -> Tuple[float, float]:
    """Bootstrap CI for the matched-pairs rank-biserial delta, resampling proposals.

    Resampling proposals with replacement is allowed here (spec 1A.1: paired review
    contrast) - it is not a set-level diversity metric.
    """
    x = np.asarray(human_vals, dtype=float)
    y = np.asarray(ai_vals, dtype=float)
    mask = np.isfinite(x) & np.isfinite(y)
    x, y = x[mask], y[mask]
    if x.size < 3:
        return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    deltas = np.empty(B, dtype=float)
    n = x.size
    for i in range(B):
        idx = rng.integers(0, n, size=n)
        d = x[idx] - y[idx]
        nz = d[np.abs(d) > 0]
        deltas[i] = 0.0 if nz.size == 0 else (np.sum(nz > 0) - np.sum(nz < 0)) / nz.size
    lo, hi = np.nanpercentile(deltas, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return (float(lo), float(hi))


def benjamini_hochberg(pvals: Iterable[float]) -> np.ndarray:
    p = np.asarray(list(pvals), dtype=float)
    out = np.full(p.shape, np.nan, dtype=float)
    mask = np.isfinite(p)
    if mask.any():
        out[mask] = multipletests(p[mask], method="fdr_bh")[1]
    return out


def apply_family_fdr(df: pd.DataFrame, family_cols: Sequence[str] = ("task", "text_version", "field")) -> pd.DataFrame:
    """BH-FDR over the SECONDARY family within each (task, text_version, field).

    Spec 1.7: the three pre-registered primaries are reported on p_raw and are not
    part of the BH family; secondaries are corrected across conditions and
    comparisons within each family. Primary rows keep p_fdr = NaN.
    """
    out = df.copy()
    out["p_fdr"] = np.nan
    cols = [c for c in family_cols if c in out.columns]
    is_primary = out.get("is_primary", pd.Series(False, index=out.index)).fillna(False).astype(bool)
    p_raw = pd.to_numeric(out["p_raw"], errors="coerce")
    secondary = (~is_primary) & np.isfinite(p_raw)
    if not secondary.any():
        return out
    for _, idx in out[secondary].groupby(cols, dropna=False).groups.items():
        idx = list(idx)
        out.loc[idx, "p_fdr"] = benjamini_hochberg(out.loc[idx, "p_raw"])
    return out


def global_envelope_test(obs_curve: np.ndarray, null_curves: np.ndarray) -> Dict[str, Any]:
    """Simultaneous max-deviation envelope test (Myllymaki-style global envelope).

    The returned lo_env/hi_env form a SIMULTANEOUS 95% band (center +/- the 95th
    percentile of the null max-absolute-deviation), not a pointwise band.
    """
    obs = np.asarray(obs_curve, dtype=float)
    null = np.asarray(null_curves, dtype=float)
    if null.ndim != 2 or null.shape[0] == 0:
        return {"p": np.nan, "lo_env": np.full_like(obs, np.nan), "hi_env": np.full_like(obs, np.nan), "center": np.full_like(obs, np.nan)}
    center = np.nanmean(null, axis=0)
    obs_stat = float(np.nanmax(np.abs(obs - center)))
    null_stats = np.nanmax(np.abs(null - center[None, :]), axis=1)
    p = float((np.sum(null_stats >= obs_stat) + 1) / (len(null_stats) + 1))
    k95 = float(np.nanpercentile(null_stats, 95))
    return {"p": p, "lo_env": center - k95, "hi_env": center + k95, "center": center, "stat": obs_stat}


def split_half_reference(
    X_human: np.ndarray,
    stat_fn: Callable[[np.ndarray, np.ndarray], float],
    *,
    n_splits: int = 1000,
    seed: int = 42,
) -> np.ndarray:
    """Human split-half reference distribution for asymmetric coverage metrics."""
    Xn = l2_normalize(X_human)
    n = Xn.shape[0]
    half = n // 2
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_splits):
        perm = rng.permutation(n)
        vals.append(float(stat_fn(Xn[perm[:half]], Xn[perm[half : half + half]])))
    return np.asarray(vals, dtype=float)


SPREAD_STATS = {
    "mean_pairwise": mean_pairwise,
    "centroid_loo": centroid_dispersion_loo,
    "mst_dispersion": mst_dispersion,
    "sparseness": sparseness,
    "nn_isolation": nn_isolation,
    "spherical_variance": spherical_variance,
}

# Set-level metrics whose jackknife replicates are persisted for boxplot panels.
REPLICATE_METRICS = {
    "mean_pairwise": ("spread", mean_pairwise),
    "centroid_loo": ("spread", centroid_dispersion_loo),
    "mst_dispersion": ("spread", mst_dispersion),
    "sparseness": ("spread", sparseness),
    "nn_isolation": ("spread", nn_isolation),
    "spherical_variance": ("spread", spherical_variance),
    "vendi": ("richness", lambda Z: vendi_scores(Z, (1,))[1]),
    "vendi_slope": ("evenness", lambda Z: vendi_slope(vendi_scores(Z, (0, 2)))),
    "participation_ratio": ("dimensionality", participation_ratio),
    "effective_rank": ("dimensionality", effective_rank),
}


def _metric_row(
    *,
    condition: str,
    task: str,
    text_branch: str,
    field: str,
    comparison: str,
    facet: str,
    metric: str,
    param: str = "",
    human_value: float | None = None,
    ai_value: float | None = None,
    effect_size: float | None = None,
    effect_type: str = "",
    ci_lo: float | None = None,
    ci_hi: float | None = None,
    human_ci_lo: float | None = None,
    human_ci_hi: float | None = None,
    inference: str = "",
    stat: float | None = None,
    p_raw: float | None = None,
    n_human: int | float | None = None,
    n_ai: int | float | None = None,
    n_perm_or_boot: int | None = None,
    notes: str = "",
) -> Dict[str, Any]:
    return {
        "condition": condition,
        "task": task,
        "text_branch": text_branch,
        "field": field,
        "comparison": comparison,
        "facet": facet,
        "metric": metric,
        "param": param,
        "human_value": np.nan if human_value is None else human_value,
        "ai_value": np.nan if ai_value is None else ai_value,
        "effect_size": np.nan if effect_size is None else effect_size,
        "effect_type": effect_type,
        "ci_lo": np.nan if ci_lo is None else ci_lo,
        "ci_hi": np.nan if ci_hi is None else ci_hi,
        "human_ci_lo": np.nan if human_ci_lo is None else human_ci_lo,
        "human_ci_hi": np.nan if human_ci_hi is None else human_ci_hi,
        "inference": inference,
        "stat": np.nan if stat is None else stat,
        "p_raw": np.nan if p_raw is None else p_raw,
        "p_fdr": np.nan,
        "n_human": np.nan if n_human is None else n_human,
        "n_ai": np.nan if n_ai is None else n_ai,
        "n_perm_or_boot": np.nan if n_perm_or_boot is None else n_perm_or_boot,
        "notes": notes,
    }


def _comparison_from_group(group: str) -> str:
    return GROUP_TO_COMPARISON.get(group, f"human_vs_{str(group).lower().replace(' ', '_')}")


def _group_indices(master_df: pd.DataFrame) -> Dict[str, np.ndarray]:
    out = {"Human": master_df.index[master_df["source_group"].eq("Human") | master_df["source_type"].eq("human")].to_numpy()}
    for group in MODEL_GROUPS:
        out[group] = master_df.index[master_df["source_group"].eq(group)].to_numpy()
    out["All AI"] = master_df.index[master_df["source_type"].eq("ai")].to_numpy()
    return out


def _radii_from_pooled(X: np.ndarray) -> np.ndarray:
    D = cosine_dist(X)
    tri = D[np.triu_indices(D.shape[0], k=1)]
    tri = tri[np.isfinite(tri) & (tri > 0)]
    if tri.size == 0:
        return np.linspace(0.01, 0.5, 20)
    return np.unique(np.quantile(tri, np.linspace(0.01, 0.50, 20)))


def _null_curves_from_pool(
    X_pool: np.ndarray,
    radii: np.ndarray,
    *,
    n: int,
    B: int,
    seed: int,
    curve_fn: Callable[[np.ndarray, np.ndarray], np.ndarray],
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    Xn = l2_normalize(X_pool)
    B_eff = min(B, 999)
    curves = np.empty((B_eff, len(radii)), dtype=float)
    for i in range(B_eff):
        idx = rng.choice(Xn.shape[0], size=n, replace=False)
        curves[i] = curve_fn(Xn[idx], radii)
    return curves


def _curve_row(
    *,
    condition: str,
    task: str,
    text_branch: str,
    field: str,
    group: str,
    facet: str,
    metric: str,
    param: str = "",
    x: float,
    y: float,
    y_lo: float = np.nan,
    y_hi: float = np.nan,
) -> Dict[str, Any]:
    return {
        "condition": condition, "task": task, "text_branch": text_branch, "field": field,
        "group": group, "facet": facet, "metric": metric, "param": param,
        "x": float(x), "y": float(y), "y_lo": float(y_lo), "y_hi": float(y_hi),
    }


def _persist_values(curves, base, *, group, facet, metric, param, values) -> None:
    for i, v in enumerate(np.asarray(values, dtype=float)):
        curves.append(_curve_row(**base, group=group, facet=facet, metric=metric, param=param, x=i, y=v))


def _append_embedding_curve_rows(
    curves: List[Dict[str, Any]],
    *,
    base: Dict[str, Any],
    group: str,
    X_group: np.ndarray,
    radii: np.ndarray,
    envelope: Dict[str, Any] | None,
    profile_jackknife: bool = True,
) -> None:
    """Append tidy curve rows for one embedding group (all points at equal n by caller)."""
    Xg = l2_normalize(np.asarray(X_group, dtype=float))
    if Xg.shape[0] < 2:
        return

    qs = (0, 0.5, 1, 2, 4, np.inf)
    scores = vendi_scores(Xg, qs)
    if profile_jackknife and Xg.shape[0] >= 3:
        reps = np.asarray([[vendi_scores(np.delete(Xg, i, axis=0), qs)[q] for q in qs] for i in range(Xg.shape[0])])
        lo = np.nanpercentile(reps, 2.5, axis=0)
        hi = np.nanpercentile(reps, 97.5, axis=0)
    else:
        lo = np.full(len(qs), np.nan)
        hi = np.full(len(qs), np.nan)
    for j, q in enumerate(qs):
        curves.append(_curve_row(**base, group=group, facet="richness", metric="vendi_profile",
                                 x=float(q), y=float(scores[q]), y_lo=float(lo[j]), y_hi=float(hi[j])))

    kernel_eigs = np.linalg.eigvalsh((Xg @ Xg.T) / Xg.shape[0])
    for pos, val in enumerate(sorted(np.clip(kernel_eigs, 0, None), reverse=True), start=1):
        curves.append(_curve_row(**base, group=group, facet="richness", metric="kernel_eigen_scree", x=pos, y=float(val)))

    X_centered = Xg - Xg.mean(axis=0, keepdims=True)
    singular_values = np.linalg.svd(X_centered, full_matrices=False, compute_uv=False)
    variance = np.square(singular_values)
    if np.nansum(variance) > 0:
        cumulative_variance = np.cumsum(variance / np.nansum(variance))
        for pos, val in enumerate(cumulative_variance, start=1):
            curves.append(_curve_row(**base, group=group, facet="dimensionality", metric="participation_ratio_scree", x=pos, y=float(val)))

    K_curve = ripley_K(Xg, radii)
    G_curve = g_function(Xg, radii)
    if envelope is not None:
        lo_env, hi_env = envelope["lo_env"], envelope["hi_env"]
    else:
        lo_env = np.full(len(radii), np.nan)
        hi_env = np.full(len(radii), np.nan)
    for r, y, lo_e, hi_e in zip(radii, K_curve, lo_env, hi_env):
        curves.append(_curve_row(**base, group=group, facet="evenness", metric="ripley_K",
                                 param="null=global_envelope_95", x=float(r), y=float(y),
                                 y_lo=float(lo_e), y_hi=float(hi_e)))
    for r, y in zip(radii, G_curve):
        curves.append(_curve_row(**base, group=group, facet="evenness", metric="g_function", x=float(r), y=float(y)))

    # Raw distributions backing ridge / NN-similarity histogram panels.
    D = cosine_dist(Xg)
    tri = D[np.triu_indices(D.shape[0], k=1)]
    _persist_values(curves, base, group=group, facet="spread", metric="pairwise_distances", param="", values=tri)
    _persist_values(curves, base, group=group, facet="evenness", metric="nn_distance", param="", values=nn_distances(Xg))


def _append_equal_n_curve_rows(
    curves: List[Dict[str, Any]],
    *,
    base: Dict[str, Any],
    group: str,
    X_group: np.ndarray,
    n_ref: int,
    radii: np.ndarray,
    envelope: Dict[str, Any] | None,
    n_draws: int = 100,
    seed: int = 42,
) -> None:
    """Equal-n curve rows: groups larger than n_ref are subsampled without replacement.

    Review whole-cloud groups differ in size (Human panels vs 5-per-model vs pooled),
    and every curve here is n-sensitive (spec 1.3), so each group is brought to the
    human n before curves are compared. y = mean over draws, ribbon = 2.5/97.5 pct.
    """
    Xg = l2_normalize(np.asarray(X_group, dtype=float))
    if Xg.shape[0] < 2:
        return
    if Xg.shape[0] <= n_ref:
        _append_embedding_curve_rows(curves, base=base, group=group, X_group=Xg, radii=radii,
                                     envelope=envelope, profile_jackknife=True)
        return

    rng = np.random.default_rng(seed)
    qs = (0, 0.5, 1, 2, 4, np.inf)
    prof, scree, cumvar, Ks, Gs = [], [], [], [], []
    nn_last = None
    tri_last = None
    for _ in range(n_draws):
        idx = rng.choice(Xg.shape[0], size=n_ref, replace=False)
        Xs = Xg[idx]
        s = vendi_scores(Xs, qs)
        prof.append([s[q] for q in qs])
        eigs = np.linalg.eigvalsh((Xs @ Xs.T) / n_ref)
        scree.append(sorted(np.clip(eigs, 0, None), reverse=True))
        sv = np.linalg.svd(Xs - Xs.mean(axis=0, keepdims=True), full_matrices=False, compute_uv=False)
        var = np.square(sv)
        cumvar.append(np.cumsum(var / var.sum()) if var.sum() > 0 else np.full(n_ref, np.nan))
        Ks.append(ripley_K(Xs, radii))
        Gs.append(g_function(Xs, radii))
        D = cosine_dist(Xs)
        tri_last = D[np.triu_indices(n_ref, k=1)]
        nn_last = nn_distances(Xs)

    def _emit(metric, facet, xs, arr, param=""):
        arr = np.asarray(arr, dtype=float)
        y = np.nanmean(arr, axis=0)
        lo = np.nanpercentile(arr, 2.5, axis=0)
        hi = np.nanpercentile(arr, 97.5, axis=0)
        for xv, yv, l, h in zip(xs, y, lo, hi):
            curves.append(_curve_row(**base, group=group, facet=facet, metric=metric, param=param,
                                     x=float(xv), y=float(yv), y_lo=float(l), y_hi=float(h)))

    _emit("vendi_profile", "richness", [float(q) for q in qs], prof, param=f"equal_n={n_ref}")
    _emit("kernel_eigen_scree", "richness", np.arange(1, n_ref + 1), scree, param=f"equal_n={n_ref}")
    _emit("participation_ratio_scree", "dimensionality", np.arange(1, n_ref + 1), cumvar, param=f"equal_n={n_ref}")
    if envelope is not None:
        for r, y, lo_e, hi_e in zip(radii, np.nanmean(np.asarray(Ks), axis=0), envelope["lo_env"], envelope["hi_env"]):
            curves.append(_curve_row(**base, group=group, facet="evenness", metric="ripley_K",
                                     param=f"equal_n={n_ref};null=global_envelope_95",
                                     x=float(r), y=float(y), y_lo=float(lo_e), y_hi=float(hi_e)))
    else:
        _emit("ripley_K", "evenness", radii, Ks, param=f"equal_n={n_ref}")
    _emit("g_function", "evenness", radii, Gs, param=f"equal_n={n_ref}")
    _persist_values(curves, base, group=group, facet="spread", metric="pairwise_distances", param=f"equal_n={n_ref};one_draw", values=tri_last)
    _persist_values(curves, base, group=group, facet="evenness", metric="nn_distance", param=f"equal_n={n_ref};one_draw", values=nn_last)


def _ngram_bitmasks(token_lists: Sequence[Sequence[str]], n: int) -> Tuple[List[int], np.ndarray]:
    """Per-text unique-n-gram bitmasks over a shared vocabulary + per-text n-gram totals.

    Group distinct-n = popcount(OR of member masks) / sum(member totals), which makes
    the label-permutation null cheap (integer ORs instead of set unions per draw).
    """
    vocab: Dict[Tuple[str, ...], int] = {}
    masks: List[int] = []
    totals = np.zeros(len(token_lists), dtype=float)
    for ti, tokens in enumerate(token_lists):
        grams = [tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)]
        totals[ti] = len(grams)
        mask = 0
        for g in set(grams):
            pos = vocab.setdefault(g, len(vocab))
            mask |= 1 << pos
        masks.append(mask)
    return masks, totals


def _lexical_rows(master: pd.DataFrame, idx: Dict[str, np.ndarray], *, base_kwargs: Dict[str, Any],
                  text_col: str, n_perm: int = 10000, seed: int = 42) -> List[Dict[str, Any]]:
    """Lexical-control rows (spec 1.9): distinct-n with permutation p, self-BLEU descriptive."""
    if text_col not in master.columns:
        return []
    texts = master[text_col].astype(str).tolist()
    tokens = [t.lower().split() for t in texts]
    rows: List[Dict[str, Any]] = []
    human_rows = np.asarray(idx["Human"], dtype=int)

    self_bleu_cache: Dict[str, float] = {}

    def _sb(group_name, rows_idx):
        if group_name not in self_bleu_cache:
            self_bleu_cache[group_name] = self_bleu([tokens[int(i)] for i in rows_idx])
        return self_bleu_cache[group_name]

    for n_gram in (1, 2):
        masks, totals = _ngram_bitmasks(tokens, n_gram)

        def _distinct(rows_idx):
            u = 0
            tot = 0.0
            for r in rows_idx:
                u |= masks[int(r)]
                tot += totals[int(r)]
            return (bin(u).count("1") / tot) if tot else np.nan

        h_val = _distinct(human_rows)
        for group in MODEL_GROUPS:
            g_rows = np.asarray(idx[group], dtype=int)
            comparison = _comparison_from_group(group)
            g_val = _distinct(g_rows)
            combined = np.concatenate([human_rows, g_rows])
            n_h = len(human_rows)
            obs = h_val - g_val
            rng = np.random.default_rng(seed)
            null = np.empty(n_perm, dtype=float)
            for b in range(n_perm):
                perm = rng.permutation(len(combined))
                sel = combined[perm]
                null[b] = _distinct(sel[:n_h]) - _distinct(sel[n_h:])
            p = float((np.sum(np.abs(null) >= abs(obs)) + 1) / (n_perm + 1))
            rows.append(_metric_row(**base_kwargs, comparison=comparison, facet="lexical_control",
                                    metric=f"distinct_{n_gram}", param=f"n={n_gram}", human_value=h_val, ai_value=g_val,
                                    effect_size=h_val / g_val if g_val else np.nan, effect_type="ratio",
                                    inference="permutation", stat=obs, p_raw=p,
                                    n_human=len(human_rows), n_ai=len(g_rows), n_perm_or_boot=n_perm,
                                    notes="lexical robustness control (spec 1.9); higher = more lexically diverse"))

    h_sb = _sb("Human", human_rows)
    for group in MODEL_GROUPS:
        g_sb = _sb(group, idx[group])
        rows.append(_metric_row(**base_kwargs, comparison=_comparison_from_group(group), facet="lexical_control",
                                metric="self_bleu", param="n=1..4", human_value=h_sb, ai_value=g_sb,
                                effect_size=g_sb - h_sb, effect_type="diff",
                                inference="descriptive", stat=g_sb - h_sb, p_raw=np.nan,
                                n_human=len(human_rows), n_ai=len(idx[group]),
                                notes="lexical robustness control; higher self-BLEU = more repetitive (descriptive, no test)"))
    return rows


def pooled_null_reference(
    X_pool: np.ndarray,
    stat_fns: Mapping[Tuple[str, str, str], Callable[[np.ndarray], float]],
    *,
    n: int,
    M: int = 999,
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """Same-n pooled-cloud null draws for the fingerprint axis (redesign spec 3.1).

    Returns long-form records (facet, metric, param, draw_idx, value): each of M draws of
    size n WITHOUT replacement from the pooled cloud, evaluated under every statistic. One
    draw loop serves all metrics so the draws are shared across the battery.
    """
    Xn = l2_normalize(X_pool)
    rng = np.random.default_rng(seed)
    records: List[Dict[str, Any]] = []
    for i in range(M):
        idx = rng.choice(Xn.shape[0], size=n, replace=False)
        Xs = Xn[idx]
        for (facet, metric, param), fn in stat_fns.items():
            records.append({"facet": facet, "metric": metric, "param": param,
                            "draw_idx": i, "value": float(fn(Xs))})
    return records


def build_proposal_facet_outputs(
    analysis: Any,
    *,
    text_branch: str,
    bootstrap_ai_idx_samples: np.ndarray,
    n_perm: int = 10000,
    n_boot: int = 1000,
    seed: int = 42,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Compute proposal facet tests, gradient, curve, and null-reference rows for one condition."""
    master = analysis.proposal_master.copy()
    X = l2_normalize(np.asarray(analysis.full_embeddings["embeddings"], dtype=float))
    idx = _group_indices(master)
    human = idx["Human"]
    rows: List[Dict[str, Any]] = []
    curves: List[Dict[str, Any]] = []
    grad_rows: List[Dict[str, Any]] = []
    radii = _radii_from_pooled(X)
    null_K = _null_curves_from_pool(X, radii, n=len(human), B=999, seed=seed, curve_fn=ripley_K)
    null_K_mean = np.nanmean(null_K, axis=0)

    base = dict(condition=analysis.condition, task="proposals", text_branch=text_branch, field="whole")
    base_kwargs = dict(condition=analysis.condition, task="proposals", text_branch=text_branch, field="whole")

    Xh = X[human]
    n_h = len(Xh)

    # Human M4 reference values (used as human_value on every comparison row).
    K_h = ripley_K(Xh, radii)
    env_h = global_envelope_test(K_h, null_K)
    area_h = float(np.trapz(K_h - null_K_mean, radii))

    for group in ["Human", *MODEL_GROUPS]:
        env_for_curves = global_envelope_test(ripley_K(X[idx[group]], radii), null_K)
        _append_embedding_curve_rows(curves, base=base, group=group, X_group=X[idx[group]],
                                     radii=radii, envelope=env_for_curves)

    # Jackknife replicates persisted once per group for boxplot panels (spec 1A.0).
    jack_cache: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for group in ["Human", *MODEL_GROUPS]:
        for metric, (facet, stat_fn) in REPLICATE_METRICS.items():
            jk = jackknife_ci(X[idx[group]], stat_fn)
            jack_cache[(group, metric)] = jk
            _persist_values(curves, base, group=group, facet=facet,
                            metric=f"{metric}_jackknife", param="", values=jk["replicates"])

    for group in MODEL_GROUPS:
        Xg = X[idx[group]]
        comparison = _comparison_from_group(group)
        n_g = len(Xg)

        # M0 spread (six convergent views, mean_pairwise primary).
        for metric, stat_fn in SPREAD_STATS.items():
            perm = label_permutation_test(Xh, Xg, stat_fn, B=n_perm, seed=seed, mode="within_diff")
            h_jk = jack_cache[("Human", metric)]
            g_jk = jack_cache[(group, metric)]
            ratio = h_jk["point"] / g_jk["point"] if g_jk["point"] else np.nan
            rows.append(_metric_row(**base_kwargs, comparison=comparison, facet="spread", metric=metric,
                                    human_value=h_jk["point"], ai_value=g_jk["point"], effect_size=ratio,
                                    effect_type="ratio", ci_lo=g_jk["lo"], ci_hi=g_jk["hi"],
                                    human_ci_lo=h_jk["lo"], human_ci_hi=h_jk["hi"],
                                    inference="permutation", stat=perm["delta_obs"], p_raw=perm["p_two_sided"],
                                    n_human=n_h, n_ai=n_g, n_perm_or_boot=n_perm,
                                    notes="spread facet; ci = 95% jackknife (AI group), human_ci = 95% jackknife (Human)"))

        # M1 richness (cosine kernel, q in {0,1,2}; headline q=1).
        for q in (0, 1, 2):
            stat_fn = lambda Z, q=q: vendi_scores(Z, (q,))[q]
            perm = label_permutation_test(Xh, Xg, stat_fn, B=n_perm, seed=seed, mode="within_diff")
            if q == 1:
                h_jk = jack_cache[("Human", "vendi")]
                g_jk = jack_cache[(group, "vendi")]
            else:
                h_jk = jackknife_ci(Xh, stat_fn)
                g_jk = jackknife_ci(Xg, stat_fn)
            ratio = h_jk["point"] / g_jk["point"] if g_jk["point"] else np.nan
            rows.append(_metric_row(**base_kwargs, comparison=comparison, facet="richness", metric="vendi",
                                    param=f"q={q}", human_value=h_jk["point"], ai_value=g_jk["point"],
                                    effect_size=ratio, effect_type="ratio", ci_lo=g_jk["lo"], ci_hi=g_jk["hi"],
                                    human_ci_lo=h_jk["lo"], human_ci_hi=h_jk["hi"],
                                    inference="permutation", stat=perm["delta_obs"], p_raw=perm["p_two_sided"],
                                    n_human=n_h, n_ai=n_g, n_perm_or_boot=n_perm))

        # M1 RBF-kernel sensitivity at sigma = {0.5, 1, 2} x median pairwise distance (spec 1.9).
        med = median_pairwise_distance(np.vstack([Xh, Xg]))
        for mult in (0.5, 1.0, 2.0):
            sigma = mult * med
            stat_fn = lambda Z, s=sigma: vendi_scores(Z, (1,), kernel="rbf", sigma=s)[1]
            perm = label_permutation_test(Xh, Xg, stat_fn, B=n_perm, seed=seed, mode="within_diff")
            h_val = float(stat_fn(Xh))
            g_val = float(stat_fn(Xg))
            rows.append(_metric_row(**base_kwargs, comparison=comparison, facet="richness", metric="vendi",
                                    param=f"q=1;kernel=rbf;sigma={mult}x_median", human_value=h_val, ai_value=g_val,
                                    effect_size=h_val / g_val if g_val else np.nan, effect_type="ratio",
                                    inference="permutation", stat=perm["delta_obs"], p_raw=perm["p_two_sided"],
                                    n_human=n_h, n_ai=n_g, n_perm_or_boot=n_perm,
                                    notes="RBF kernel-sensitivity robustness pass (spec 1.9)"))

        # M1-derived evenness slope (spec 4.2 formula: (VS0 - VS2) / VS0; larger = less even).
        slope_fn = lambda Z: vendi_slope(vendi_scores(Z, (0, 2)))
        perm = label_permutation_test(Xh, Xg, slope_fn, B=n_perm, seed=seed, mode="within_diff")
        h_jk = jack_cache[("Human", "vendi_slope")]
        g_jk = jack_cache[(group, "vendi_slope")]
        rows.append(_metric_row(**base_kwargs, comparison=comparison, facet="evenness", metric="vendi_slope",
                                param="q=0..2", human_value=h_jk["point"], ai_value=g_jk["point"],
                                effect_size=g_jk["point"] - h_jk["point"], effect_type="diff",
                                ci_lo=g_jk["lo"], ci_hi=g_jk["hi"], human_ci_lo=h_jk["lo"], human_ci_hi=h_jk["hi"],
                                inference="permutation", stat=perm["delta_obs"], p_raw=perm["p_two_sided"],
                                n_human=n_h, n_ai=n_g, n_perm_or_boot=n_perm,
                                notes="relative VS0->VS2 drop (spec 4.2); larger = few dominant modes = less even; effect = AI - Human"))

        # M2 geometric coverage, k in {2, 3, 5}; k=3 primary (spec 5.1 sweep).
        for k in (2, 3, 5):
            cov = coverage_density(Xh, Xg, k=k)
            split = split_half_reference(Xh, lambda A, B, kk=k: coverage_density(A, B, k=kk)["coverage"], n_splits=n_boot, seed=seed)
            rows.append(_metric_row(**base_kwargs, comparison=comparison, facet="coverage", metric="coverage_geometric",
                                    param=f"k={k}", human_value=float(np.nanmedian(split)), ai_value=cov["coverage"],
                                    effect_size=cov["coverage"], effect_type="coverage",
                                    ci_lo=float(np.nanpercentile(split, 2.5)), ci_hi=float(np.nanpercentile(split, 97.5)),
                                    inference="split_half_reference", stat=cov["coverage"],
                                    p_raw=float((np.sum(split <= cov["coverage"]) + 1) / (len(split) + 1)),
                                    n_human=n_h, n_ai=n_g, n_perm_or_boot=n_boot,
                                    notes=f"density={cov['density']:.4g}; human_value = median human split-half coverage (parity ref); ci = split-half band"))
            rows.append(_metric_row(**base_kwargs, comparison=comparison, facet="coverage", metric="coverage_density",
                                    param=f"k={k}", human_value=np.nan, ai_value=cov["density"],
                                    effect_size=cov["density"], effect_type="density",
                                    inference="descriptive", stat=cov["density"],
                                    n_human=n_h, n_ai=n_g,
                                    notes="companion to coverage_geometric (Naeem et al. 2020); ~precision / on-manifold-ness"))

        # M3 dimensionality.
        for metric, stat_fn in [("participation_ratio", participation_ratio), ("effective_rank", effective_rank)]:
            perm = label_permutation_test(Xh, Xg, stat_fn, B=n_perm, seed=seed, mode="within_diff")
            h_jk = jack_cache[("Human", metric)]
            g_jk = jack_cache[(group, metric)]
            rows.append(_metric_row(**base_kwargs, comparison=comparison, facet="dimensionality", metric=metric,
                                    human_value=h_jk["point"], ai_value=g_jk["point"],
                                    effect_size=h_jk["point"] - g_jk["point"], effect_type="diff",
                                    ci_lo=g_jk["lo"], ci_hi=g_jk["hi"], human_ci_lo=h_jk["lo"], human_ci_hi=h_jk["hi"],
                                    inference="permutation", stat=perm["delta_obs"], p_raw=perm["p_two_sided"],
                                    n_human=n_h, n_ai=n_g, n_perm_or_boot=n_perm))

        # M4 evenness (global envelope; human excess area carried as human_value).
        K_obs = ripley_K(Xg, radii)
        env = global_envelope_test(K_obs, null_K)
        area = float(np.trapz(K_obs - null_K_mean, radii))
        rows.append(_metric_row(**base_kwargs, comparison=comparison, facet="evenness", metric="ripley_excess",
                                param="r=pooled_q01_q50", human_value=area_h, ai_value=area,
                                effect_size=area, effect_type="envelope_area",
                                inference="global_envelope", stat=env.get("stat"), p_raw=env["p"],
                                n_human=n_h, n_ai=n_g, n_perm_or_boot=999,
                                notes=f"AI excess short-range mass vs pooled-cloud null (M=999); human excess = {area_h:.4g} (env p = {env_h['p']:.4g}); simultaneous envelope"))

        # M5 displacement.
        for metric, stat_fn in [("mmd2", mmd2_rbf), ("ot_wasserstein", wasserstein_ot)]:
            perm = label_permutation_test(Xh, Xg, stat_fn, B=n_perm, seed=seed, mode="two_sample")
            rows.append(_metric_row(**base_kwargs, comparison=comparison, facet="displacement", metric=metric,
                                    human_value=None, ai_value=None, effect_size=perm["delta_obs"],
                                    effect_type="two_sample_distance",
                                    ci_lo=float(np.nanpercentile(perm["null"], 2.5)), ci_hi=float(np.nanpercentile(perm["null"], 97.5)),
                                    inference="two_sample_permutation", stat=perm["delta_obs"], p_raw=perm["p_two_sided"],
                                    n_human=n_h, n_ai=n_g, n_perm_or_boot=n_perm,
                                    notes="M5 directional check; read jointly with coverage (spec 8.3); larger = more displaced; ci = permutation null band"))

    # Human split-half displacement floor (spec 8.4): the same-distribution reference.
    for metric, stat_fn in [("mmd2", mmd2_rbf), ("ot_wasserstein", wasserstein_ot)]:
        floor = split_half_reference(Xh, stat_fn, n_splits=min(n_boot, 500), seed=seed)
        rows.append(_metric_row(**base_kwargs, comparison="human_split_half", facet="displacement", metric=metric,
                                human_value=None, ai_value=None, effect_size=float(np.nanmedian(floor)),
                                effect_type="two_sample_distance",
                                ci_lo=float(np.nanpercentile(floor, 2.5)), ci_hi=float(np.nanpercentile(floor, 97.5)),
                                inference="split_half_reference", stat=float(np.nanmedian(floor)),
                                n_human=n_h, n_ai=n_h, n_perm_or_boot=len(floor),
                                notes="human split-half same-distribution floor for the M5 bar figure (spec 8.4)"))

    # Pooled Human vs All-AI: every metric via the cached without-replacement subsamples.
    Xai_pool = X[idx["All AI"]]
    ai_abs = idx["All AI"]
    abs_to_pool = {int(abs_i): pos for pos, abs_i in enumerate(ai_abs)}
    pool_samples = np.asarray([[abs_to_pool[int(v)] for v in sample] for sample in bootstrap_ai_idx_samples], dtype=int)
    comparison = "human_vs_pooled_ai"
    pooled_note = "pooled All-AI without-replacement subsample to n=23 (AI n=23 subsampled from 69)"

    pooled_stats: Dict[Tuple[str, str, str], Callable[[np.ndarray], float]] = {}
    for metric, stat_fn in SPREAD_STATS.items():
        pooled_stats[("spread", metric, "")] = stat_fn
    for q in (0, 1, 2):
        pooled_stats[("richness", "vendi", f"q={q}")] = lambda Z, q=q: vendi_scores(Z, (q,))[q]
    pooled_stats[("evenness", "vendi_slope", "q=0..2")] = lambda Z: vendi_slope(vendi_scores(Z, (0, 2)))
    pooled_stats[("dimensionality", "participation_ratio", "")] = participation_ratio
    pooled_stats[("dimensionality", "effective_rank", "")] = effective_rank
    pooled_stats[("evenness", "ripley_excess", "r=pooled_q01_q50")] = lambda Z: float(np.trapz(ripley_K(Z, radii) - null_K_mean, radii))

    for (facet, metric_name, param), stat_fn in pooled_stats.items():
        human_value = float(stat_fn(Xh))
        vals = subsample_pooled(Xai_pool, pool_samples, stat_fn)
        ai_mean = float(np.nanmean(vals))
        if facet in {"spread", "richness"}:
            effect, effect_type = (human_value / ai_mean if ai_mean else np.nan), "ratio"
        elif metric_name == "ripley_excess":
            effect, effect_type = ai_mean, "envelope_area"
        else:
            effect, effect_type = human_value - ai_mean, "diff"
        # One-sided empirical p in the predicted direction (AI below Human for
        # diversity metrics; AI above for clumping metrics ripley_excess / vendi_slope).
        if metric_name in {"ripley_excess", "vendi_slope"}:
            p = float((np.sum(vals <= human_value) + 1) / (len(vals) + 1))
        else:
            p = float((np.sum(vals >= human_value) + 1) / (len(vals) + 1))
        rows.append(_metric_row(**base_kwargs, comparison=comparison, facet=facet, metric=metric_name, param=param,
                                human_value=human_value, ai_value=ai_mean, effect_size=effect, effect_type=effect_type,
                                ci_lo=float(np.nanpercentile(vals, 2.5)), ci_hi=float(np.nanpercentile(vals, 97.5)),
                                inference="same_size_subsample", stat=human_value - ai_mean, p_raw=p,
                                n_human=n_h, n_ai=n_h, n_perm_or_boot=len(vals), notes=pooled_note))
        _persist_values(curves, base, group="All AI", facet=facet,
                        metric=f"{metric_name}_pooled_subsample", param=param, values=vals)

    # Pooled coverage + density.
    cov_pairs = [coverage_density(Xh, Xai_pool[s], k=3) for s in pool_samples]
    cov_vals = np.asarray([c["coverage"] for c in cov_pairs], dtype=float)
    den_vals = np.asarray([c["density"] for c in cov_pairs], dtype=float)
    split = split_half_reference(Xh, lambda A, B: coverage_density(A, B, k=3)["coverage"], n_splits=n_boot, seed=seed)
    rows.append(_metric_row(**base_kwargs, comparison=comparison, facet="coverage", metric="coverage_geometric",
                            param="k=3", human_value=float(np.nanmedian(split)), ai_value=float(np.nanmean(cov_vals)),
                            effect_size=float(np.nanmean(cov_vals)), effect_type="coverage",
                            ci_lo=float(np.nanpercentile(cov_vals, 2.5)), ci_hi=float(np.nanpercentile(cov_vals, 97.5)),
                            inference="same_size_subsample_vs_split_half", stat=float(np.nanmean(cov_vals)),
                            p_raw=float((np.sum(cov_vals >= np.nanmedian(split)) + 1) / (len(cov_vals) + 1)),
                            n_human=n_h, n_ai=n_h, n_perm_or_boot=len(cov_vals),
                            notes="human_value = median split-half coverage (parity ref); " + pooled_note))
    rows.append(_metric_row(**base_kwargs, comparison=comparison, facet="coverage", metric="coverage_density",
                            param="k=3", human_value=np.nan, ai_value=float(np.nanmean(den_vals)),
                            effect_size=float(np.nanmean(den_vals)), effect_type="density",
                            ci_lo=float(np.nanpercentile(den_vals, 2.5)), ci_hi=float(np.nanpercentile(den_vals, 97.5)),
                            inference="same_size_subsample", stat=float(np.nanmean(den_vals)),
                            n_human=n_h, n_ai=n_h, n_perm_or_boot=len(den_vals), notes=pooled_note))
    _persist_values(curves, base, group="All AI", facet="coverage", metric="coverage_geometric_pooled_subsample", param="k=3", values=cov_vals)
    _persist_values(curves, base, group="All AI", facet="coverage", metric="coverage_density_pooled_subsample", param="k=3", values=den_vals)
    _persist_values(curves, base, group="Human", facet="coverage", metric="coverage_geometric_split_half", param="k=3", values=split)

    # Pooled displacement: subsample distribution, referenced against the split-half floor.
    for metric, stat_fn in [("mmd2", mmd2_rbf), ("ot_wasserstein", wasserstein_ot)]:
        vals = np.asarray([stat_fn(Xh, Xai_pool[s]) for s in pool_samples], dtype=float)
        floor = split_half_reference(Xh, stat_fn, n_splits=min(n_boot, 500), seed=seed)
        p = float((np.sum(floor >= np.nanmean(vals)) + 1) / (len(floor) + 1))
        rows.append(_metric_row(**base_kwargs, comparison=comparison, facet="displacement", metric=metric,
                                human_value=None, ai_value=None, effect_size=float(np.nanmean(vals)),
                                effect_type="two_sample_distance",
                                ci_lo=float(np.nanpercentile(vals, 2.5)), ci_hi=float(np.nanpercentile(vals, 97.5)),
                                inference="same_size_subsample_vs_split_half_floor", stat=float(np.nanmean(vals)), p_raw=p,
                                n_human=n_h, n_ai=n_h, n_perm_or_boot=len(vals),
                                notes="p = fraction of human split-half floor >= pooled mean (exploratory); " + pooled_note))
        _persist_values(curves, base, group="All AI", facet="displacement", metric=f"{metric}_pooled_subsample", param="", values=vals)

    # Lexical robustness control (spec 1.9).
    rows.extend(_lexical_rows(master, idx, base_kwargs=base_kwargs, text_col="full_text",
                              n_perm=min(n_perm, 1000), seed=seed))

    tests_df = pd.DataFrame(rows)

    # Gradient tests (spec 1.6): predicted diversity ordering Claude < Gemini < GPT < Human.
    gradient_specs = [
        ("spread", "mean_pairwise", "", lambda Z: mean_pairwise(Z), "increasing", "claude<gemini<gpt<human"),
        ("richness", "vendi", "q=1", lambda Z: vendi_scores(Z, (1,))[1], "increasing", "claude<gemini<gpt<human"),
        ("dimensionality", "participation_ratio", "", participation_ratio, "increasing", "claude<gemini<gpt<human"),
        ("coverage", "coverage_geometric", "k=3", None, "increasing", "claude<gemini<gpt<human"),
        ("evenness", "ripley_excess", "r=pooled_q01_q50", lambda Z: -float(np.trapz(ripley_K(Z, radii) - null_K_mean, radii)), "increasing", "claude<gemini<gpt<human"),
        ("displacement", "mmd2", "", None, "decreasing", "claude>gemini>gpt (M5 flip: larger = more displaced)"),
    ]
    for facet, metric, param, stat_fn, direction, order_label in gradient_specs:
        if metric == "coverage_geometric":
            values = [coverage_density(Xh, X[idx[g]], k=3)["coverage"] for g in MODEL_GROUPS]
            values.append(float(np.nanmedian(split)))
            groups_for_jt = [np.array([v]) for v in values]
            note = "single coverage values per group; human = split-half median"
        elif metric == "mmd2":
            groups_for_jt = []
            values = []
            for g in MODEL_GROUPS:
                Xg = X[idx[g]]
                reps = np.asarray([mmd2_rbf(Xh, np.delete(Xg, i, axis=0)) for i in range(len(Xg))], dtype=float)
                groups_for_jt.append(reps)
                values.append(float(mmd2_rbf(Xh, Xg)))
            note = "JT over LOO replicates of Human<->model MMD2; predicted DECREASING (spec 8.2 direction flip)"
        else:
            groups_for_jt = [jackknife_ci(X[idx[g]], stat_fn)["replicates"] for g in ["Claude", "Gemini", "GPT", "Human"]]
            values = [float(stat_fn(X[idx[g]])) for g in ["Claude", "Gemini", "GPT", "Human"]]
            note = "JT over leave-one-out jackknife replicates"
        jt = jonckheere_terpstra(groups_for_jt, alternative=direction)
        if direction == "increasing":
            direction_ok = bool(all(x <= y for x, y in zip(values, values[1:])))
        else:
            direction_ok = bool(all(x >= y for x, y in zip(values, values[1:])))
        grad_rows.append({"condition": analysis.condition, "task": "proposals", "text_branch": text_branch,
                          "field": "whole", "facet": facet, "metric": metric, "param": param, "order": order_label,
                          "JT": jt["JT"], "p_raw": jt["p"], "p_fdr": np.nan, "direction_ok": direction_ok,
                          "notes": note})
    grad_df = pd.DataFrame(grad_rows)
    if not grad_df.empty:
        grad_df["p_fdr"] = benjamini_hochberg(grad_df["p_raw"])

    # Fingerprint null reference (redesign spec 3.1): M=999 same-n draws of the pooled
    # proposal cloud under the battery statistics. Ripley excess reuses the null_K curves
    # already drawn (same construction), so no extra draws are needed for it. Uses a
    # dedicated rng stream (seed+1) so every pre-existing seeded computation is untouched.
    null_stat_fns = {
        ("spread", "mean_pairwise", ""): mean_pairwise,
        ("richness", "vendi", "q=1"): lambda Z: vendi_scores(Z, (1,))[1],
        ("dimensionality", "participation_ratio", ""): participation_ratio,
        ("evenness", "vendi_slope", "q=0..2"): lambda Z: vendi_slope(vendi_scores(Z, (0, 2))),
    }
    null_records = pooled_null_reference(X, null_stat_fns, n=len(human), M=999, seed=seed + 1)
    for i, curve in enumerate(null_K):
        null_records.append({"facet": "evenness", "metric": "ripley_excess", "param": "r=pooled_q01_q50",
                             "draw_idx": i, "value": float(np.trapz(curve - null_K_mean, radii))})
    nulls_df = pd.DataFrame(null_records)
    for col, val in [("condition", analysis.condition), ("task", "proposals"),
                     ("text_branch", text_branch), ("field", "whole")]:
        nulls_df[col] = val
    return tests_df, grad_df, pd.DataFrame(curves), nulls_df


def _review_panel_metrics_human(Xh: np.ndarray, radii: np.ndarray, null_mean: np.ndarray) -> Dict[Tuple[str, str, str], float]:
    """Human panel values, computed once per proposal (independent of AI combos)."""
    m = Xh.shape[0]
    out = {
        ("richness", "vendi", "q=1"): vendi_scores(Xh, (1,))[1],
        ("dimensionality", "participation_ratio", ""): participation_ratio(Xh),
        ("dimensionality", "effective_rank", ""): effective_rank(Xh),
        ("coverage", "coverage_geometric", "k=panel_adaptive"): loo_self_coverage(Xh, k=3) if m >= 3 else np.nan,
        ("evenness", "vendi_slope", "q=0..2"): vendi_slope(vendi_scores(Xh, (0, 2))),
        ("evenness", "ripley_excess", "r=pooled_q01_q50"): float(np.trapz(ripley_K(Xh, radii) - null_mean, radii)),
    }
    for metric, stat_fn in SPREAD_STATS.items():
        out[("spread", metric, "")] = stat_fn(Xh)
    return out


def _review_panel_metrics_ai(Xh: np.ndarray, Xa: np.ndarray, radii: np.ndarray, null_mean: np.ndarray) -> Dict[Tuple[str, str, str], float]:
    """AI panel values for one enumerated exact-n combination."""
    m = Xh.shape[0]
    out = {
        ("richness", "vendi", "q=1"): vendi_scores(Xa, (1,))[1],
        ("dimensionality", "participation_ratio", ""): participation_ratio(Xa),
        ("dimensionality", "effective_rank", ""): effective_rank(Xa),
        ("coverage", "coverage_geometric", "k=panel_adaptive"): coverage_density(Xh, Xa, k=min(3, max(1, m - 1)))["coverage"],
        ("evenness", "vendi_slope", "q=0..2"): vendi_slope(vendi_scores(Xa, (0, 2))),
        ("evenness", "ripley_excess", "r=pooled_q01_q50"): float(np.trapz(ripley_K(Xa, radii) - null_mean, radii)),
    }
    for metric, stat_fn in SPREAD_STATS.items():
        out[("spread", metric, "")] = stat_fn(Xa)
    return out


def build_review_facet_outputs(
    analysis: Any,
    combination_cache: Mapping[str, Mapping[str, Dict[str, Any]]],
    *,
    text_branch: str,
    field: str = "whole",
    n_boot: int = 1000,
    n_perm: int = 10000,
    seed: int = 42,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Compute paired review facet outputs for one condition and field."""
    review_master = analysis.review_master.copy()
    X = l2_normalize(np.asarray(analysis.review_embeddings["embeddings"], dtype=float))
    uid_to_idx = {str(uid): i for i, uid in enumerate(review_master["review_uid"].astype(str))}
    cohort_by_target: Dict[str, str] = {}
    if "target_cohort" in review_master.columns:
        cohort_by_target = (review_master.groupby(review_master["target_proposal_uid"].astype(str))["target_cohort"]
                            .first().astype(str).to_dict())
    rows: List[Dict[str, Any]] = []
    paired_rows: List[Dict[str, Any]] = []
    curves: List[Dict[str, Any]] = []
    per_metric_values: Dict[Tuple[str, str, str], List[Tuple[float, float]]] = {}
    base = dict(condition=analysis.condition, task="reviews", text_branch=text_branch, field=field)
    base_kwargs = dict(condition=analysis.condition, task="reviews", text_branch=text_branch, field=field)

    # Shared radii + per-panel-size pooled-cloud nulls (spec 7.2): one grid per cell,
    # M=999 draws of size m from the whole review cloud.
    radii = _radii_from_pooled(X)
    panel_sizes = sorted({len(info["human_review_uids"]) for comp in combination_cache.values() for info in comp.values() if info.get("eligible", False)})
    null_mean_by_m: Dict[int, np.ndarray] = {}
    for m in panel_sizes:
        null_curves = _null_curves_from_pool(X, radii, n=m, B=999, seed=seed + m, curve_fn=ripley_K)
        null_mean_by_m[m] = np.nanmean(null_curves, axis=0)

    # Whole-cloud illustration curves at EQUAL n (groups subsampled to the human count).
    curve_groups: Dict[str, np.ndarray] = {}
    if "source_group" in review_master.columns:
        for group in ["Human", *MODEL_GROUPS]:
            idx = review_master.index[review_master["source_group"].eq(group)].to_numpy()
            if len(idx) >= 2:
                curve_groups[group] = idx
    if "review_source" in review_master.columns:
        ai_idx_all = review_master.index[review_master["review_source"].eq("ai")].to_numpy()
    elif "source_family" in review_master.columns:
        ai_idx_all = review_master.index[review_master["source_family"].ne("human")].to_numpy()
    else:
        ai_idx_all = np.array([], dtype=int)
    if len(ai_idx_all) >= 2:
        curve_groups["All AI"] = ai_idx_all
    if curve_groups:
        n_ref = min(len(v) for v in curve_groups.values())
        null_curves_ref = _null_curves_from_pool(X, radii, n=n_ref, B=999, seed=seed, curve_fn=ripley_K)
        envelope_ref = {"lo_env": np.nanpercentile(null_curves_ref, 2.5, axis=0), "hi_env": np.nanpercentile(null_curves_ref, 97.5, axis=0)}
        # For the illustration band use the simultaneous form as well.
        center = np.nanmean(null_curves_ref, axis=0)
        k95 = float(np.nanpercentile(np.nanmax(np.abs(null_curves_ref - center[None, :]), axis=1), 95))
        envelope_ref = {"lo_env": center - k95, "hi_env": center + k95}
        for group, idx_for_group in curve_groups.items():
            _append_equal_n_curve_rows(curves, base=base, group=group, X_group=X[idx_for_group],
                                       n_ref=n_ref, radii=radii, envelope=envelope_ref, seed=seed)

    for comparison in ["all_ai", "claude", "gemini", "gpt"]:
        comp_map = combination_cache.get(comparison, {})
        comparison_name = "human_vs_pooled_ai" if comparison == "all_ai" else f"human_vs_{comparison}"
        values_by_metric: Dict[Tuple[str, str, str], List[Tuple[str, float, float, int]]] = {}
        for target_uid, info in comp_map.items():
            if not info.get("eligible", False):
                continue
            human_uids = [str(u) for u in info["human_review_uids"]]
            human_idx = [uid_to_idx[u] for u in human_uids]
            Xh = X[human_idx]
            m = len(human_idx)
            null_mean = null_mean_by_m[m]
            h_metrics = _review_panel_metrics_human(Xh, radii, null_mean)
            ai_metric_accum: Dict[Tuple[str, str, str], List[float]] = {}
            for combo in info["ai_panel_combinations"]:
                ai_idx = [uid_to_idx[str(u)] for u in combo]
                Xa = X[ai_idx]
                metrics = _review_panel_metrics_ai(Xh, Xa, radii, null_mean)
                for key, a_val in metrics.items():
                    ai_metric_accum.setdefault(key, []).append(a_val)
            for key, ai_vals in ai_metric_accum.items():
                h_val = h_metrics[key]
                ai_val = float(np.nanmean(ai_vals))
                values_by_metric.setdefault(key, []).append((str(target_uid), h_val, ai_val, m))

        for (facet, metric, param), vals in values_by_metric.items():
            if not vals:
                continue
            target_uids, h_vals, a_vals, ns = zip(*vals)
            h_arr = np.asarray(h_vals, dtype=float)
            a_arr = np.asarray(a_vals, dtype=float)
            test = paired_wilcoxon(h_arr, a_arr)
            delta_lo, delta_hi = paired_delta_bootstrap_ci(h_arr, a_arr, seed=seed)
            # Spec 1A.9 orientation: Cliff's delta (AI - Human) - negative = AI panels lower.
            delta_ai = -test["cliffs_delta"]
            delta_ci = (-delta_hi if np.isfinite(delta_hi) else np.nan, -delta_lo if np.isfinite(delta_lo) else np.nan)
            notes = ("paired across target proposals; AI value = mean over exact-n enumerated panels; "
                     "effect = Cliff's delta (AI - Human), negative = AI lower; ci = bootstrap 95% CI of the delta (resampling proposals)")
            if metric == "coverage_geometric":
                notes += "; human reference = leave-one-out self-coverage, defined for m>=3 panels only (spec 11.2 k-vs-m decision)"
            if metric == "ripley_excess":
                notes += "; excess area vs pooled review-cloud null at matched panel size m"
            rows.append(_metric_row(**base_kwargs, comparison=comparison_name, facet=facet, metric=metric, param=param,
                                    human_value=float(np.nanmean(h_arr)), ai_value=float(np.nanmean(a_arr)),
                                    effect_size=delta_ai, effect_type="cliffs_delta",
                                    ci_lo=delta_ci[0], ci_hi=delta_ci[1],
                                    inference="paired_wilcoxon", stat=test["W"], p_raw=test["p"],
                                    n_human=float(np.nanmean(ns)), n_ai=float(np.nanmean(ns)),
                                    n_perm_or_boot=test["n_pairs"], notes=notes))
            per_metric_values[(comparison_name, metric, param)] = list(zip(h_arr, a_arr))
            for target_uid, h_val, a_val, n_h in vals:
                paired_rows.append({"condition": analysis.condition, "text_branch": text_branch, "field": field,
                                    "comparison": comparison_name, "facet": facet, "metric": metric, "param": param,
                                    "target_proposal_uid": target_uid,
                                    "target_cohort": cohort_by_target.get(str(target_uid), ""),
                                    "n_human_reviews": n_h, "human_value": h_val, "ai_value": a_val,
                                    "paired_diff": h_val - a_val})

    # Reviews M5: pooled whole-cloud exploratory companion, not paired (spec 8.5).
    if field == "whole":
        human_idx = review_master.index[review_master["review_source"].eq("human")].to_numpy()
        ai_idx = review_master.index[review_master["review_source"].eq("ai")].to_numpy()
        mmd_res = mmd2_permutation_test(X[human_idx], X[ai_idx], B=n_perm, seed=seed)
        rows.append(_metric_row(**base_kwargs, comparison="human_vs_pooled_ai", facet="displacement", metric="mmd2",
                                human_value=None, ai_value=None, effect_size=mmd_res["delta_obs"],
                                effect_type="two_sample_distance",
                                ci_lo=float(np.nanpercentile(mmd_res["null"], 2.5)), ci_hi=float(np.nanpercentile(mmd_res["null"], 97.5)),
                                inference="two_sample_permutation", stat=mmd_res["delta_obs"], p_raw=mmd_res["p_two_sided"],
                                n_human=len(human_idx), n_ai=len(ai_idx), n_perm_or_boot=n_perm,
                                notes="M5 review companion; UNPAIRED whole-cloud, exploratory (spec 8.5); ci = permutation null band"))
        try:
            ot_res = ot_permutation_test(X[human_idx], X[ai_idx], B=min(n_perm, 1000), seed=seed)
            rows.append(_metric_row(**base_kwargs, comparison="human_vs_pooled_ai", facet="displacement", metric="ot_wasserstein",
                                    human_value=None, ai_value=None, effect_size=ot_res["delta_obs"],
                                    effect_type="two_sample_distance",
                                    ci_lo=float(np.nanpercentile(ot_res["null"], 2.5)), ci_hi=float(np.nanpercentile(ot_res["null"], 97.5)),
                                    inference="two_sample_permutation", stat=ot_res["delta_obs"], p_raw=ot_res["p_two_sided"],
                                    n_human=len(human_idx), n_ai=len(ai_idx), n_perm_or_boot=min(n_perm, 1000),
                                    notes="M5 review companion; UNPAIRED whole-cloud, exploratory (spec 8.5)"))
        except ImportError:
            pass

    tests_df = pd.DataFrame(rows)

    # Gradient over paired Human-AI differences. Predicted diversity ordering is
    # Claude < Gemini < GPT (< Human), so the paired differences (Human - AI) are
    # predicted to DECREASE from Claude to GPT (spec 1.6 + 11.3).
    grad_rows = []
    for facet, metric, param in [("richness", "vendi", "q=1"),
                                 ("spread", "mean_pairwise", ""),
                                 ("dimensionality", "participation_ratio", ""),
                                 ("coverage", "coverage_geometric", "k=panel_adaptive"),
                                 ("evenness", "ripley_excess", "r=pooled_q01_q50")]:
        vals = []
        for comp in ["human_vs_claude", "human_vs_gemini", "human_vs_gpt"]:
            key = (comp, metric, param)
            if key not in per_metric_values:
                vals.append(np.array([np.nan]))
            else:
                h, a = zip(*per_metric_values[key])
                vals.append(np.asarray(h, dtype=float) - np.asarray(a, dtype=float))
        if all(np.isfinite(v).any() for v in vals):
            jt = jonckheere_terpstra(vals, alternative="decreasing")
            means = [float(np.nanmean(v)) for v in vals]
            grad_rows.append({"condition": analysis.condition, "task": "reviews", "text_branch": text_branch,
                              "field": field, "facet": facet, "metric": metric, "param": param,
                              "order": "claude<gemini<gpt<human (diversity); paired diffs predicted decreasing",
                              "JT": jt["JT"], "p_raw": jt["p"], "p_fdr": np.nan,
                              "direction_ok": bool(all(x >= y for x, y in zip(means, means[1:]))),
                              "notes": "JT over paired Human-AI differences by model, alternative = decreasing"})
    grad_df = pd.DataFrame(grad_rows)
    if not grad_df.empty:
        grad_df["p_fdr"] = benjamini_hochberg(grad_df["p_raw"])
    return tests_df, grad_df, pd.DataFrame(curves), pd.DataFrame(paired_rows)


# ---------------------------------------------------------------------------
# Interleaving statistics (descriptive; SI panel). Answers "does either group
# occupy territory the other never touches?" via cross-group nearest-neighbor
# distances, benchmarked against human-to-human spacing. No inference is run.
# ---------------------------------------------------------------------------

def interleaving_distances(X_human: np.ndarray, X_ai: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Cross-group NN distances: (AI->nearest human, human->nearest other human, human->nearest AI)."""
    Xh = l2_normalize(X_human)
    Xa = l2_normalize(X_ai)
    D_ah = cosine_dist(Xa, Xh)
    d_ah = D_ah.min(axis=1)
    d_ha = D_ah.min(axis=0)
    D_hh = cosine_dist(Xh)
    np.fill_diagonal(D_hh, np.inf)
    d_hh = D_hh.min(axis=1)
    return d_ah, d_hh, d_ha


def interleaving_summary(d_ah: np.ndarray, d_hh: np.ndarray, d_ha: np.ndarray) -> Dict[str, float]:
    """Summary rows for the interleaving CSV.

    The yardstick is q90 of human-to-human NN spacing: 'human-only fringe' = share of
    human items whose nearest AI item is farther than that yardstick; 'AI-only pocket'
    = share of AI items whose nearest human item is farther. By construction ~10% of
    human items exceed the yardstick against their own group - that is the reference
    rate against which the two shares are read.
    """
    d_ah = np.asarray(d_ah, dtype=float)
    d_hh = np.asarray(d_hh, dtype=float)
    d_ha = np.asarray(d_ha, dtype=float)
    q90 = float(np.percentile(d_hh, 90))
    return {
        "ai_to_nearest_human_median": float(np.median(d_ah)),
        "ai_to_nearest_human_q90": float(np.percentile(d_ah, 90)),
        "human_to_nearest_human_median": float(np.median(d_hh)),
        "human_to_nearest_human_q90": q90,
        "human_to_nearest_ai_median": float(np.median(d_ha)),
        "human_to_nearest_ai_q90": float(np.percentile(d_ha, 90)),
        "share_human_fringe": float(np.mean(d_ha > q90)),
        "share_ai_pocket": float(np.mean(d_ah > q90)),
        "n_ai": float(len(d_ah)),
        "n_human": float(len(d_hh)),
    }


# ---------------------------------------------------------------------------
# M6 domain-coverage helpers (union metrics; used by notebook 02).
# ---------------------------------------------------------------------------

def popcount(x: int) -> int:
    return bin(x).count("1")


def union_mask(masks: Sequence[int], rows: Iterable[int]) -> int:
    out = 0
    for r in rows:
        out |= masks[int(r)]
    return out


def union_count(masks: Sequence[int], rows: Iterable[int]) -> int:
    return popcount(union_mask(masks, rows))


def permutation_union_test(masks: Sequence[int], rows_a: np.ndarray, rows_b: np.ndarray,
                           *, B: int = 10000, seed: int = 42) -> Dict[str, Any]:
    """Label-permutation test on the union-count difference (spec 9.3, within_diff mode)."""
    rows_a = np.asarray(rows_a, dtype=int)
    rows_b = np.asarray(rows_b, dtype=int)
    combined = np.concatenate([rows_a, rows_b])
    n_a = len(rows_a)
    obs = union_count(masks, rows_a) - union_count(masks, rows_b)
    rng = np.random.default_rng(seed)
    null = np.empty(B, dtype=float)
    for i in range(B):
        perm = rng.permutation(len(combined))
        sel = combined[perm]
        null[i] = union_count(masks, sel[:n_a]) - union_count(masks, sel[n_a:])
    p = float((np.sum(np.abs(null) >= abs(obs)) + 1) / (B + 1))
    return {"delta_obs": float(obs), "p_two_sided": p, "null": null}


def jackknife_union(masks: Sequence[int], rows: np.ndarray, alpha: float = 0.05) -> Dict[str, Any]:
    """Leave-one-out jackknife for a union count."""
    rows = np.asarray(rows, dtype=int)
    point = union_count(masks, rows)
    reps = np.asarray([union_count(masks, np.delete(rows, i)) for i in range(len(rows))], dtype=float)
    lo, hi = np.nanpercentile(reps, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"point": float(point), "lo": float(lo), "hi": float(hi), "replicates": reps}


def write_facet_outputs(
    tables_dir: Path,
    figures_dir: Path,
    tests_df: pd.DataFrame,
    gradient_df: pd.DataFrame,
    curves_df: pd.DataFrame,
    paired_df: pd.DataFrame | None = None,
) -> None:
    """Persist standard facet output files (legacy helper; notebooks now write directly)."""
    tables_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)
    tests_df.to_csv(tables_dir / "facet_diversity_tests.csv", index=False)
    gradient_df.to_csv(tables_dir / "facet_diversity_gradient.csv", index=False)
    curves_to_write = curves_df.copy()
    for numeric_col in ["x", "y", "y_lo", "y_hi"]:
        if numeric_col in curves_to_write.columns:
            curves_to_write[numeric_col] = pd.to_numeric(curves_to_write[numeric_col], errors="coerce")
    try:
        curves_to_write.to_parquet(tables_dir / "facet_diversity_curves.parquet", index=False)
    except Exception:
        curves_to_write.to_csv(tables_dir / "facet_diversity_curves.csv", index=False)
    if paired_df is not None and not paired_df.empty:
        paired_df.to_csv(tables_dir / "facet_review_paired_long.csv", index=False)


# ---------------------------------------------------------------------------
# Simpson diversity index (explicit, for reporting) - spec companion to richness.
# Two flavors, both at matched sample size:
#   * similarity-sensitive (embedding): Simpson on the kernel eigenvalues; inverse
#     Simpson == Vendi VS_2, Gini-Simpson == 1 - mean squared cosine similarity.
#   * classical categorical: textbook D = sum(p_i^2) on discrete literature regions.
# Inference mirrors the facet battery: per-model 23-vs-23 label permutation, pooled
# Human-vs-All-AI via cached equal-n subsamples, jackknife CIs; reviews are paired
# within proposal with Cliff's delta, exactly like the other review facets.
# ---------------------------------------------------------------------------

_SIMPSON_KINDS = (("gini_simpson", "gini"), ("inverse_simpson", "inverse"))


def build_proposal_simpson_tests(
    embeddings: np.ndarray,
    master: pd.DataFrame,
    idx_cache: np.ndarray,
    *,
    condition: str,
    text_branch: str,
    region_labels: Sequence[Any] | None = None,
    n_perm: int = 10000,
    seed: int = 42,
) -> pd.DataFrame:
    """Simpson diversity for proposals (similarity-sensitive + optional categorical).

    `embeddings` is the full proposal embedding matrix; `master` provides the group
    membership; `idx_cache` is the cached (B, n_human) without-replacement subsample of
    the pooled-AI rows used everywhere else for equal-n comparison; `region_labels`, if
    given (one discrete literature region per proposal, NaN allowed), adds the classical
    categorical Simpson. All comparisons are Human vs each model and Human vs pooled AI at
    matched n = 23.
    """
    X = np.asarray(embeddings, dtype=float)
    groups = _group_indices(master)
    human_idx = groups["Human"]
    ai_pool = groups["All AI"]
    model_groups = [g for g in MODEL_GROUPS if g in groups and len(groups[g])]
    rows: List[Dict[str, Any]] = []
    base = dict(condition=condition, task="proposals", text_branch=text_branch, field="whole")

    def _emit_similarity(kind_label, kind):
        stat = lambda M: simpson_similarity(M, kind=kind)   # noqa: E731
        h_ci = jackknife_ci(X[human_idx], stat)
        # Per-model, 23 vs 23, label permutation on the within-group Simpson difference.
        for g in model_groups:
            g_ci = jackknife_ci(X[groups[g]], stat)
            perm = label_permutation_test(X[human_idx], X[groups[g]], stat, B=n_perm, seed=seed, mode="within_diff")
            rows.append(_metric_row(**base, comparison=f"human_vs_{g.lower()}", facet="simpson_similarity",
                                    metric=kind_label, param="", human_value=h_ci["point"], ai_value=g_ci["point"],
                                    effect_size=(g_ci["point"] / h_ci["point"] if h_ci["point"] else np.nan),
                                    effect_type="ratio", ci_lo=g_ci["lo"], ci_hi=g_ci["hi"],
                                    human_ci_lo=h_ci["lo"], human_ci_hi=h_ci["hi"], inference="permutation",
                                    stat=perm["delta_obs"], p_raw=perm["p_two_sided"], n_human=len(human_idx), n_ai=len(groups[g]),
                                    n_perm_or_boot=n_perm, notes="similarity-sensitive Simpson on kernel eigenvalues; "
                                    "higher = more diverse; equal-n; ci = 95% jackknife"))
        # Pooled Human vs All-AI via the shared equal-n subsample cache (idx_cache holds
        # full-master row indices of the sampled AI proposals, so pass the full matrix).
        vals = subsample_pooled(X, idx_cache, stat)
        ai_mean = float(np.nanmean(vals))
        # two-sided empirical p: how often the equal-n AI draw is at least as extreme as human
        p = float((np.sum(np.abs(vals - ai_mean) >= abs(h_ci["point"] - ai_mean)) + 1) / (len(vals) + 1))
        rows.append(_metric_row(**base, comparison="human_vs_pooled_ai", facet="simpson_similarity",
                                metric=kind_label, param="", human_value=h_ci["point"], ai_value=ai_mean,
                                effect_size=(ai_mean / h_ci["point"] if h_ci["point"] else np.nan), effect_type="ratio",
                                ci_lo=float(np.percentile(vals, 2.5)), ci_hi=float(np.percentile(vals, 97.5)),
                                human_ci_lo=h_ci["lo"], human_ci_hi=h_ci["hi"], inference="same_size_subsample",
                                stat=h_ci["point"] - ai_mean, p_raw=p, n_human=len(human_idx), n_ai=len(human_idx),
                                n_perm_or_boot=len(vals), notes="similarity-sensitive Simpson; AI n=23 subsampled from "
                                "69 (without replacement); higher = more diverse"))

    for kind_label, kind in _SIMPSON_KINDS:
        _emit_similarity(kind_label, kind)

    if region_labels is not None:
        labels = np.asarray(region_labels, dtype=float)   # NaN = outlier/unassigned

        def cat_stat(idx, kind):
            return simpson_categorical(labels[np.asarray(idx, dtype=int)])[kind]

        for kind_label, kind in _SIMPSON_KINDS:
            h_point = cat_stat(human_idx, kind)
            # Per-model permutation on the categorical Simpson (shuffle the human/model labels).
            for g in model_groups:
                g_point = cat_stat(groups[g], kind)
                pooled = np.concatenate([human_idx, groups[g]])
                rng = np.random.default_rng(seed)
                obs = abs(h_point - g_point)
                nh = len(human_idx)
                count = 0
                for _ in range(n_perm):
                    perm = rng.permutation(pooled)
                    d = abs(cat_stat(perm[:nh], kind) - cat_stat(perm[nh:], kind))
                    if d >= obs - 1e-12:
                        count += 1
                p = (count + 1) / (n_perm + 1)
                rows.append(_metric_row(**base, comparison=f"human_vs_{g.lower()}", facet="simpson_categorical",
                                        metric=kind_label, param="literature_region", human_value=h_point, ai_value=g_point,
                                        effect_size=(g_point / h_point if h_point else np.nan), effect_type="ratio",
                                        inference="permutation", stat=obs, p_raw=p, n_human=len(human_idx), n_ai=len(groups[g]),
                                        n_perm_or_boot=n_perm, notes="classical Simpson on the nearest-literature-region label "
                                        "(BERTopic outlier bin dropped); higher = more diverse; equal-n"))
            # Pooled: categorical Simpson over the same equal-n AI subsamples.
            vals = np.asarray([cat_stat(sample, kind) for sample in idx_cache], dtype=float)
            ai_mean = float(np.nanmean(vals))
            p = float((np.sum(np.abs(vals - ai_mean) >= abs(h_point - ai_mean)) + 1) / (len(vals) + 1))
            rows.append(_metric_row(**base, comparison="human_vs_pooled_ai", facet="simpson_categorical",
                                    metric=kind_label, param="literature_region", human_value=h_point, ai_value=ai_mean,
                                    effect_size=(ai_mean / h_point if h_point else np.nan), effect_type="ratio",
                                    ci_lo=float(np.percentile(vals, 2.5)), ci_hi=float(np.percentile(vals, 97.5)),
                                    inference="same_size_subsample", stat=h_point - ai_mean, p_raw=p,
                                    n_human=len(human_idx), n_ai=len(human_idx), n_perm_or_boot=len(vals),
                                    notes="classical Simpson on nearest literature region; AI n=23 subsampled from 69"))
    return pd.DataFrame(rows)


def build_review_simpson_tests(
    review_master: pd.DataFrame,
    review_embeddings: Mapping[str, Any],
    combination_cache: Mapping[str, Mapping[str, Dict[str, Any]]],
    *,
    condition: str,
    text_branch: str,
    field: str = "whole",
    seed: int = 42,
) -> pd.DataFrame:
    """Similarity-sensitive Simpson for review panels, paired within proposal.

    Mirrors `build_review_facet_outputs`: for each target proposal the human panel's
    Simpson is compared with the mean over the exact-n enumerated AI panels of the same
    size, then combined across proposals with a paired Wilcoxon and Cliff's delta
    (AI - Human; negative = AI panels less diverse). Only the embedding (similarity-
    sensitive) Simpson applies to reviews - there is no literature-region label here.
    """
    X = l2_normalize(np.asarray(review_embeddings["embeddings"], dtype=float))
    uid_to_idx = {str(uid): i for i, uid in enumerate(review_master["review_uid"].astype(str))}
    rows: List[Dict[str, Any]] = []
    base = dict(condition=condition, task="reviews", text_branch=text_branch, field=field)

    for comparison in ["all_ai", "claude", "gemini", "gpt"]:
        comp_map = combination_cache.get(comparison, {})
        comparison_name = "human_vs_pooled_ai" if comparison == "all_ai" else f"human_vs_{comparison}"
        for kind_label, kind in _SIMPSON_KINDS:
            h_vals, a_vals, ns = [], [], []
            for _target_uid, info in comp_map.items():
                if not info.get("eligible", False):
                    continue
                human_idx = [uid_to_idx[str(u)] for u in info["human_review_uids"]]
                combos = info["ai_panel_combinations"]
                if len(human_idx) < 2 or not combos:
                    continue
                h_val = simpson_similarity(X[human_idx], kind=kind)
                combo_vals = [simpson_similarity(X[[uid_to_idx[str(u)] for u in combo]], kind=kind) for combo in combos]
                h_vals.append(h_val)
                a_vals.append(float(np.nanmean(combo_vals)))
                ns.append(len(human_idx))
            if not h_vals:
                continue
            h_arr = np.asarray(h_vals, dtype=float)
            a_arr = np.asarray(a_vals, dtype=float)
            test = paired_wilcoxon(h_arr, a_arr)
            delta_lo, delta_hi = paired_delta_bootstrap_ci(h_arr, a_arr, seed=seed)
            delta_ai = -test["cliffs_delta"]
            ci = (-delta_hi if np.isfinite(delta_hi) else np.nan, -delta_lo if np.isfinite(delta_lo) else np.nan)
            rows.append(_metric_row(**base, comparison=comparison_name, facet="simpson_similarity", metric=kind_label,
                                    param="", human_value=float(np.nanmean(h_arr)), ai_value=float(np.nanmean(a_arr)),
                                    effect_size=delta_ai, effect_type="cliffs_delta", ci_lo=ci[0], ci_hi=ci[1],
                                    inference="paired_wilcoxon", stat=test["W"], p_raw=test["p"],
                                    n_human=float(np.nanmean(ns)), n_ai=float(np.nanmean(ns)), n_perm_or_boot=test["n_pairs"],
                                    notes="similarity-sensitive Simpson per panel; paired across proposals; AI = mean over "
                                    "exact-n panels; Cliff's delta (AI - Human), negative = AI panels less diverse"))
    return pd.DataFrame(rows)
'''

_ORIGINAL_SOURCES['proposal_comparison'] = r'''"""
Helpers for pooled proposal comparison notebooks.
"""

from __future__ import annotations

import json
import pickle
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering
from sklearn.decomposition import LatentDirichletAllocation
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from scipy.sparse.csgraph import minimum_spanning_tree
from scipy.stats import chi2_contingency, kruskal

from proposal_generation import find_project_root


PRIMARY_DIVERSITY_METRICS = ['mean_pairwise_distance', 'nearest_neighbor_distance', 'grid_entropy']


@dataclass
class ProposalConditionAnalysis:
    condition: str
    proposal_master: pd.DataFrame
    full_embeddings: Dict[str, Any]
    abstract_embeddings: Dict[str, Any]
    pairwise_full: np.ndarray
    umap2d: np.ndarray
    proposal_to_literature_knn: Dict[str, Any]
    review_scores_summary: pd.DataFrame


def load_pickle(path: Path) -> Any:
    with open(path, 'rb') as handle:
        return pickle.load(handle)


def load_npz(path: Path) -> Dict[str, Any]:
    payload = np.load(path, allow_pickle=True)
    return {key: payload[key] for key in payload.files}


def load_condition_analysis_inputs(project_root: Path, condition: str, text_version: str = 'original') -> ProposalConditionAnalysis:
    """Load all prepared inputs required for one condition analysis run."""
    base_dir = project_root / 'data' / 'prepared' / condition / 'proposals' / text_version
    review_summary_path = project_root / 'data' / 'prepared' / condition / 'reviews' / 'proposal_review_scores_summary.csv'
    proposal_master = pd.read_csv(base_dir / 'proposal_master.csv')
    full_embeddings = load_pickle(base_dir / 'proposal_embeddings_full.pkl')
    abstract_embeddings = load_pickle(base_dir / 'proposal_embeddings_abstract.pkl')
    pairwise_full = np.load(base_dir / 'proposal_pairwise_cosine_full.npy')
    umap2d = np.load(base_dir / 'proposal_umap2d.npy')
    proposal_to_literature_knn = load_npz(base_dir / 'proposal_to_literature_knn.npz')
    review_scores_summary = pd.read_csv(review_summary_path) if review_summary_path.exists() else pd.DataFrame()
    return ProposalConditionAnalysis(
        condition=condition,
        proposal_master=proposal_master,
        full_embeddings=full_embeddings,
        abstract_embeddings=abstract_embeddings,
        pairwise_full=pairwise_full,
        umap2d=umap2d,
        proposal_to_literature_knn=proposal_to_literature_knn,
        review_scores_summary=review_scores_summary,
    )


def get_group_indices(master_df: pd.DataFrame) -> Dict[str, np.ndarray]:
    """Build reusable row-index slices for Human vs pooled AI."""
    human_idx = master_df.index[master_df['source_type'] == 'human'].to_numpy()
    ai_idx = master_df.index[master_df['source_type'] == 'ai'].to_numpy()
    by_model = {}
    for group in sorted(master_df.loc[master_df['source_type'] == 'ai', 'source_group'].dropna().unique().tolist()):
        by_model[group] = master_df.index[master_df['source_group'] == group].to_numpy()
    return {'Human': human_idx, 'All AI': ai_idx, **by_model}


def generate_or_load_bootstrap_samples(
    ai_idx: np.ndarray,
    *,
    output_path: Path,
    n_boot: int = 1000,
    n_subsample: int = 23,
    seed: int = 42,
) -> np.ndarray:
    """Create or load pooled AI bootstrap subsamples of size 23."""
    if output_path.exists():
        cached = np.load(output_path)
        if cached.shape == (n_boot, n_subsample):
            return cached
    rng = np.random.default_rng(seed)
    samples = np.vstack([
        rng.choice(ai_idx, size=n_subsample, replace=False)
        for _ in range(n_boot)
    ])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.save(output_path, samples)
    return samples


def mean_pairwise_distance(D_sub: np.ndarray) -> float:
    arr = np.asarray(D_sub, dtype=float).copy()
    np.fill_diagonal(arr, np.nan)
    return float(np.nanmean(arr))


def nearest_neighbor_distance(D_sub: np.ndarray) -> float:
    arr = np.asarray(D_sub, dtype=float).copy()
    np.fill_diagonal(arr, np.inf)
    return float(np.mean(np.min(arr, axis=1)))


def mst_dispersion(D_sub: np.ndarray) -> float:
    mst = minimum_spanning_tree(np.asarray(D_sub, dtype=float))
    data = mst.data
    if data.size == 0:
        return float('nan')
    return float(np.mean(data))


def chamfer_distance(D: np.ndarray, idx_a: np.ndarray, idx_b: np.ndarray) -> float:
    """Symmetric nearest-neighbor cross-group distance."""
    cross = D[np.ix_(idx_a, idx_b)]
    return float(0.5 * (np.mean(np.min(cross, axis=1)) + np.mean(np.min(cross, axis=0))))


def fixed_coordinate_range(coords: np.ndarray) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    """Return a stable 2D histogram range for comparable grid metrics."""
    arr = np.asarray(coords, dtype=float)
    x_min, x_max = float(np.nanmin(arr[:, 0])), float(np.nanmax(arr[:, 0]))
    y_min, y_max = float(np.nanmin(arr[:, 1])), float(np.nanmax(arr[:, 1]))
    if x_min == x_max:
        x_min -= 0.5
        x_max += 0.5
    if y_min == y_max:
        y_min -= 0.5
        y_max += 0.5
    return ((x_min, x_max), (y_min, y_max))


def grid_entropy(
    coords: np.ndarray,
    idx: np.ndarray,
    bins: int = 8,
    coord_range: Tuple[Tuple[float, float], Tuple[float, float]] | None = None,
) -> float:
    """Discrete occupied-area metric on 2D coordinates.

    Pass a fixed coord_range when comparing groups so each group is binned on
    the same map rather than on its own local bounding box.
    """
    pts = np.asarray(coords[idx], dtype=float)
    if pts.size == 0:
        return float('nan')
    hist_range = coord_range if coord_range is not None else fixed_coordinate_range(pts)
    hist, _, _ = np.histogram2d(pts[:, 0], pts[:, 1], bins=bins, range=hist_range)
    p = hist.ravel()
    p = p[p > 0]
    p = p / p.sum()
    return float(-(p * np.log2(p)).sum())


def per_proposal_diversity_metrics(master_df: pd.DataFrame, D: np.ndarray) -> pd.DataFrame:
    """Compute per-proposal local redundancy metrics used downstream."""
    rows: List[Dict[str, Any]] = []
    group_idx = get_group_indices(master_df)
    for label in ['Human', 'All AI']:
        idx = group_idx[label]
        D_sub = D[np.ix_(idx, idx)].copy()
        np.fill_diagonal(D_sub, np.nan)
        nn_sub = D[np.ix_(idx, idx)].copy()
        np.fill_diagonal(nn_sub, np.inf)
        for local_pos, global_idx in enumerate(idx):
            rows.append(
                {
                    'proposal_uid': master_df.iloc[global_idx]['proposal_uid'],
                    'source_group_binary': label,
                    'mean_pairwise_distance': float(np.nanmean(D_sub[local_pos])),
                    'nearest_neighbor_distance': float(np.min(nn_sub[local_pos])),
                }
            )
    return pd.DataFrame(rows)


def permutation_test_group_metric(
    D: np.ndarray,
    human_idx: np.ndarray,
    ai_idx: np.ndarray,
    *,
    metric_name: str,
    n_perm: int = 10000,
    seed: int = 42,
    coords: np.ndarray | None = None,
    coord_range: Tuple[Tuple[float, float], Tuple[float, float]] | None = None,
) -> Dict[str, Any]:
    """Permutation-primary inference for pooled Human vs All-AI matrix-derived metrics."""
    metric_fns = {
        'mean_pairwise_distance': lambda idx: mean_pairwise_distance(D[np.ix_(idx, idx)]),
        'nearest_neighbor_distance': lambda idx: nearest_neighbor_distance(D[np.ix_(idx, idx)]),
        'mst_dispersion': lambda idx: mst_dispersion(D[np.ix_(idx, idx)]),
        'grid_entropy': lambda idx: grid_entropy(coords, idx, coord_range=coord_range) if coords is not None else np.nan,
    }
    if metric_name not in metric_fns:
        raise ValueError(f'Unsupported metric_name: {metric_name}')
    metric_fn = metric_fns[metric_name]
    observed = float(metric_fn(human_idx) - metric_fn(ai_idx))
    combined = np.concatenate([human_idx, ai_idx])
    n_h = len(human_idx)
    rng = np.random.default_rng(seed)
    null = np.empty(n_perm, dtype=float)
    for i in range(n_perm):
        perm = rng.permutation(combined)
        null[i] = metric_fn(perm[:n_h]) - metric_fn(perm[n_h:])
    p_value = float((np.sum(np.abs(null) >= abs(observed)) + 1) / (n_perm + 1))
    return {
        'metric': metric_name,
        'observed_difference_human_minus_ai': observed,
        'permutation_p_value': p_value,
        'n_perm': n_perm,
    }


def pooled_bootstrap_metric_distribution(
    D: np.ndarray,
    human_idx: np.ndarray,
    boot_ai_idx_samples: np.ndarray,
    *,
    metric_name: str,
    coords: np.ndarray | None = None,
    coord_range: Tuple[Tuple[float, float], Tuple[float, float]] | None = None,
) -> pd.DataFrame:
    """Compute matched-size bootstrap distributions for Human vs pooled AI."""
    metric_fns = {
        'mean_pairwise_distance': lambda idx: mean_pairwise_distance(D[np.ix_(idx, idx)]),
        'nearest_neighbor_distance': lambda idx: nearest_neighbor_distance(D[np.ix_(idx, idx)]),
        'mst_dispersion': lambda idx: mst_dispersion(D[np.ix_(idx, idx)]),
        'grid_entropy': lambda idx: grid_entropy(coords, idx, coord_range=coord_range) if coords is not None else np.nan,
    }
    metric_fn = metric_fns[metric_name]
    human_value = float(metric_fn(human_idx))
    rows = []
    for i, sample in enumerate(boot_ai_idx_samples):
        rows.append(
            {
                'sample_index': i,
                'human_value': human_value,
                'ai_value': float(metric_fn(sample)),
                'metric': metric_name,
            }
        )
    return pd.DataFrame(rows)


def compare_human_vs_group_metrics(
    D: np.ndarray,
    human_idx: np.ndarray,
    comparison_idx: np.ndarray,
    *,
    coords: np.ndarray | None = None,
    coord_range: Tuple[Tuple[float, float], Tuple[float, float]] | None = None,
    metric_names: List[str] | None = None,
    n_perm: int = 10000,
    seed: int = 42,
) -> pd.DataFrame:
    """Run the standard matrix-derived metric comparison for one Human-vs-group contrast."""
    metric_names = metric_names or (PRIMARY_DIVERSITY_METRICS + ['mst_dispersion'])
    rows = []
    for metric_name in metric_names:
        perm = permutation_test_group_metric(
            D,
            human_idx,
            comparison_idx,
            metric_name=metric_name,
            n_perm=n_perm,
            seed=seed,
            coords=coords,
            coord_range=coord_range,
        )
        rows.append(
            {
                'metric': metric_name,
                'effect_human_minus_group': perm['observed_difference_human_minus_ai'],
                'permutation_p_value': perm['permutation_p_value'],
                'inference_primary': 'permutation',
            }
        )
    return pd.DataFrame(rows)


def build_proposal_metrics_master(
    analysis: ProposalConditionAnalysis,
    lit_self_knn_mean10: np.ndarray | None = None,
) -> pd.DataFrame:
    """Build one proposal-level master table used by summary exports."""
    master = analysis.proposal_master.copy()
    D = np.asarray(analysis.pairwise_full, dtype=float)
    per_prop = per_proposal_diversity_metrics(master, D)
    master = master.merge(per_prop, on='proposal_uid', how='left', validate='one_to_one')

    knn = analysis.proposal_to_literature_knn
    neighbor_distance = np.asarray(knn['neighbor_distance'], dtype=float)
    master['literature_element_novelty_k1'] = neighbor_distance[:, 0]
    k10 = min(10, neighbor_distance.shape[1])
    master['literature_mean_knn_novelty_k10'] = neighbor_distance[:, :k10].mean(axis=1)
    if lit_self_knn_mean10 is not None:
        master['literature_local_density_normalized_novelty'] = (
            master['literature_mean_knn_novelty_k10'].to_numpy() - np.mean(lit_self_knn_mean10)
        ) / np.std(lit_self_knn_mean10)
    else:
        master['literature_local_density_normalized_novelty'] = np.nan
    if not analysis.review_scores_summary.empty:
        master = master.merge(
            analysis.review_scores_summary,
            left_on='proposal_uid',
            right_on='target_proposal_uid',
            how='left',
        )
    return master


def compute_literature_self_knn_cache(
    literature_embeddings_path: Path,
    *,
    output_path: Path,
    k: int = 50,
) -> np.ndarray:
    """Compute or load literature self-kNN distances for local-density normalization."""
    if output_path.exists():
        return np.load(output_path)
    payload = load_pickle(literature_embeddings_path)
    X = np.asarray(payload['embeddings'], dtype=np.float32)
    nn = NearestNeighbors(n_neighbors=k + 1, metric='cosine')
    nn.fit(X)
    distances, _ = nn.kneighbors(X)
    distances = distances[:, 1:]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.save(output_path, distances)
    return distances


def simple_style_features(texts: pd.Series) -> pd.DataFrame:
    """Build lightweight stylistic feature vectors."""
    rows = []
    for text in texts.fillna('').astype(str):
        words = re.findall(r'\b\w+\b', text)
        sentences = [s for s in re.split(r'[.!?]+', text) if s.strip()]
        unique_words = set(w.lower() for w in words)
        rows.append(
            {
                'char_len': len(text),
                'word_count': len(words),
                'sentence_count': max(len(sentences), 1),
                'avg_sentence_len': len(words) / max(len(sentences), 1),
                'type_token_ratio': len(unique_words) / max(len(words), 1),
                'comma_rate': text.count(',') / max(len(words), 1),
                'digit_rate': sum(ch.isdigit() for ch in text) / max(len(text), 1),
                'uppercase_rate': sum(ch.isupper() for ch in text) / max(len(text), 1),
            }
        )
    return pd.DataFrame(rows)


def style_classifier_permutation(
    X: pd.DataFrame,
    y: np.ndarray,
    *,
    n_perm: int = 1000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Train a style-only classifier and estimate a permutation p-value."""
    clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000))
    class_counts = np.bincount(np.asarray(y, dtype=int))
    min_class = int(class_counts.min()) if class_counts.size else 2
    n_splits = max(2, min(5, min_class))
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    pred = cross_val_predict(clf, X, y, cv=cv, method='predict_proba')[:, 1]
    observed_auc = float(roc_auc_score(y, pred))
    rng = np.random.default_rng(seed)
    null = np.empty(n_perm, dtype=float)
    for i in range(n_perm):
        y_perm = rng.permutation(y)
        pred_perm = cross_val_predict(clf, X, y_perm, cv=cv, method='predict_proba')[:, 1]
        null[i] = roc_auc_score(y_perm, pred_perm)
    p_value = float((np.sum(null >= observed_auc) + 1) / (n_perm + 1))
    return {'observed_auc': observed_auc, 'permutation_p_value': p_value, 'n_perm': n_perm}


def run_simple_topic_analysis(master_df: pd.DataFrame, *, n_topics: int = 5, seed: int = 42) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Run a lightweight LDA topic-distribution comparison on abstract texts."""
    text_col = 'abstract_text'
    texts = master_df[text_col].fillna('').astype(str).tolist()
    vectorizer = CountVectorizer(stop_words='english', min_df=2)
    X = vectorizer.fit_transform(texts)
    n_topics = max(2, min(n_topics, max(2, X.shape[0] - 1)))
    lda = LatentDirichletAllocation(n_components=n_topics, random_state=seed)
    topic_probs = lda.fit_transform(X)
    topic_label = topic_probs.argmax(axis=1)
    topic_df = master_df[['proposal_uid', 'source_type', 'source_group']].copy()
    topic_df['lda_topic'] = topic_label
    contingency = pd.crosstab(topic_df['source_type'], topic_df['lda_topic'])
    chi2, p_value, dof, _ = chi2_contingency(contingency)
    summary = {'chi2': float(chi2), 'p_value': float(p_value), 'dof': int(dof), 'n_topics': int(n_topics)}
    return topic_df, summary


def run_simple_cluster_analysis(embeddings: np.ndarray, master_df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Run a lightweight embedding-based cluster segregation analysis."""
    clusterer = AgglomerativeClustering(n_clusters=2, metric='euclidean', linkage='ward')
    labels = clusterer.fit_predict(np.asarray(embeddings, dtype=float))
    cluster_df = master_df[['proposal_uid', 'source_type', 'source_group']].copy()
    cluster_df['cluster_label'] = labels
    contingency = pd.crosstab(cluster_df['source_type'], cluster_df['cluster_label'])
    chi2, p_value, dof, _ = chi2_contingency(contingency)
    return cluster_df, {'chi2': float(chi2), 'p_value': float(p_value), 'dof': int(dof), 'n_clusters': 2}


def cross_condition_summary_table(rows: List[Dict[str, Any]]) -> pd.DataFrame:
    return pd.DataFrame(rows)


__all__ = [
    'PRIMARY_DIVERSITY_METRICS',
    'ProposalConditionAnalysis',
    'build_proposal_metrics_master',
    'chamfer_distance',
    'compute_literature_self_knn_cache',
    'cross_condition_summary_table',
    'generate_or_load_bootstrap_samples',
    'get_group_indices',
    'grid_entropy',
    'load_condition_analysis_inputs',
    'mean_pairwise_distance',
    'mst_dispersion',
    'nearest_neighbor_distance',
    'per_proposal_diversity_metrics',
    'permutation_test_group_metric',
    'pooled_bootstrap_metric_distribution',
    'run_simple_cluster_analysis',
    'run_simple_topic_analysis',
    'simple_style_features',
    'style_classifier_permutation',
]
'''


def _load_original(name):
    mod = types.ModuleType(name)
    mod.__file__ = f"<{name}.py, embedded>"
    sys.modules[name] = mod
    exec(compile(_ORIGINAL_SOURCES[name], mod.__file__, "exec"), mod.__dict__)
    return mod


dfac = _load_original("diversity_facets")
dinf = _load_original("diversity_inference")
pc = _load_original("proposal_comparison")
# ==================================================================================================

print("Stand-ins used:", stand_ins or "none")

# ---------------------------------------------------------------- NOVO data
def load_emb(path):
    obj = pickle.load(open(path, "rb"))
    if isinstance(obj, dict):
        return next(v for v in obj.values() if isinstance(v, np.ndarray) and v.ndim == 2)
    return np.asarray(obj)


hdf = pd.read_parquet(BASE_DIR / "data" / "bioscience_proposals.parquet")
adf = pd.read_parquet(BASE_DIR / "data" / "ai_proposals_parsed.parquet")
H, A = load_emb(E / "bioscience_proposal_embeddings.pkl"), load_emb(E / "ai_proposal_embeddings.pkl")
Hxy, Axy = np.load(E / "bioscience_proposal_umap2d.npy"), np.load(E / "ai_proposal_umap2d.npy")

MAP = {"independent": "Claude", "sequential": "Gemini", "persona": "GPT"}       # original slot names
BACK = {"Claude": "AI independent", "Gemini": "AI sequential", "GPT": "AI persona", "All AI": "AI pooled"}
id_col = next((c for c in ["proposal_uid", "proposal_id", "uid", "record_id", "id"] if c in hdf.columns), None)
fund_col = next((c for c in hdf.columns if c.lower() in ("funded", "is_funded", "is_funded_human", "granted")), None)

sizes = {"Human": len(hdf), **{c: int((adf.condition == c).sum()) for c in MAP}}
n = args.n or min(sizes.values())
rng = np.random.default_rng(args.seed)
pick = {"Human": rng.choice(len(hdf), n, replace=False)}
for c in MAP:
    pick[c] = rng.choice(np.where(adf.condition.to_numpy() == c)[0], n, replace=False)
print("Full sizes:", sizes, f"-> each group subsampled to n = {n} (seed {args.seed})")

rows = [{"proposal_uid": str(hdf[id_col].iloc[i]) if id_col else f"human_{i}", "source_type": "human",
         "source_group": "Human", "abstract_text": f"{hdf.project_title.iloc[i]} {hdf.proposal_brief.iloc[i]}",
         "call_id": str(hdf.call_id.iloc[i]),
         "is_funded_human": bool(str(hdf[fund_col].iloc[i]).lower() in ("true", "1", "yes", "funded")) if fund_col else np.nan,
         "_src": "H", "_row": i} for i in pick["Human"]]
for c, slot in MAP.items():
    rows += [{"proposal_uid": adf.record_id.iloc[i], "source_type": "ai", "source_group": slot,
              "abstract_text": f"{adf.title.iloc[i]} {adf.abstract.iloc[i]}", "call_id": str(adf.call_id.iloc[i]),
              "is_funded_human": np.nan, "_src": "A", "_row": i} for i in pick[c]]
master = pd.DataFrame(rows).reset_index(drop=True)
master["full_text"] = master["abstract_text"]          # lexical control runs on title + abstract
X = np.vstack([H[r] if s == "H" else A[r] for s, r in zip(master._src, master._row)]).astype(float)
X = X / np.linalg.norm(X, axis=1, keepdims=True)       # unit length, as in the paper (L2-normalised embeddings)
XY = np.vstack([Hxy[r] if s == "H" else Axy[r] for s, r in zip(master._src, master._row)])
Xn = dfac.l2_normalize(X)
D = dfac.cosine_dist(Xn)
np.fill_diagonal(D, 0.0)
master[["proposal_uid", "source_group", "call_id", "_src", "_row"]].replace({"source_group": BACK}) \
    .to_csv(OUT / "subsample_used.csv", index=False)

# literature: nearest papers for each proposal + literature self-kNN (for density-normalised novelty)
L = dfac.l2_normalize(load_emb(E / "bioscience_literature_embeddings.pkl")).astype(np.float32)
topics = pd.read_csv(E / "bioscience_lit_bertopic_assignments.csv")


def knn(Q, k):
    idx, dist = [], []
    for b in range(0, len(Q), 1024):
        s = Q[b:b + 1024].astype(np.float32) @ L.T
        part = np.argpartition(-s, k, axis=1)[:, :k]
        ss = np.take_along_axis(s, part, 1)
        o = np.argsort(-ss, 1)
        idx.append(np.take_along_axis(part, o, 1)); dist.append(1 - np.take_along_axis(ss, o, 1))
    return np.vstack(idx), np.vstack(dist)


nb_idx, nb_dist = knn(Xn, 10)
self_cache = OUT / "lit_self_knn10.npy"
if self_cache.exists():
    lit_self = np.load(self_cache)
else:
    _, ld = knn(L, 11)
    lit_self = ld[:, 1:11]
    np.save(self_cache, lit_self)
region = topics["bertopic_topic"].to_numpy()[nb_idx[:, 0]].astype(float)
region[region == -1] = np.nan
print("Literature neighbours done")


@dataclass
class Analysis:
    condition: str
    proposal_master: pd.DataFrame
    full_embeddings: Dict[str, Any]
    abstract_embeddings: Dict[str, Any]
    pairwise_full: np.ndarray
    umap2d: np.ndarray
    proposal_to_literature_knn: Dict[str, Any]
    review_scores_summary: pd.DataFrame


an = Analysis("novo", master, {"embeddings": X}, {"embeddings": X}, D, XY,
              {"neighbor_idx": nb_idx, "neighbor_distance": nb_dist}, pd.DataFrame())
gidx = pc.get_group_indices(master)
boot = pc.generate_or_load_bootstrap_samples(gidx["All AI"], output_path=OUT / f"boot_ai_n{n}_seed{args.seed}.npy",
                                             n_boot=args.n_boot, n_subsample=n, seed=args.seed)


RENAMES = [("human_vs_claude", "human_vs_ai_independent"), ("human_vs_gemini", "human_vs_ai_sequential"),
           ("human_vs_gpt", "human_vs_ai_persona"), ("human_vs_pooled_ai", "human_vs_ai_pooled"),
           ("claude<gemini<gpt<human", "independent<sequential<persona<human"),
           ("claude>gemini>gpt", "independent>sequential>persona"),
           ("AI n=23 subsampled from 69", "AI n={n} subsampled from {n3}"),
           ("to n=23", "to n={n}"), ("n = 23", "n = {n}"), ("n=23", "n={n}")]


def rename(df):
    """Original group names -> NOVO names in every text column (NaN left as NaN)."""
    if df is None or len(df) == 0:
        return df
    df = df.copy()
    for col in df.columns:
        c = df[col]
        if not (c.dtype == object or pd.api.types.is_string_dtype(c)):
            continue
        txt = c.astype(str)
        for old, new in RENAMES:
            txt = txt.str.replace(old, new.format(n=n, n3=3 * n), regex=False)
        if col in ("group", "source_group", "source_group_binary"):
            txt = txt.replace(BACK)
        df[col] = txt.where(c.notna(), c)
    return df


# ---------------------------------------------------------------- 1. facet battery (diversity_inference)
print(f"\n[1/5] facet battery (n_perm={args.n_perm}; this is the long step)", flush=True)
tests, grad, curves, nulls = dinf.build_proposal_facet_outputs(
    an, text_branch="title_abstract", bootstrap_ai_idx_samples=boot,
    n_perm=args.n_perm, n_boot=args.n_boot, seed=args.seed)
tests["is_primary"] = False
# The paper's five pre-registered primaries: one headline metric per facet + whole-cloud displacement
PRIMARY = {("spread", "mean_pairwise", ""), ("richness", "vendi", "q=1"),
           ("evenness", "ripley_excess", "r=pooled_q01_q50"), ("coverage", "coverage_geometric", "k=3"),
           ("displacement", "mmd2", "")}
for i, r in tests.iterrows():
    tests.at[i, "is_primary"] = (r.facet, r.metric, str(r.param) if pd.notna(r.param) else "") in PRIMARY
tests = dinf.apply_family_fdr(tests)

# ---------------------------------------------------------------- 2. Simpson (similarity + categorical region)
print("[2/5] Simpson tests", flush=True)
simpson = dinf.build_proposal_simpson_tests(X, master, boot, condition="novo", text_branch="title_abstract",
                                            region_labels=region, n_perm=args.n_perm, seed=args.seed)

# ---------------------------------------------------------------- 3. interleaving
print("[3/5] interleaving", flush=True)
inter = []
for g in ["Claude", "Gemini", "GPT"]:
    s = dinf.interleaving_summary(*dinf.interleaving_distances(X[gidx["Human"]], X[gidx[g]]))
    inter.append({"group": BACK[g], **s})
pool = [dinf.interleaving_summary(*dinf.interleaving_distances(X[gidx["Human"]], X[b])) for b in boot[:200]]
inter.append({"group": "AI pooled", **pd.DataFrame(pool).mean().to_dict()})
inter = pd.DataFrame(inter)

# ---------------------------------------------------------------- 4. proposal_comparison metrics
print("[4/5] proposal_comparison metrics", flush=True)
crange = pc.fixed_coordinate_range(XY)
comp = []
for g in ["Claude", "Gemini", "GPT"]:
    t = pc.compare_human_vs_group_metrics(D, gidx["Human"], gidx[g], coords=XY, coord_range=crange,
                                          n_perm=args.n_perm, seed=args.seed)
    t.insert(0, "group", BACK[g])
    t["chamfer_distance"] = pc.chamfer_distance(D, gidx["Human"], gidx[g])
    comp.append(t)
comp = pd.concat(comp, ignore_index=True)
pooled_boot = pd.concat([pc.pooled_bootstrap_metric_distribution(D, gidx["Human"], boot, metric_name=m, coords=XY,
                                                                  coord_range=crange)
                         for m in pc.PRIMARY_DIVERSITY_METRICS + ["mst_dispersion"]], ignore_index=True)
pooled_summary = pooled_boot.groupby("metric").agg(human_value=("human_value", "first"), ai_mean=("ai_value", "mean"),
                                                    ai_lo=("ai_value", lambda v: v.quantile(.025)),
                                                    ai_hi=("ai_value", lambda v: v.quantile(.975))).reset_index()
prop_master = pc.build_proposal_metrics_master(an, lit_self_knn_mean10=lit_self.mean(1))

# ---------------------------------------------------------------- 5. style / topic / cluster
print("[5/5] style classifier, LDA, clustering", flush=True)
style_feats = pc.simple_style_features(master["abstract_text"])
other = {}
for g in ["Claude", "Gemini", "GPT", "All AI"]:
    rows_g = np.concatenate([gidx["Human"], gidx[g] if g != "All AI" else boot[0]])
    y = (master.loc[rows_g, "source_type"] == "ai").astype(int).to_numpy()
    other[f"style_auc_{BACK[g]}"] = pc.style_classifier_permutation(style_feats.loc[rows_g].reset_index(drop=True), y,
                                                                    n_perm=args.n_perm, seed=args.seed)
topic_df, topic_sum = pc.run_simple_topic_analysis(master, n_topics=5, seed=args.seed)
cluster_df, cluster_sum = pc.run_simple_cluster_analysis(X, master)
other["lda_topic_chi2"] = topic_sum
other["cluster_segregation_chi2"] = cluster_sum
other["lda_topic_share_by_group"] = pd.crosstab(rename(topic_df).source_group, topic_df.lda_topic,
                                                normalize="index").round(3).to_dict()
other["cluster_share_by_group"] = pd.crosstab(rename(cluster_df).source_group, cluster_df.cluster_label,
                                              normalize="index").round(3).to_dict()
other["settings"] = {"n_per_group": n, "full_sizes": sizes, "n_perm": args.n_perm, "n_boot": args.n_boot,
                     "seed": args.seed, "primary_metrics": [list(p) for p in PRIMARY], "stand_ins": stand_ins,
                     "group_mapping": {v: k for k, v in MAP.items()}}

# ---------------------------------------------------------------- write
outs = {"facet_diversity_tests.csv": rename(tests), "facet_diversity_gradient.csv": rename(grad),
        "facet_diversity_curves.csv": rename(curves), "facet_nulls.csv": rename(nulls),
        "simpson_tests.csv": rename(simpson), "interleaving.csv": inter,
        "comparison_permutation.csv": comp, "pooled_bootstrap_summary.csv": pooled_summary,
        "proposal_metrics_master.csv": rename(prop_master.drop(columns=["_src", "_row", "abstract_text", "full_text"],
                                                               errors="ignore"))}
for name, df in outs.items():
    df.to_csv(OUT / name, index=False)
json.dump(other, open(OUT / "style_topic_cluster.json", "w"), indent=2, default=str)

pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 40)
t = outs["facet_diversity_tests.csv"]
show = t[t.facet.isin(["spread", "richness", "evenness", "dimensionality", "coverage", "displacement", "lexical_control"])]
print("\nFACET TESTS (human_value vs ai_value; p_raw permutation; p_fdr BH over secondaries)")
print(show[["comparison", "facet", "metric", "param", "human_value", "ai_value", "effect_size", "p_raw", "p_fdr"]]
      .round(4).to_string(index=False))
print("\nGRADIENT (predicted independent < sequential < persona < human)")
print(outs["facet_diversity_gradient.csv"][["facet", "metric", "order", "JT", "p_raw", "p_fdr", "direction_ok"]].round(4).to_string(index=False))
print("\nSIMPSON"); print(outs["simpson_tests.csv"][["comparison", "facet", "metric", "human_value", "ai_value", "p_raw"]].round(4).to_string(index=False))
print("\nINTERLEAVING"); print(inter.round(3).to_string(index=False))
print("\nPROPOSAL_COMPARISON PERMUTATION"); print(comp.round(4).to_string(index=False))
print("\nSTYLE / TOPIC / CLUSTER"); print(json.dumps({k: v for k, v in other.items() if "share" not in k}, indent=1, default=str))
print(f"\nAll outputs in {OUT}")
