"""
Checks that the human + AI map figures are accurate.

1. Counts and row order: the 2D positions line up with the right proposals.
2. Spot check: for random human and AI proposals, print the title and the 3 most similar papers
   (in the full 768-d space). Read these: the papers should be on the same subject.
3. Map faithfulness: does a point's neighbourhood on the 2D map match its neighbourhood in the full space?
   - Topic agreement: topic of the nearest papers in 768-d vs on the 2D map.
   - Trustworthiness (0-1): how well the map keeps local neighbours. Above ~0.9 is good.
   Both are reported separately for human and AI, so we know the map isn't more accurate for one group.

Place in NOVO/embeddings/overview/ and run with the embeddings environment (CPU, a few minutes).
"""
from pathlib import Path
import pickle
import numpy as np
import pandas as pd
from sklearn.manifold import trustworthiness

BASE_DIR = Path(__file__).resolve().parent.parent
E = BASE_DIR / "data" / "embeddings"
rng = np.random.default_rng(0)


def load_emb(path):
    obj = pickle.load(open(path, "rb"))
    if isinstance(obj, dict):
        return obj, next(v for v in obj.values() if isinstance(v, np.ndarray) and v.ndim == 2)
    return {}, np.asarray(obj)


def unit(x):
    return x / np.linalg.norm(x, axis=1, keepdims=True)


# ---- load ---------------------------------------------------------------
_, lit = load_emb(E / "bioscience_literature_embeddings.pkl")
lit_xy = np.load(E / "bioscience_lit_umap2d.npy")
topics = pd.read_csv(E / "bioscience_lit_bertopic_assignments.csv")
_, hum = load_emb(E / "bioscience_proposal_embeddings.pkl")
hum_xy = np.load(E / "bioscience_proposal_umap2d.npy")
hdf = pd.read_parquet(BASE_DIR / "data" / "bioscience_proposals.parquet")
aobj, ai = load_emb(E / "ai_proposal_embeddings.pkl")
ai_xy = np.load(E / "ai_proposal_umap2d.npy")
adf = pd.read_parquet(BASE_DIR / "data" / "ai_proposals_parsed.parquet")

# ---- 1. counts and order --------------------------------------------------
print("1. COUNTS AND ORDER")
for name, a, b, c in [("literature", lit, lit_xy, topics), ("human", hum, hum_xy, hdf), ("AI", ai, ai_xy, adf)]:
    ok = len(a) == len(b) == len(c)
    print(f"  {name:10s} embeddings {len(a):>6}  2D {len(b):>6}  table {len(c):>6}  {'OK' if ok else 'MISMATCH'}")
if "record_id" in aobj:
    same = list(aobj["record_id"]) == adf["record_id"].tolist()
    print(f"  AI record_id order matches the parsed table: {'OK' if same else 'MISMATCH'}")
print("  AI by condition:", adf["condition"].value_counts().to_dict())
print("  Non-finite 2D values:", int((~np.isfinite(np.vstack([lit_xy, hum_xy, ai_xy]))).sum()))

L, H, A = unit(lit), unit(hum), unit(ai)
lit_topic = topics["bertopic_topic"].values
titles = topics["title"].astype(str).values

# ---- 2. spot check ------------------------------------------------------
print("\n2. SPOT CHECK: proposal -> 3 most similar papers (768-d). Do the subjects match?")
for name, X, df, tcol in [("HUMAN", H, hdf, "project_title"), ("AI", A, adf, "title")]:
    for i in rng.choice(len(X), 3, replace=False):
        sims = L @ X[i]
        top = np.argsort(-sims)[:3]
        print(f"\n  [{name}] {str(df[tcol].iloc[i])[:110]}")
        for j in top:
            print(f"     {sims[j]:.2f}  {titles[j][:105]}")

# ---- 3. map faithfulness ---------------------------------------------------
print("\n3. MAP FAITHFULNESS")
K = 10


def topic_agreement(X, xy):
    """Majority topic of the 10 nearest papers in 768-d vs the 10 nearest on the 2D map."""
    agree = []
    for i in range(len(X)):
        n_full = np.argpartition(-(L @ X[i]), K)[:K]
        n_2d = np.argpartition(((lit_xy - xy[i]) ** 2).sum(1), K)[:K]
        agree.append(np.bincount(lit_topic[n_full]).argmax() == np.bincount(lit_topic[n_2d]).argmax())
    return np.mean(agree)


h_idx = rng.choice(len(H), min(500, len(H)), replace=False)
a_idx = rng.choice(len(A), min(500, len(A)), replace=False)
print(f"  Topic agreement (768-d vs 2D), human: {topic_agreement(H[h_idx], hum_xy[h_idx]):.1%}")
print(f"  Topic agreement (768-d vs 2D), AI:    {topic_agreement(A[a_idx], ai_xy[a_idx]):.1%}")

l_idx = rng.choice(len(L), 3000, replace=False)
print(f"  Trustworthiness, literature sample: {trustworthiness(L[l_idx], lit_xy[l_idx], n_neighbors=K, metric='cosine'):.3f}")
mix_h = np.vstack([L[l_idx[:1500]], H[h_idx]]), np.vstack([lit_xy[l_idx[:1500]], hum_xy[h_idx]])
mix_a = np.vstack([L[l_idx[:1500]], A[a_idx]]), np.vstack([lit_xy[l_idx[:1500]], ai_xy[a_idx]])
print(f"  Trustworthiness, literature + human: {trustworthiness(*mix_h, n_neighbors=K, metric='cosine'):.3f}")
print(f"  Trustworthiness, literature + AI:    {trustworthiness(*mix_a, n_neighbors=K, metric='cosine'):.3f}")
