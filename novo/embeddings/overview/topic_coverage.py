"""
How many literature topic regions do human proposals and each AI condition cover?

Each proposal is assigned to the literature topic of its most similar paper (as in figure3_regions.py)
(cosine, full 768-d SPECTER2 space; the 2D map is not used).

Measures, per group:
  - effective regions = inverse Simpson index over the 12 topics (1 = everything in one topic,
    12 = spread perfectly evenly). Rewards spread, not just touching a topic once.
  - topics touched = number of topics with at least one proposal.

Groups differ in size (sequential is smallest), and both measures depend on n, so every group, human
included, is randomly subsampled to the smallest group's size 1,000 times. The AI-minus-human difference
is computed on paired draws, with a 95% interval and the share of draws where AI >= human.

Writes to overview/figures/:
  fig_topic_coverage.(png|pdf)   A: effective regions per group   B: share of proposals in each topic
  topic_coverage.csv, topic_shares.csv

Place in NOVO/embeddings/overview/ and run with the embeddings environment (CPU, a few minutes).
"""
from pathlib import Path
import pickle
import re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

BASE_DIR = Path(__file__).resolve().parent.parent
E = BASE_DIR / "data" / "embeddings"
FIG_DIR = Path(__file__).resolve().parent / "figures"
FIG_DIR.mkdir(exist_ok=True)
K, N_BOOT = 1, 1000          # K=1: nearest-paper topic, as in figure3_regions.py
TOPIC_NAMES = {}   # optional: {topic_id: "Your name"}
rng = np.random.default_rng(0)

INK, INK_2, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE = "#DC143C", "#4A90E2"          # paper palette (plotting.py): Human crimson, AI blue
plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 10, "text.color": INK,
    "axes.titlesize": 11, "axes.titleweight": "normal", "axes.titlecolor": INK, "axes.titlelocation": "left",
    "axes.edgecolor": "#bbbbbb", "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2,
    "figure.facecolor": "white", "savefig.facecolor": "white", "legend.frameon": False,
})


def load_emb(path):
    obj = pickle.load(open(path, "rb"))
    if isinstance(obj, dict):
        return next(v for v in obj.values() if isinstance(v, np.ndarray) and v.ndim == 2)
    return np.asarray(obj)


def unit(x):
    return (x / np.linalg.norm(x, axis=1, keepdims=True)).astype(np.float32)


def clean_label(raw, tid):
    if tid in TOPIC_NAMES:
        return TOPIC_NAMES[tid]
    words = re.sub(r"^-?\d+_", "", str(raw)).split("_")
    seen, out = set(), []
    for w in words:
        k = w.lower().rstrip("s")
        if k not in seen:
            seen.add(k); out.append(w)
    return ", ".join(out[:3])


# ---- assign each proposal to a literature topic --------------------------
topics = pd.read_csv(E / "bioscience_lit_bertopic_assignments.csv")
lit_topic = topics["bertopic_topic"].values
L = unit(load_emb(E / "bioscience_literature_embeddings.pkl"))
H = unit(load_emb(E / "bioscience_proposal_embeddings.pkl"))
A = unit(load_emb(E / "ai_proposal_embeddings.pkl"))
adf = pd.read_parquet(BASE_DIR / "data" / "ai_proposals_parsed.parquet")
tids = np.sort(np.unique(lit_topic[lit_topic >= 0]))
names = {t: clean_label(l, t) for t, l in topics.groupby("bertopic_topic")["display_label"].first().items()}


def assign(X):
    out = []
    for b in range(0, len(X), 256):
        sims = X[b:b + 256] @ L.T
        nn = np.argpartition(-sims, K, axis=1)[:, :K]
        for row in lit_topic[nn]:
            row = row[row >= 0] if (row >= 0).any() else row
            out.append(np.bincount(row - row.min()).argmax() + row.min())
    return np.array(out)


h_top, a_top = assign(H), assign(A)
order = ["AI independent", "AI sequential", "AI persona", "Human"]
groups = {f"AI {c}": a_top[(adf["condition"] == c).values] for c in ["independent", "sequential", "persona"]}
groups["Human"] = h_top
n_min = min(len(v) for v in groups.values())
print("Group sizes:", {g: len(v) for g, v in groups.items()}, f"-> subsampled to n = {n_min}")


def eff_regions(t):
    p = np.array([(t == k).mean() for k in tids])
    return 1 / (p ** 2).sum()


def touched(t):
    return len(np.intersect1d(np.unique(t), tids))


# ---- subsampling (paired draws) -------------------------------------------
draws = {g: [] for g in order}
touch = {g: [] for g in order}
for _ in range(N_BOOT):
    for g in order:
        s = rng.choice(groups[g], n_min, replace=False)
        draws[g].append(eff_regions(s)); touch[g].append(touched(s))
