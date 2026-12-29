"""
Publication-style figures of the literature + proposal embedding space.

Design choices:
  - 12 topics are too many to tell apart by colour, so topics are identified by
    text labels at each topic's centre; the literature itself is a quiet grey layer.
  - At most two colours on any one figure (crimson = human proposals; crimson/grey = funded or not).
  - Calls are shown as small multiples (one panel per call) instead of 15 colours.
  - The view is trimmed to where 99% of the literature lies, so a few stray points
    don't shrink the map.
  - Saved as 300-dpi PNG and as PDF (points rasterised so the PDF stays small).

Reads (same as plot_umap.py):
  data/embeddings/bioscience_lit_umap2d.npy
  data/embeddings/bioscience_lit_bertopic_assignments.csv
  data/embeddings/bioscience_proposal_umap2d.npy
  data/bioscience_proposals.parquet
Writes to overview/figures/:
  fig_lit_topics.(png|pdf), fig_proposals.(png|pdf),
  fig_proposals_by_call.(png|pdf), fig_proposals_funded.(png|pdf)

Place in NOVO/embeddings/overview/ and run with the embeddings environment.
"""
from pathlib import Path
import re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe

BASE_DIR = Path(__file__).resolve().parent.parent
EMBED_DIR = BASE_DIR / "data" / "embeddings"
FIG_DIR = Path(__file__).resolve().parent / "figures"
FIG_DIR.mkdir(exist_ok=True)

# Optional: replace automatic topic names with your own, e.g. {0: "Cancer genomics"}
TOPIC_NAMES = {}

# ---- style -------------------------------------------------------------
INK, INK_2 = "#191919", "#666666"          # primary / secondary text
LIT_GREY = "#bdbdbd"                        # literature background points
BLUE, ORANGE = "#DC143C", "#808080"         # paper palette: Human crimson; grey = not funded
plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 10,
    "axes.titlesize": 11, "axes.titleweight": "normal", "axes.titlecolor": INK,
    "axes.titlelocation": "left", "text.color": INK,
    "figure.facecolor": "white", "savefig.facecolor": "white",
    "legend.frameon": False, "legend.labelcolor": INK_2,
})
HALO = [pe.withStroke(linewidth=3, foreground="white")]   # keeps labels readable over points


def clean_label(raw, topic_id):
    if topic_id in TOPIC_NAMES:
        return TOPIC_NAMES[topic_id]
    words = re.sub(r"^-?\d+_", "", str(raw)).split("_")
    seen, out = set(), []
    for w in words:                          # drop repeats like "genetic genetics"
        key = w.lower().rstrip("s")
        if key not in seen:
            seen.add(key)
            out.append(w)
    return " · ".join(out[:3])


def base_axes(ax, lit_xy, lims, s=1.2, alpha=0.35):
    ax.scatter(lit_xy[:, 0], lit_xy[:, 1], s=s, c=LIT_GREY, alpha=alpha,
               linewidths=0, rasterized=True)
    ax.set_xlim(lims[0]); ax.set_ylim(lims[1])
    ax.set_aspect("equal"); ax.axis("off")


