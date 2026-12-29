"""Analyze Binoculars results: did the run work, and what are the trends?

Run on the Quest login node (light, no GPU needed):
    /gpfs/projects/p32824/NOVO/env/bin/python analyze_results.py

Writes a text report plus small CSV tables to NOVO/data/analysis/.
"""
import os
import json
import numpy as np
import pandas as pd

RESULTS = "/gpfs/projects/p32824/NOVO/data/ai_detect_included.csv"
OUT_DIR = "/gpfs/projects/p32824/NOVO/data/analysis"
THRESH = 0.854          # Binoculars low-false-positive cutoff (below = AI)
THRESH_ACC = 0.902      # Binoculars accuracy cutoff, for comparison
GROUP_COLS = ["year", "Call name", "funded", "Instrument type", "research_area",
              "applicant_type", "applicant_age_group", "applicant_gender"]
ID_COLS = ["_id", "project_title", "year", "Call name"]

os.makedirs(OUT_DIR, exist_ok=True)
report = []
def say(line=""):
    print(line)
    report.append(str(line))

def spearman(x, y):
    """Rank correlation without needing scipy."""
    ok = x.notna() & y.notna()
    if ok.sum() < 3:
        return float("nan")
    return x[ok].rank().corr(y[ok].rank())

df = pd.read_csv(RESULTS, low_memory=False)
score = "bino_mean_score"

# ------------------------------------------------------------------
say("=" * 70)
say("1. DID THE RUN WORK?")
say("=" * 70)
n = len(df)
n_err = df["bino_error"].notna().sum() if "bino_error" in df else 0
n_short = df["bino_too_short"].fillna(False).astype(bool).sum() if "bino_too_short" in df else 0
say(f"Proposals in file:        {n}")
say(f"Scored successfully:      {df[score].notna().sum()}")
say(f"Errors / empty text:      {n_err}")
if n_err:
    say("  Error types:")
    for err, c in df["bino_error"].value_counts().items():
        say(f"    {c:5d}  {err}")
say(f"Too short (<100 tokens):  {n_short}  (scores unreliable)")

valid = df[df[score].notna() & ~df.get("bino_too_short", False).fillna(False).astype(bool)].copy()
s = valid[score]
say()
say(f"Score distribution (n={len(s)}):")
say(f"  min {s.min():.3f} | 1% {s.quantile(.01):.3f} | 5% {s.quantile(.05):.3f} | "
    f"median {s.median():.3f} | 95% {s.quantile(.95):.3f} | max {s.max():.3f}")
say(f"  mean {s.mean():.3f}, std {s.std():.3f}")
say()
say("Red flags to look for:")
say(f"  - Very narrow spread (std < 0.01) could mean broken model loading: std = {s.std():.3f}")
say(f"  - Scores far outside ~0.5-1.3 would be unusual: "
    f"{((s < 0.5) | (s > 1.3)).sum()} proposals outside that range")

# ------------------------------------------------------------------
say()
say("=" * 70)
say("2. HOW MANY ARE FLAGGED?")
say("=" * 70)
say(f"Below {THRESH} (default, low false positives): {(s < THRESH).sum():5d}  ({(s < THRESH).mean():.1%})")
say(f"Below {THRESH_ACC} (accuracy cutoff):          {(s < THRESH_ACC).sum():5d}  ({(s < THRESH_ACC).mean():.1%})")

# Chunk-level view
if "bino_chunk_scores" in valid:
    chunks = valid["bino_chunk_scores"].dropna().apply(json.loads)
    all_chunks = np.concatenate(chunks.values) if len(chunks) else np.array([])
    has_low_chunk = chunks.apply(lambda c: min(c) < THRESH)
    say()
    say(f"Chunks scored in total:   {len(all_chunks)}")
    say(f"Chunks below {THRESH}:      {(all_chunks < THRESH).sum()}  ({(all_chunks < THRESH).mean():.2%})")
    say(f"Proposals with >=1 chunk below {THRESH}: {has_low_chunk.sum()}  ({has_low_chunk.mean():.1%})")
    say("  (Averaging hides these; worth reading a few by hand.)")

