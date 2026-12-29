"""
"Knowledge extent" figure: human vs AI proposals, in the style of the knowledge-extent plot
(centroid c = mean of a group's points; KE = max distance from c to any point in the group).

Figures (overview/figures/):
  fig_knowledge_extent.(png|pdf)              human vs all AI, on the literature map
  fig_knowledge_extent_by_condition.(png|pdf) human vs each AI condition (3 panels)

The circles are drawn on the 2D map for illustration. The real comparison is computed in the full
768-d space and printed (and saved to figures/knowledge_extent.csv). Because the maximum grows with
sample size, AI groups are randomly subsampled to the human group's size (or to the smallest group)
1,000 times, so groups are compared at equal n.

Labelled points: the farthest points from each centroid, named by the literature topic they sit in
(no proposal titles are shown).

Place in NOVO/embeddings/overview/ and run with the embeddings environment (CPU, about a minute).
"""
from pathlib import Path
import pickle
import re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.patches import Circle

BASE_DIR = Path(__file__).resolve().parent.parent
E = BASE_DIR / "data" / "embeddings"
FIG_DIR = Path(__file__).resolve().parent / "figures"
FIG_DIR.mkdir(exist_ok=True)
N_BOOT = 1000
N_LABEL = 2          # farthest points labelled per group
SHOW_LIT = True      # faint literature background
TOPIC_NAMES = {}     # optional: {topic_id: "Your name"}
rng = np.random.default_rng(0)

INK, INK_2 = "#191919", "#666666"
LIT_GREY = "#d4d4d4"
BLUE, ORANGE = "#DC143C", "#4A90E2"          # paper palette (plotting.py): Human crimson, AI blue
CENTROID = "#ffd84d"
plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 10, "text.color": INK,
    "axes.titlesize": 11, "axes.titleweight": "normal", "axes.titlecolor": INK, "axes.titlelocation": "left",
    "figure.facecolor": "white", "savefig.facecolor": "white",
    "legend.frameon": False, "legend.labelcolor": INK_2,
})
HALO = [pe.withStroke(linewidth=3, foreground="white")]


def load_emb(path):
    """Embeddings scaled to unit length, so distances are comparable across files."""
    obj = pickle.load(open(path, "rb"))
    X = next(v for v in obj.values() if isinstance(v, np.ndarray) and v.ndim == 2) if isinstance(obj, dict) else np.asarray(obj)
    X = np.asarray(X, dtype=float)
    return X / np.linalg.norm(X, axis=1, keepdims=True)


def clean_label(raw, tid):
    if tid in TOPIC_NAMES:
        return TOPIC_NAMES[tid]
    words = re.sub(r"^-?\d+_", "", str(raw)).split("_")
    seen, out = set(), []
    for w in words:
        k = w.lower().rstrip("s")
        if k not in seen:
            seen.add(k); out.append(w)
    return ", ".join(out[:2])


# ---- data --------------------------------------------------------------
lit_xy = np.load(E / "bioscience_lit_umap2d.npy")
topics = pd.read_csv(E / "bioscience_lit_bertopic_assignments.csv")
hum, hum_xy = load_emb(E / "bioscience_proposal_embeddings.pkl"), np.load(E / "bioscience_proposal_umap2d.npy")
ai, ai_xy = load_emb(E / "ai_proposal_embeddings.pkl"), np.load(E / "ai_proposal_umap2d.npy")
adf = pd.read_parquet(BASE_DIR / "data" / "ai_proposals_parsed.parquet")
cond = adf["condition"].values
topic_name = {t: clean_label(l, t) for t, l in topics.groupby("bertopic_topic")["display_label"].first().items()}
lit_topic = topics["bertopic_topic"].values


def topic_at(pt, k=15):
    """Literature topic most common among the k nearest papers on the map."""
    nn = np.argpartition(((lit_xy - pt) ** 2).sum(1), k)[:k]
    return topic_name[np.bincount(lit_topic[nn]).argmax()]


# ---- full-space knowledge extent (equal-n subsampling) --------------------
def ke_stats(X, n):
    maxes, means = [], []
    for _ in range(N_BOOT if n < len(X) else 1):
        S = X[rng.choice(len(X), n, replace=False)] if n < len(X) else X
        d = np.linalg.norm(S - S.mean(0), axis=1)
        maxes.append(d.max()); means.append(d.mean())
    maxes, means = np.array(maxes), np.array(means)
    return dict(n_used=n, KE_max=maxes.mean(), KE_lo=np.percentile(maxes, 2.5), KE_hi=np.percentile(maxes, 97.5),
                mean_dist=means.mean(), mean_lo=np.percentile(means, 2.5), mean_hi=np.percentile(means, 97.5))


groups = {"Human": hum, "AI (all)": ai, **{f"AI {c}": ai[cond == c] for c in ["independent", "sequential", "persona"]}}
n_min = min(len(v) for v in groups.values())
rows = []
for name, X in groups.items():
    full = ke_stats(X, len(X))
    eq = ke_stats(X, n_min)
    rows.append({"group": name, "n": len(X),
                 "KE_all": full["KE_max"], "mean_dist_all": full["mean_dist"],
                 f"KE_at_n{n_min}": eq["KE_max"], "KE_lo": eq["KE_lo"], "KE_hi": eq["KE_hi"],
                 f"mean_dist_at_n{n_min}": eq["mean_dist"], "mean_lo": eq["mean_lo"], "mean_hi": eq["mean_hi"]})
