"""
Literature, human proposals and AI-generated proposals on one map.

Same map as plot_umap_pretty.py: grey literature layer, BERTopic topic labels at topic centres,
view trimmed to where 99% of the literature lies. Human = crimson, AI = blue (paper palette, plotting.py).

Reads:
  data/embeddings/bioscience_lit_umap2d.npy
  data/embeddings/bioscience_lit_bertopic_assignments.csv
  data/embeddings/bioscience_proposal_umap2d.npy        + data/bioscience_proposals.parquet
  data/embeddings/ai_proposal_umap2d.npy                + data/ai_proposals_parsed.parquet
Writes to overview/figures/:
  fig_human_ai.(png|pdf)            one map: literature + human + AI
  fig_human_ai_by_source.(png|pdf)  four panels: AI independent, AI sequential, AI persona, human
  fig_human_ai_by_call.(png|pdf)    one panel per call: that call's human and AI proposals

Place in NOVO/embeddings/overview/ and run with the embeddings environment (CPU, under a minute).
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

TOPIC_NAMES = {}   # optional: {topic_id: "Your name"}

# ---- style -------------------------------------------------------------
INK, INK_2 = "#191919", "#666666"
LIT_GREY, OTHER_GREY = "#bdbdbd", "#9a9a9a"
BLUE, ORANGE = "#DC143C", "#4A90E2"          # paper palette (plotting.py): Human crimson, AI blue
plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 10,
    "axes.titlesize": 11, "axes.titleweight": "normal", "axes.titlecolor": INK,
    "axes.titlelocation": "left", "text.color": INK,
    "figure.facecolor": "white", "savefig.facecolor": "white",
    "legend.frameon": False, "legend.labelcolor": INK_2,
})
HALO = [pe.withStroke(linewidth=3, foreground="white")]


def clean_label(raw, topic_id):
    if topic_id in TOPIC_NAMES:
        return TOPIC_NAMES[topic_id]
    words = re.sub(r"^-?\d+_", "", str(raw)).split("_")
    seen, out = set(), []
    for w in words:
        key = w.lower().rstrip("s")
        if key not in seen:
            seen.add(key)
            out.append(w)
    return " · ".join(out[:3])


def base_axes(ax, s=1.2, alpha=0.35):
    ax.scatter(lit_xy[:, 0], lit_xy[:, 1], s=s, c=LIT_GREY, alpha=alpha, linewidths=0, rasterized=True)
    ax.set_xlim(lims[0]); ax.set_ylim(lims[1])
    ax.set_aspect("equal"); ax.axis("off")


def dots(ax, xy, color, s, label=None, z=4, alpha=0.85, lw=0.4):
    ax.scatter(xy[:, 0], xy[:, 1], s=s, c=color, alpha=alpha, edgecolors="white",
               linewidths=lw, zorder=z, label=label, rasterized=True)


def save(fig, name):
    for ext in ("png", "pdf"):
        fig.savefig(FIG_DIR / f"{name}.{ext}", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved → {name}.png / .pdf")


def topic_labels(ax, fontsize=8, color=INK_2):
    texts = [ax.text(r.x, r.y, r.name, ha="center", va="center", fontsize=fontsize,
                     color=color, path_effects=HALO, zorder=7) for r in centres.itertuples()]
    renderer = ax.figure.canvas.get_renderer()
    inv = ax.transData.inverted()
    step = abs(inv.transform((0, 4))[1] - inv.transform((0, 0))[1])
    for _ in range(200):
        moved = False
        boxes = [t.get_window_extent(renderer).expanded(1.08, 1.25) for t in texts]
        for i in range(len(texts)):
            for j in range(i + 1, len(texts)):
                if boxes[i].overlaps(boxes[j]):
                    yi, yj = texts[i].get_position()[1], texts[j].get_position()[1]
                    up, down = (i, j) if yi >= yj else (j, i)
                    for k, sign in ((up, 1), (down, -1)):
                        x, y = texts[k].get_position()
                        texts[k].set_position((x, y + sign * step))
                    moved = True
                    boxes[i] = texts[i].get_window_extent(renderer).expanded(1.08, 1.25)
                    boxes[j] = texts[j].get_window_extent(renderer).expanded(1.08, 1.25)
        if not moved:
            break


def legend_above(ax, ncol=3):
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=ncol, markerscale=1.3, fontsize=9,
              handletextpad=0.3, columnspacing=1.5, borderaxespad=0.2)


# ---- data --------------------------------------------------------------
lit_xy = np.load(EMBED_DIR / "bioscience_lit_umap2d.npy")
topics = pd.read_csv(EMBED_DIR / "bioscience_lit_bertopic_assignments.csv")
hum_xy = np.load(EMBED_DIR / "bioscience_proposal_umap2d.npy")
hum = pd.read_parquet(BASE_DIR / "data" / "bioscience_proposals.parquet")
ai_xy = np.load(EMBED_DIR / "ai_proposal_umap2d.npy")
ai = pd.read_parquet(BASE_DIR / "data" / "ai_proposals_parsed.parquet")
assert len(topics) == len(lit_xy) and len(hum) == len(hum_xy) and len(ai) == len(ai_xy), "row counts differ"

lo, hi = np.percentile(lit_xy, 0.5, axis=0), np.percentile(lit_xy, 99.5, axis=0)
pad = (hi - lo) * 0.04
lims = ((lo[0] - pad[0], hi[0] + pad[0]), (lo[1] - pad[1], hi[1] + pad[1]))

topics["x"], topics["y"] = lit_xy[:, 0], lit_xy[:, 1]
centres = topics.groupby(["bertopic_topic", "display_label"])[["x", "y"]].median().reset_index()
centres["name"] = [clean_label(r.display_label, r.bertopic_topic) for r in centres.itertuples()]

n_out_h = ((hum_xy[:, 0] < lims[0][0]) | (hum_xy[:, 0] > lims[0][1]) | (hum_xy[:, 1] < lims[1][0]) | (hum_xy[:, 1] > lims[1][1])).sum()
n_out_a = ((ai_xy[:, 0] < lims[0][0]) | (ai_xy[:, 0] > lims[0][1]) | (ai_xy[:, 1] < lims[1][0]) | (ai_xy[:, 1] > lims[1][1])).sum()
print(f"Outside the plotted window: human {n_out_h}, AI {n_out_a}")

# ---- Figure 1: one map ---------------------------------------------------
fig, ax = plt.subplots(figsize=(8, 8))
base_axes(ax)
dots(ax, ai_xy, ORANGE, s=9, alpha=0.6, lw=0.3, z=4, label=f"AI proposals (n = {len(ai):,})")
dots(ax, hum_xy, BLUE, s=11, alpha=0.8, lw=0.3, z=5, label=f"Human proposals (n = {len(hum):,})")
ax.scatter([], [], s=12, c=LIT_GREY, label=f"Papers (n = {len(lit_xy):,})")
topic_labels(ax)
legend_above(ax)
ax.set_title("Human and AI-generated proposals in the literature map", pad=26)
fig.text(0.125, 0.06, "SPECTER2 embeddings of title + abstract, UMAP fitted on the literature. "
         "Human points drawn on top.", color=INK_2, fontsize=8.5)
save(fig, "fig_human_ai")

# ---- Figure 2: by source (human, then each AI condition) -----------------
panels = [(f"AI · {c}", ai_xy[(ai["condition"] == c).values], ORANGE)
          for c in ["independent", "sequential", "persona"]] + [("Human", hum_xy, BLUE)]
all_xy = np.vstack([hum_xy, ai_xy])
fig, axes = plt.subplots(1, 4, figsize=(16, 4.4))
for ax, (name, xy, col) in zip(axes, panels):
    base_axes(ax, s=0.7, alpha=0.30)
    ax.scatter(all_xy[:, 0], all_xy[:, 1], s=3, c=OTHER_GREY, alpha=0.25, linewidths=0, zorder=3, rasterized=True)
    dots(ax, xy, col, s=9, alpha=0.85, lw=0.3)
    ax.set_title(f"{name}  (n = {len(xy):,})", fontsize=10.5)
fig.suptitle("Where each source of proposals sits in the literature map", x=0.01, ha="left",
             fontsize=13, fontweight="normal", color=INK)
fig.text(0.01, 0.01, "Coloured: that source. Dark grey: all other proposals. Light grey: literature.",
         color=INK_2, fontsize=9)
fig.tight_layout(rect=(0, 0.03, 1, 0.94))
save(fig, "fig_human_ai_by_source")

# ---- Figure 3: by call, human vs AI --------------------------------------
hcall = hum["call_id"].astype(str).values
acall = ai["call_id"].astype(str).values
order = pd.Series(hcall).value_counts().index.tolist()
ncol = 5
nrow = int(np.ceil(len(order) / ncol))
fig, axes = plt.subplots(nrow, ncol, figsize=(3.0 * ncol, 3.2 * nrow))
for ax in np.ravel(axes):
    ax.axis("off")
for ax, cid in zip(np.ravel(axes), order):
    mh, ma = hcall == cid, acall == cid
    base_axes(ax, s=0.5, alpha=0.28)
    dots(ax, ai_xy[ma], ORANGE, s=6, alpha=0.65, lw=0.25, z=4)
    dots(ax, hum_xy[mh], BLUE, s=9, alpha=0.9, lw=0.3, z=5)
    ax.set_title(f"Call {cid}\nhuman {mh.sum()} · AI {ma.sum()}", fontsize=9, fontweight="normal", color=INK)
fig.suptitle("Human and AI proposals by call", x=0.01, ha="left", fontsize=13, fontweight="normal", color=INK)
h1 = plt.Line2D([], [], marker="o", ls="", color=BLUE, label="Human")
h2 = plt.Line2D([], [], marker="o", ls="", color=ORANGE, label="AI (all conditions)")
fig.legend(handles=[h1, h2], loc="upper right", ncol=2, fontsize=9.5, frameon=False, labelcolor=INK_2)
fig.text(0.01, 0.005, "Light grey: literature.", color=INK_2, fontsize=9)
fig.tight_layout(rect=(0, 0.02, 1, 0.95))
save(fig, "fig_human_ai_by_call")
