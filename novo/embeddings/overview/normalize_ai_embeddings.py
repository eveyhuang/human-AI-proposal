"""
One-off fix: scale the saved AI proposal embeddings to unit length, like the human and literature files.
Keeps a backup of the original file. Directions (and so every cosine-based result and the UMAP positions)
are unchanged; only the vector lengths change.

Run from NOVO/embeddings:  PYTHONNOUSERSITE=1 env/bin/python overview/normalize_ai_embeddings.py
"""
import pickle
import shutil
from pathlib import Path

import numpy as np

f = Path("data/embeddings/ai_proposal_embeddings.pkl")
backup = f.with_name("ai_proposal_embeddings_raw_backup.pkl")
if not backup.exists():
    shutil.copy(f, backup)
obj = pickle.load(open(f, "rb"))
E = np.asarray(obj["embeddings"], dtype=np.float32)
before = np.linalg.norm(E, axis=1)
obj["embeddings"] = E / before[:, None]
pickle.dump(obj, open(f, "wb"))
after = np.linalg.norm(obj["embeddings"], axis=1)
print(f"lengths before: {before.min():.3f}-{before.max():.3f}; after: {after.min():.4f}-{after.max():.4f}")
print(f"backup: {backup}")
