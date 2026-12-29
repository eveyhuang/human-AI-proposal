"""
Visualise literature + proposal UMAP space.

Reads:
  data/embeddings/bioscience_lit_umap2d.npy
  data/embeddings/bioscience_lit_bertopic_assignments.csv
  data/embeddings/bioscience_proposal_umap2d.npy
  data/bioscience_proposals.parquet

Writes:
  overview/figures/umap_lit_topics.png       — literature coloured by BERTopic
  overview/figures/umap_proposals.png        — proposals overlaid on literature
  overview/figures/umap_proposals_calls.png  — proposals coloured by call

Place this file in NOVO/embeddings/overview/ so the paths resolve.
"""

from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")                      # no screen on Quest: save images only
import matplotlib.pyplot as plt

BASE_DIR = Path(__file__).resolve().parent.parent
EMBED_DIR = BASE_DIR / "data" / "embeddings"
FIG_DIR = Path(__file__).resolve().parent / "figures"
FIG_DIR.mkdir(exist_ok=True)

# --- Load literature UMAP + BERTopic ---
lit_coords = np.load(EMBED_DIR / "bioscience_lit_umap2d.npy")
topics = pd.read_csv(EMBED_DIR / "bioscience_lit_bertopic_assignments.csv")
print(f"Literature points: {len(lit_coords)} | topic file rows: {len(topics)} | columns: {list(topics.columns)}")
if "bertopic_topic" not in topics.columns:
    raise SystemExit("No 'topic' column in the assignments file. Check the column names printed above.")
if len(topics) != len(lit_coords):
    raise SystemExit("Topic assignments and UMAP coordinates have different lengths.")
topic_ids = topics["bertopic_topic"].values

# --- Plot 1: literature coloured by topic ---
fig, ax = plt.subplots(figsize=(10, 8))
scatter = ax.scatter(lit_coords[:, 0], lit_coords[:, 1],
                     c=topic_ids, cmap="tab20", s=1, alpha=0.3, linewidths=0)
ax.set_title(f"Literature corpus — BERTopic clusters (n={len(lit_coords):,})")
ax.axis("off")
fig.colorbar(scatter, ax=ax, label="Topic")
fig.savefig(FIG_DIR / "umap_lit_topics.png", dpi=150, bbox_inches="tight")
plt.close()
print("Saved → umap_lit_topics.png")

# --- Load proposal UMAP ---
prop_coords_path = EMBED_DIR / "bioscience_proposal_umap2d.npy"
if not prop_coords_path.exists():
    raise SystemExit("bioscience_proposal_umap2d.npy not found — skipping proposal plots")

prop_coords = np.load(prop_coords_path)
proposals = pd.read_parquet(BASE_DIR / "data" / "bioscience_proposals.parquet")
assert len(prop_coords) == len(proposals), "Length mismatch between coords and proposals"

# --- Plot 2: proposals overlaid on literature ---
fig, ax = plt.subplots(figsize=(10, 8))
ax.scatter(lit_coords[:, 0], lit_coords[:, 1],
           c="lightgrey", s=1, alpha=0.2, linewidths=0, label="Literature")
ax.scatter(prop_coords[:, 0], prop_coords[:, 1],
           c="steelblue", s=12, alpha=0.7, linewidths=0, label="Proposals")
ax.set_title(f"{len(prop_coords)} proposals projected into literature UMAP space")
ax.axis("off")
ax.legend(markerscale=3)
fig.savefig(FIG_DIR / "umap_proposals.png", dpi=150, bbox_inches="tight")
plt.close()
print("Saved → umap_proposals.png")

# --- Plot 3: proposals coloured by call ---
call_ids = proposals["call_id"].astype(str).values
unique_calls = sorted(set(call_ids))
print(f"Calls: {len(unique_calls)}" + (" (more than 20, so some colours repeat)" if len(unique_calls) > 20 else ""))
palette = matplotlib.colormaps["tab20"].resampled(max(len(unique_calls), 1))
call_to_color = {c: palette(i) for i, c in enumerate(unique_calls)}

fig, ax = plt.subplots(figsize=(12, 8))
ax.scatter(lit_coords[:, 0], lit_coords[:, 1],
           c="lightgrey", s=1, alpha=0.2, linewidths=0)
for call_id in unique_calls:
    mask = call_ids == call_id
    ax.scatter(prop_coords[mask, 0], prop_coords[mask, 1],
               color=call_to_color[call_id], s=14, alpha=0.8,
               linewidths=0, label=call_id)
ax.set_title("Proposals by call — projected into literature UMAP")
ax.axis("off")
ax.legend(title="Call ID", bbox_to_anchor=(1.01, 1), loc="upper left",
          fontsize=7, markerscale=2)
fig.savefig(FIG_DIR / "umap_proposals_calls.png", dpi=150, bbox_inches="tight")
plt.close()
print("Saved → umap_proposals_calls.png")