res = pd.DataFrame(rows)
res.to_csv(FIG_DIR / "knowledge_extent.csv", index=False)
pd.set_option("display.width", 200)
print(f"Knowledge extent in the full 768-d space (Euclidean).\n"
      f"  KE = max distance to the group centroid; mean_dist = average distance (robust to single outliers).\n"
      f"  *_all use every proposal; *_at_n{n_min} subsample every group to the smallest group's size "
      f"{N_BOOT} times (fair comparison), with 95% intervals.\n")
print(res.round(3).to_string(index=False))


# ---- drawing -----------------------------------------------------------------
def draw(ax, groups2d, lims=None):
    """groups2d: list of (label, xy, colour). Returns limits used."""
    circles = []
    for label, xy, col in groups2d:
        c = xy.mean(0)
        r = np.linalg.norm(xy - c, axis=1).max()
        circles.append((label, xy, col, c, r))
    if lims is None:
        cc = np.mean([c for *_, c, _ in circles], axis=0)
        half = max(r for *_, r in circles) * 1.08 + np.linalg.norm(circles[0][3] - circles[-1][3])
        lims = ((cc[0] - half, cc[0] + half), (cc[1] - half, cc[1] + half))
    if SHOW_LIT:
        ax.scatter(lit_xy[:, 0], lit_xy[:, 1], s=0.8, c=LIT_GREY, alpha=0.5, linewidths=0, rasterized=True, zorder=1)
    for z, (label, xy, col, c, r) in enumerate(circles):
        ax.scatter(xy[:, 0], xy[:, 1], s=14, facecolors="none", edgecolors=col, linewidths=0.6,
                   alpha=0.55, zorder=3 + z, rasterized=True, label=f"{label} (n = {len(xy):,})")
        ax.add_patch(Circle(c, r, fill=False, ec=col, lw=1.8, zorder=6))
    for z, (label, xy, col, c, r) in enumerate(circles):
        far = np.argsort(-np.linalg.norm(xy - c, axis=1))
        used = []
        for i in far:
            if len(used) == N_LABEL:
                break
            if any(np.linalg.norm(xy[i] - xy[j]) < r * 0.35 for j in used):
                continue
            used.append(i)
            ax.scatter(*xy[i], s=55, c=col, edgecolors="white", linewidths=0.8, zorder=9)
            ax.annotate(topic_at(xy[i]), xy[i], xytext=(0, -11), textcoords="offset points", ha="center",
                        va="top", fontsize=8.5, color=INK, path_effects=HALO, zorder=10)
        # radius arrow
        ang = np.deg2rad(-8 + 35 * z)
        tip = c + r * np.array([np.cos(ang), np.sin(ang)])
        ax.annotate("", tip, c, arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.1), zorder=8)
    for label, xy, col, c, r in circles:
        ax.scatter(*c, s=140, c=CENTROID, edgecolors=INK, linewidths=2.2, zorder=11)
    ax.set_xlim(lims[0]); ax.set_ylim(lims[1]); ax.set_aspect("equal"); ax.axis("off")
    return lims


# Figure 1: human vs all AI
fig, ax = plt.subplots(figsize=(8, 8.4))
lims = draw(ax, [("Human proposals", hum_xy, BLUE), ("AI proposals", ai_xy, ORANGE)])
h = ax.get_legend_handles_labels()
ax.legend(*h, loc="upper right", fontsize=9.5, markerscale=1.6, handletextpad=0.3)
ax.set_title("Knowledge extent of human and AI-generated proposals")
fig.text(0.125, 0.05, "Yellow: group centroids. Circles: distance from centroid to the farthest proposal "
         "(on the 2D map; see table for the full-space values).\nFilled points: the farthest proposals, "
         "named by the literature topic around them. Light grey: literature.", color=INK_2, fontsize=8.5)
save_name = "fig_knowledge_extent"
for ext in ("png", "pdf"):
    fig.savefig(FIG_DIR / f"{save_name}.{ext}", dpi=300, bbox_inches="tight")
plt.close(fig)
print(f"\nSaved → {save_name}.png / .pdf")

# Figure 2: human vs each AI condition, same limits
fig, axes = plt.subplots(1, 3, figsize=(18, 6.6))
for ax, c in zip(axes, ["independent", "sequential", "persona"]):
    draw(ax, [("Human", hum_xy, BLUE), (f"AI {c}", ai_xy[cond == c], ORANGE)], lims)
    ax.legend(loc="upper right", fontsize=9, markerscale=1.5, handletextpad=0.3)
    ax.set_title(f"Human vs AI {c}")
fig.suptitle("Knowledge extent by AI generation condition", x=0.01, ha="left", fontsize=13,
             fontweight="normal", color=INK)
fig.tight_layout(rect=(0, 0, 1, 0.95))
for ext in ("png", "pdf"):
    fig.savefig(FIG_DIR / f"fig_knowledge_extent_by_condition.{ext}", dpi=300, bbox_inches="tight")
plt.close(fig)
print("Saved → fig_knowledge_extent_by_condition.png / .pdf")