# ------------------------------------------------------------------
say()
say("=" * 70)
say("3. LENGTH CHECK (scores should not depend much on length)")
say("=" * 70)
if "bino_n_tokens" in valid:
    r = spearman(valid["bino_n_tokens"], valid[score])
    say(f"Rank correlation, length vs score: {r:+.2f}  (near 0 is good; |r| > 0.3 is worth noting)")
    valid["length_bin"] = pd.qcut(valid["bino_n_tokens"], 4, labels=["shortest", "short", "long", "longest"])
    t = valid.groupby("length_bin", observed=True)[score].agg(["count", "mean", "median"]).round(3)
    say(t.to_string())

# ------------------------------------------------------------------
say()
say("=" * 70)
say("4. TRENDS BY GROUP")
say("=" * 70)
for col in GROUP_COLS:
    if col not in valid.columns:
        continue
    g = valid.groupby(col, dropna=False)[score]
    t = pd.DataFrame({
        "n": g.count(),
        "mean_score": g.mean(),
        "median_score": g.median(),
        f"pct_below_{THRESH}": g.apply(lambda x: (x < THRESH).mean() * 100),
        f"pct_below_{THRESH_ACC}": g.apply(lambda x: (x < THRESH_ACC).mean() * 100),
    }).round(3)
    if col != "year":
        t = t.sort_values("n", ascending=False)
    t.to_csv(os.path.join(OUT_DIR, f"by_{col.replace(' ', '_')}.csv"))
    say()
    say(f"--- by {col} ---")
    say(t.head(15).to_string())
    if len(t) > 15:
        say(f"  ... {len(t) - 15} more rows in by_{col.replace(' ', '_')}.csv")

# Pre vs post ChatGPT (released Nov 2022)
if "year" in valid.columns:
    yr = pd.to_numeric(valid["year"], errors="coerce")
    pre, post = valid[yr <= 2022][score], valid[yr >= 2023][score]
    if len(pre) and len(post):
        say()
        say("--- pre-ChatGPT (<=2022) vs post (>=2023) ---")
        say(f"  pre : n={len(pre):5d}  mean={pre.mean():.3f}  median={pre.median():.3f}  "
            f"below {THRESH}: {(pre < THRESH).mean():.1%}")
        say(f"  post: n={len(post):5d}  mean={post.mean():.3f}  median={post.median():.3f}  "
            f"below {THRESH}: {(post < THRESH).mean():.1%}")
        say("  A lower post-2023 average would suggest growing AI use across the population.")
        say(f"  Pre-2022 proposals are almost certainly human: {(pre < THRESH).sum()} of them are flagged,")
        say("  which estimates the false positive rate on this kind of writing.")

# Relationship with review outcomes
say()
say("--- relationship with review outcomes ---")
for col in ["mean_score", "within_call_pct"]:
    if col in valid.columns:
        r = spearman(pd.to_numeric(valid[col], errors="coerce"), valid[score])
        say(f"  Rank correlation, Binoculars score vs {col}: {r:+.2f}")

# ------------------------------------------------------------------
say()
say("=" * 70)
say("5. PROPOSALS TO READ BY HAND")
say("=" * 70)
keep = [c for c in ID_COLS if c in valid.columns] + [
    c for c in [score, "bino_min_score", "bino_n_tokens", "bino_n_chunks", "bino_pct_chunks_ai"]
    if c in valid.columns]
lowest = valid.sort_values(score).head(30)[keep]
highest = valid.sort_values(score, ascending=False).head(10)[keep]
lowest.to_csv(os.path.join(OUT_DIR, "lowest_30_most_ai_like.csv"), index=False)
highest.to_csv(os.path.join(OUT_DIR, "highest_10_most_human_like.csv"), index=False)
if "bino_min_score" in valid:
    worst_chunk = valid.sort_values("bino_min_score").head(30)[keep]
    worst_chunk.to_csv(os.path.join(OUT_DIR, "lowest_30_single_chunk.csv"), index=False)
say("Saved: lowest_30_most_ai_like.csv, highest_10_most_human_like.csv, lowest_30_single_chunk.csv")
say()
say("Top 10 most AI-like (lowest average):")
say(lowest.head(10).to_string(index=False, max_colwidth=50))

with open(os.path.join(OUT_DIR, "report.txt"), "w") as f:
    f.write("\n".join(report))
print(f"\nFull report saved to {os.path.join(OUT_DIR, 'report.txt')}")