draws = {g: np.array(v) for g, v in draws.items()}

rows = []
for g in order:
    d = draws[g]
    r = {"group": g, "n": len(groups[g]),
         "eff_regions_all": eff_regions(groups[g]), "topics_touched_all": touched(groups[g]),
         f"eff_regions_n{n_min}": d.mean(), "lo": np.percentile(d, 2.5), "hi": np.percentile(d, 97.5),
         f"topics_touched_n{n_min}": np.mean(touch[g])}
    if g != "Human":
        diff = d - draws["Human"]
        r.update({"diff_vs_human": diff.mean(), "diff_lo": np.percentile(diff, 2.5),
                  "diff_hi": np.percentile(diff, 97.5), "share_draws_AI>=human": (diff >= 0).mean()})
    rows.append(r)
res = pd.DataFrame(rows)
res.to_csv(FIG_DIR / "topic_coverage.csv", index=False)
pd.set_option("display.width", 220)
print(f"\nEffective literature regions (inverse Simpson, of {len(tids)} topics). Subsampled to n = {n_min}, {N_BOOT} draws.\n")
print(res.round(3).to_string(index=False))

shares = pd.DataFrame({g: [(groups[g] == t).mean() for t in tids] for g in order}, index=[names[t] for t in tids])
shares = shares.sort_values("Human", ascending=False)
shares.to_csv(FIG_DIR / "topic_shares.csv")
print("\nShare of proposals per topic:\n", (shares * 100).round(1).to_string())

# ---- figure ----------------------------------------------------------------
fig = plt.figure(figsize=(14, 5.6))
gs = fig.add_gridspec(1, 2, width_ratios=[1, 1.6], wspace=0.35)

# A: effective regions
ax = fig.add_subplot(gs[0])
for i, g in enumerate(order):
    col = BLUE if g == "Human" else ORANGE
    d = draws[g]
    ax.scatter(i + rng.uniform(-0.18, 0.18, 150), rng.choice(d, 150, replace=False), s=7, c=col,
               alpha=0.25, linewidths=0, zorder=2)
    bp = ax.boxplot(d, positions=[i], widths=0.45, whis=(2.5, 97.5), showfliers=False, patch_artist=True,
                    medianprops=dict(color=INK, lw=2), boxprops=dict(facecolor=col, alpha=0.25, ec=col),
                    whiskerprops=dict(color=col), capprops=dict(color=col))
    ax.text(i, np.percentile(d, 97.5) + 0.06, f"{d.mean():.2f}", ha="center", va="bottom", fontsize=9, color=INK)
ax.axhline(draws["Human"].mean(), color=BLUE, ls="--", lw=1, zorder=1)
ax.set_xticks(range(len(order)), [g.replace("AI ", "AI\n") for g in order], color=INK)
ax.set_ylabel(f"effective literature regions\n(inverse Simpson, of {len(tids)})")
ax.grid(axis="y", color=GRID); ax.set_axisbelow(True)
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
ax.set_title("A  Literature regions covered", fontsize=10.5)
ax.text(0, -0.24, f"Each group subsampled to n = {n_min} (the smallest group), 1,000 draws.\n"
        "Box: middle 50%; whiskers: 95%. Dashed line: human mean.",
        transform=ax.transAxes, fontsize=8.5, color=INK_2)

# B: share per topic
ax = fig.add_subplot(gs[1])
cmap = LinearSegmentedColormap.from_list("seq", ["#f3f7fc", "#1c4f8f"])
M = shares[order].T.values * 100
im = ax.imshow(M, cmap=cmap, aspect="auto", vmin=0, vmax=M.max())
for r in range(M.shape[0]):
    for c in range(M.shape[1]):
        ax.text(c, r, f"{M[r, c]:.0f}", ha="center", va="center", fontsize=8.5,
                color="white" if M[r, c] > M.max() * 0.55 else INK)
ax.set_yticks(range(len(order)), order, color=INK)
ax.set_xticks(range(len(shares)), shares.index, rotation=40, ha="right", fontsize=8.5)
ax.tick_params(length=0)
for sp in ax.spines.values():
    sp.set_visible(False)
ax.set_title("B  Share of proposals in each literature topic (%)", fontsize=10.5)

fig.suptitle("How widely human and AI proposals cover the literature", x=0.01, ha="left",
             fontsize=13, fontweight="normal", color=INK)
for ext in ("png", "pdf"):
    fig.savefig(FIG_DIR / f"fig_topic_coverage.{ext}", dpi=300, bbox_inches="tight")
plt.close(fig)
print("\nSaved → fig_topic_coverage.png / .pdf")