def save(fig, name):
    for ext in ("png", "pdf"):
        fig.savefig(FIG_DIR / f"{name}.{ext}", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved → {name}.png / .pdf")


# ---- data --------------------------------------------------------------
lit_xy = np.load(EMBED_DIR / "bioscience_lit_umap2d.npy")
topics = pd.read_csv(EMBED_DIR / "bioscience_lit_bertopic_assignments.csv")
assert len(topics) == len(lit_xy), "topic file and literature coordinates differ in length"
prop_xy = np.load(EMBED_DIR / "bioscience_proposal_umap2d.npy")
props = pd.read_parquet(BASE_DIR / "data" / "bioscience_proposals.parquet")
assert len(props) == len(prop_xy), "proposal file and proposal coordinates differ in length"

lo, hi = np.percentile(lit_xy, 0.5, axis=0), np.percentile(lit_xy, 99.5, axis=0)
pad = (hi - lo) * 0.04
lims = ((lo[0] - pad[0], hi[0] + pad[0]), (lo[1] - pad[1], hi[1] + pad[1]))

# topic label positions: median of each topic's points (robust to stragglers)
topics["x"], topics["y"] = lit_xy[:, 0], lit_xy[:, 1]
centres = topics.groupby(["bertopic_topic", "display_label"])[["x", "y"]].median().reset_index()
centres["name"] = [clean_label(r.display_label, r.bertopic_topic) for r in centres.itertuples()]
sizes = topics["bertopic_topic"].value_counts()


def topic_labels(ax, fontsize=8.5, color=INK):
    """Place a label at each topic centre, then nudge overlapping labels apart vertically."""
    texts = [ax.text(r.x, r.y, r.name, ha="center", va="center", fontsize=fontsize,
                     color=color, path_effects=HALO, zorder=7) for r in centres.itertuples()]
    fig = ax.figure
    renderer = fig.canvas.get_renderer()
    inv = ax.transData.inverted()
    for _ in range(200):
        moved = False
        boxes = [t.get_window_extent(renderer).expanded(1.08, 1.25) for t in texts]
        for i in range(len(texts)):
            for j in range(i + 1, len(texts)):
                if boxes[i].overlaps(boxes[j]):
                    # push the two labels apart along y (in data units), by a few pixels each
                    yi, yj = texts[i].get_position()[1], texts[j].get_position()[1]
                    step = abs(inv.transform((0, 4))[1] - inv.transform((0, 0))[1])
                    up, down = (i, j) if yi >= yj else (j, i)
                    for k, sign in ((up, 1), (down, -1)):
                        x, y = texts[k].get_position()
                        texts[k].set_position((x, y + sign * step))
                    moved = True
                    boxes[i] = texts[i].get_window_extent(renderer).expanded(1.08, 1.25)
                    boxes[j] = texts[j].get_window_extent(renderer).expanded(1.08, 1.25)
        if not moved:
            break


# ---- Figure 1: literature map with topic labels -------------------------
fig, ax = plt.subplots(figsize=(8, 8))
base_axes(ax, lit_xy, lims, s=1.5, alpha=0.45)
topic_labels(ax, fontsize=9)
ax.set_title(f"Bioscience literature in SPECTER2 embedding space (n = {len(lit_xy):,})")
fig.text(0.125, 0.06, "Each point is a paper; labels mark the centre of each BERTopic topic. "
         "UMAP projection.", color=INK_2, fontsize=8.5)
save(fig, "fig_lit_topics")

# ---- Figure 2: proposals over the literature -----------------------------
fig, ax = plt.subplots(figsize=(8, 8))
base_axes(ax, lit_xy, lims)
ax.scatter(prop_xy[:, 0], prop_xy[:, 1], s=16, c=BLUE, alpha=0.85,
           edgecolors="white", linewidths=0.5, zorder=4, label=f"Proposals (n = {len(props)})")
topic_labels(ax, fontsize=8, color=INK_2)
ax.scatter([], [], s=12, c=LIT_GREY, label=f"Papers (n = {len(lit_xy):,})")
ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, markerscale=1.2, fontsize=9,
          handletextpad=0.3, columnspacing=1.5, borderaxespad=0.2)
ax.set_title("Proposals projected into the literature map", pad=26)
save(fig, "fig_proposals")

# ---- Figure 3: one small panel per call ----------------------------------
calls = props["call_id"].astype(str)
order = calls.value_counts().index.tolist()
ncol = 5
nrow = int(np.ceil(len(order) / ncol))
fig, axes = plt.subplots(nrow, ncol, figsize=(3.0 * ncol, 3.1 * nrow))
for ax in np.ravel(axes):
    ax.axis("off")
for ax, cid in zip(np.ravel(axes), order):
    m = (calls == cid).values
    base_axes(ax, lit_xy, lims, s=0.6, alpha=0.30)
    ax.scatter(prop_xy[~m, 0], prop_xy[~m, 1], s=4, c="#9a9a9a", alpha=0.35, linewidths=0, zorder=3)
    ax.scatter(prop_xy[m, 0], prop_xy[m, 1], s=12, c=BLUE, edgecolors="white",
               linewidths=0.4, zorder=4)
    ax.set_title(f"Call {cid}  (n = {m.sum()})", fontsize=9.5, fontweight="normal")
fig.suptitle("Where each call's proposals sit in the literature map", x=0.01, ha="left",
             fontsize=13, fontweight="normal", color=INK)
fig.text(0.01, 0.005, "Crimson: proposals from that call. Dark grey: all other proposals. "
         "Light grey: literature.", color=INK_2, fontsize=9)
fig.tight_layout(rect=(0, 0.02, 1, 0.96))
save(fig, "fig_proposals_by_call")

# ---- Figure 4: funded vs not funded (if available) -----------------------
if "funded" in props.columns:
    f = props["funded"]
    f = f.astype(str).str.lower().isin(["true", "1", "yes", "funded"]) if f.dtype == object else f.astype(bool)
    fig, ax = plt.subplots(figsize=(8, 8))
    base_axes(ax, lit_xy, lims)
    ax.scatter(prop_xy[~f.values, 0], prop_xy[~f.values, 1], s=14, c=ORANGE, alpha=0.8,
               edgecolors="white", linewidths=0.5, zorder=4, label=f"Not funded (n = {(~f).sum()})")
    ax.scatter(prop_xy[f.values, 0], prop_xy[f.values, 1], s=18, c=BLUE, alpha=0.9,
               edgecolors="white", linewidths=0.5, zorder=5, label=f"Funded (n = {f.sum()})")
    topic_labels(ax, fontsize=8, color=INK_2)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, markerscale=1.2, fontsize=9,
              handletextpad=0.3, columnspacing=1.5, borderaxespad=0.2)
    ax.set_title("Funded and unfunded proposals in the literature map", pad=26)
    save(fig, "fig_proposals_funded")
