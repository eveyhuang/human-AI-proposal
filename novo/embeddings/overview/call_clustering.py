"""
Do proposals cluster by call? Tested in the full 768-dimensional SPECTER2 space (not the 2D map).

Three measures, each compared against shuffled call labels (what you'd see if calls were random):
  1. Within-call vs between-call similarity: are proposals more similar to others in their own call?
  2. Nearest-neighbour purity: of each proposal's 10 most similar proposals, how many share its call?
  3. Silhouette score by call: -1 to 1; around 0 = no clustering, higher = clearer clusters.

Place in NOVO/embeddings/overview/ and run with the embeddings environment (CPU, under a minute).
Writes overview/figures/call_clustering.csv (one row per call).
"""
from pathlib import Path
import pickle
import numpy as np
import pandas as pd
from sklearn.metrics import silhouette_score

BASE_DIR = Path(__file__).resolve().parent.parent
EMB_PATH = BASE_DIR / "data" / "embeddings" / "bioscience_proposal_embeddings.pkl"
PROPS_PATH = BASE_DIR / "data" / "bioscience_proposals.parquet"
OUT = Path(__file__).resolve().parent / "figures" / "call_clustering.csv"
K = 10
N_PERM = 1000
rng = np.random.default_rng(0)

# ---- load embeddings (find the N x 768 array inside the saved object) ----
obj = pickle.load(open(EMB_PATH, "rb"))
if isinstance(obj, dict):
    arrays = [v for v in obj.values() if isinstance(v, np.ndarray) and v.ndim == 2]
    emb = arrays[0]
else:
    emb = np.asarray(obj)
props = pd.read_parquet(PROPS_PATH)
assert len(emb) == len(props), f"embeddings ({len(emb)}) and proposals ({len(props)}) differ in length"

calls = np.asarray(props["call_id"].astype(str).tolist())
name_col = next((c for c in ["Call name", "call_name"] if c in props.columns), None)
names = props.groupby(props["call_id"].astype(str))[name_col].first() if name_col else None

X = emb / np.linalg.norm(emb, axis=1, keepdims=True)
S = X @ X.T                                   # cosine similarity between every pair of proposals
np.fill_diagonal(S, np.nan)
nn = np.argsort(-np.nan_to_num(S, nan=-2), axis=1)[:, :K]   # 10 most similar proposals


def stats(labels):
    same = labels[:, None] == labels[None, :]
    np.fill_diagonal(same, False)
    off = ~np.eye(len(labels), dtype=bool)
    within = np.nanmean(S[same])
    between = np.nanmean(S[off & ~same])
    purity = (labels[nn] == labels[:, None]).mean()
    return within - between, purity


gap, purity = stats(calls)
sil = silhouette_score(X, calls, metric="cosine")
perm = np.array([stats(rng.permutation(calls)) for _ in range(N_PERM)])
sil_perm = np.array([silhouette_score(X, rng.permutation(calls), metric="cosine") for _ in range(100)])

print(f"Proposals: {len(calls)} | calls: {len(set(calls))}\n")
print("=== Do proposals cluster by call? (real vs shuffled call labels) ===")
print(f"Within-call minus between-call similarity: {gap:+.4f}   "
      f"(shuffled: {perm[:, 0].mean():+.4f}, p = {(perm[:, 0] >= gap).mean():.3f})")
print(f"Nearest-neighbour purity (of {K} most similar, share in same call): {purity:.1%}   "
      f"(shuffled: {perm[:, 1].mean():.1%}, p = {(perm[:, 1] >= purity).mean():.3f})")
print(f"Silhouette score by call: {sil:+.3f}   (shuffled: {sil_perm.mean():+.3f}; "
      f"around 0 = no clustering, 0.25+ = clear clusters)")

rows = []
for c in sorted(set(calls), key=lambda c: -(calls == c).sum()):
    m = calls == c
    w = np.nanmean(S[np.ix_(m, m)])
    b = np.nanmean(S[np.ix_(m, ~m)])
    rows.append({"call_id": c, "call_name": names[c] if names is not None else "",
                 "n": int(m.sum()), "within_sim": round(w, 3), "to_other_calls_sim": round(b, 3),
                 "gap": round(w - b, 3),
                 "nn_purity": round((calls[nn[m]] == c).mean(), 3),
                 "nn_purity_if_random": round((m.sum() - 1) / (len(calls) - 1), 3)})
table = pd.DataFrame(rows).sort_values("gap", ascending=False)
OUT.parent.mkdir(exist_ok=True)
table.to_csv(OUT, index=False)
pd.set_option("display.width", 220, "display.max_colwidth", 60)
print("\n=== Per call (sorted by how much more similar its proposals are to each other) ===")
print(table.to_string(index=False))
print(f"\nSaved → {OUT}")
