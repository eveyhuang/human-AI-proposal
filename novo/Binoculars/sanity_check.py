"""Sanity check for the Binoculars setup.

Scores text we KNOW is AI-written (positive control) next to a few real proposals.
If the setup is working, the AI samples should score clearly lower (roughly 0.6-0.85)
than the real proposals (~1.0). If the AI samples also score ~1.0, something is wrong.
"""
import os
os.environ.setdefault("HF_HOME", "/gpfs/projects/p32824/NOVO/models")

import pandas as pd
from binoculars import Binoculars

DATA_PATH = "/gpfs/projects/p32824/NOVO/data/proposals_included.csv"
TEXT_COL = "proposal_text"

# Written by an AI assistant for this test: known AI-generated text.
AI_SAMPLES = {
    "ai_proposal_1": (
        "This project aims to develop a comprehensive framework for understanding the molecular "
        "mechanisms underlying insulin resistance in skeletal muscle. Despite significant advances "
        "in the field, the precise signaling pathways that link chronic inflammation to impaired "
        "glucose uptake remain poorly understood. To address this gap, we will employ a "
        "multidisciplinary approach that integrates single-cell transcriptomics, proteomics, and "
        "advanced imaging techniques. Specifically, the project is organized around three "
        "interconnected aims. First, we will characterize the cellular heterogeneity of skeletal "
        "muscle in individuals with and without type 2 diabetes. Second, we will identify key "
        "regulatory nodes that mediate the crosstalk between immune cells and muscle fibers. "
        "Third, we will validate these findings in preclinical models to assess their therapeutic "
        "potential. The expected outcomes of this research include novel insights into disease "
        "pathogenesis and the identification of promising targets for intervention. Ultimately, "
        "this work has the potential to inform the development of more effective treatments and "
        "improve the quality of life for millions of patients worldwide."
    ),
    "ai_proposal_2": (
        "Climate change poses one of the most pressing challenges of our time, with far-reaching "
        "implications for ecosystems, economies, and human health. In this proposal, we outline a "
        "research program designed to investigate the resilience of coastal wetlands to rising sea "
        "levels and increasing storm intensity. By combining long-term field observations with "
        "state-of-the-art remote sensing and machine learning models, we will quantify how "
        "vegetation dynamics, sediment supply, and hydrological processes interact to shape "
        "wetland stability. Our team brings together expertise in ecology, geomorphology, and "
        "data science, ensuring a robust and innovative approach. The findings will provide "
        "actionable guidance for policymakers and land managers seeking to protect these vital "
        "ecosystems. Furthermore, the project will contribute to training the next generation of "
        "researchers through hands-on involvement in fieldwork and data analysis. In summary, "
        "this research will advance our fundamental understanding of coastal systems while "
        "delivering practical tools to support evidence-based conservation strategies."
    ),
}

bino = Binoculars()
tok = bino.tokenizer

def first_chunk(text, n=500):
    ids = tok(text, add_special_tokens=False)["input_ids"][:n]
    return tok.decode(ids)

print("\n=== Known AI-generated text (should score LOW, below ~0.85) ===")
for name, text in AI_SAMPLES.items():
    print(f"{name:20s} score = {bino.compute_score(text):.3f}")

df = pd.read_csv(DATA_PATH)
df = df[df[TEXT_COL].notna()]
print("\n=== Real proposals, first ~500 tokens (expected ~0.9-1.05 if human) ===")
if "year" in df.columns:
    df = df.sort_values("year")
    picks = pd.concat([df.head(3), df.tail(3)])
else:
    picks = df.head(6)
for _, row in picks.iterrows():
    text = first_chunk(str(row[TEXT_COL]))
    year = row.get("year", "?")
    print(f"year {year!s:6s} score = {bino.compute_score(text):.3f} | starts: {text[:80]!r}")

print("\nThreshold for reference: 0.854 (below = AI)")
