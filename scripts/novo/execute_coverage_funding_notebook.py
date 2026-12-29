"""Create and execute the NOVO production comparison notebook offline."""
from execute_concept_inventory_notebook import ROOT, execute

CELLS = [
    ("markdown", """# NOVO core–edge and funding-outcome supplement

This notebook uses saved P05 abstract embeddings and archived funding flags. NOVO's 56-call run already has a held-out coverage test. Here we adapt the all-target version of NCEMS Figure 3B–D and add an outcome analysis comparable in layout to NCEMS Figure 4C.

The NOVO supplement analyzes every usable human abstract within each of the 49 shared calls. Within a call, the smallest pool determines a common size for all reference sets. The reference cutoff is the 90th percentile of the nearest-other-human distance. We calculate the exact chance of finding a match in a without-replacement reference sample, then average calls equally. In the funding analysis the human reference excludes the target itself, and both sources use the same reference size. Figure intervals resample program families. The geometric clusters and close neighbors describe the text embeddings.

The literature breadth component of Figure 3A requires a compatible NOVO literature map. The supplied funding labels are outcomes. We analyze their association with proposal similarity, since the archive has no verified reviewer scores for a ratings-based AUC."""),
    ("code", """from pathlib import Path
import json
import sys

import pandas as pd
from IPython.display import Image, display

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "src/NOVO").exists())
sys.path.insert(0, str(ROOT / "src"))
from NOVO.coverage_funding import build
from NOVO.coverage_funding_figures import render

OUT = build(ROOT)
render(OUT)
manifest = json.loads((OUT / "manifest.json").read_text())
display(pd.Series(manifest["funding_audit"], name="Count").to_frame())
"""),
    ("markdown", """## All-target core–edge and matching in both directions

The left panels plot rank distance from the human center versus the chance an AI reference has no close neighbor. The middle panels group proposals by within-call density. Random tie-breaks are averaged before aggregation. On the right, the two directions ask about gaps in representing the human targets and gaps in representing the generated proposals. Since the cutoffs come from the same human targets, use the existing held-out analysis for the separate finite-reference benchmark."""),
    ("code", """display(pd.read_csv(OUT / "core_summary.csv").round(4))
display(pd.read_csv(OUT / "direction_summary.csv").round(4))
display(Image(filename=str(OUT / "novo_core_edge.png")))
"""),
    ("markdown", """## Funding and proposal geometry

AUC asks how often a randomly chosen funded proposal has a higher match probability than an unfunded proposal from the same call, counting ties as half. The analysis averages AUC equally across calls and uses whole-family sign flips as an exploratory check against 0.50. Holm adjustment covers the eight encoder-by-reference comparisons. The predictor is proposal similarity. A rating-based AUC would require scores assigned by human and AI reviewers."""),
    ("code", """funding = pd.read_csv(OUT / "funding_summary.csv")
display(funding.round(4))
display(Image(filename=str(OUT / "novo_geometry_funding_auc.png")))
"""),
]


if __name__ == "__main__":
    execute(CELLS, ROOT / "notebooks-NOVO/09_core_edge_funding.ipynb")
