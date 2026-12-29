"""
Embed the 958 Fundamental Bioscience proposals with SPECTER2 and project
them into the literature UMAP space.

Reads:
  data/bioscience_proposals.parquet
  data/embeddings/bioscience_lit_umap_reducer.pkl

Writes:
  data/embeddings/bioscience_proposal_embeddings.pkl  — 958×768 embeddings + metadata
  data/embeddings/bioscience_proposal_umap2d.npy      — 958×2 UMAP coordinates

Usage:
  python build/embed_proposals.py           # full run
  python build/embed_proposals.py --test    # first 20 proposals only
"""

from __future__ import annotations

import argparse
import pickle
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
PROPOSALS_PATH = BASE_DIR / "data" / "bioscience_proposals.parquet"
EMBEDDINGS_DIR = BASE_DIR / "data" / "embeddings"
UMAP_REDUCER_PATH = EMBEDDINGS_DIR / "bioscience_lit_umap_reducer.pkl"

MODEL_NAME = "allenai/specter2_base"
ADAPTER_NAME = "allenai/specter2"
EMBED_BATCH_SIZE = 16
MAX_LEN = 512
TEST_N = 20


def load_proposals(test: bool = False) -> pd.DataFrame:
    df = pd.read_parquet(PROPOSALS_PATH)
    df = df.reset_index(drop=True)

    if test:
        df = df.iloc[:TEST_N].copy()
        print(f"[test mode] Using {len(df)} proposals")

    print(f"  {len(df):,} proposals across {df['call_id'].nunique()} calls")
    return df


def load_specter2():
    from transformers import AutoTokenizer
    from adapters import AutoAdapterModel
    import torch

    print("Loading SPECTER2...")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    model = AutoAdapterModel.from_pretrained(MODEL_NAME)
    model.load_adapter(ADAPTER_NAME, source="hf", load_as="proximity", set_active=True)
    model.eval()
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = model.to(device)
    print(f"  Model loaded on {device}")
    return tokenizer, model, device


def embed_proposals(df: pd.DataFrame, tokenizer, model, device) -> np.ndarray:
    import torch
    from tqdm import tqdm

    # Use project_title + proposal_brief in SPECTER2 canonical format
    texts = [
        f"{row['project_title']}{tokenizer.sep_token}{row['proposal_brief']}"
        for _, row in df.fillna("").iterrows()
    ]

    all_embeddings = []
    with torch.no_grad():
        for i in tqdm(range(0, len(texts), EMBED_BATCH_SIZE), desc="Embedding proposals"):
            batch = texts[i : i + EMBED_BATCH_SIZE]
            inputs = tokenizer(
                batch,
                padding=True,
                truncation=True,
                max_length=MAX_LEN,
                return_tensors="pt",
            ).to(device)
            outputs = model(**inputs)
            emb = outputs.last_hidden_state[:, 0, :]  # CLS token
            emb = torch.nn.functional.normalize(emb, p=2, dim=1)
            all_embeddings.append(emb.cpu().numpy())

    return np.vstack(all_embeddings)


def project_umap(embeddings: np.ndarray, reducer_path: Path) -> np.ndarray:
    print("Projecting into literature UMAP space...")
    with open(reducer_path, "rb") as f:
        reducer = pickle.load(f)
    coords = reducer.transform(embeddings)
    print(f"  Coords shape: {coords.shape}")
    return coords


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", help=f"Run on first {TEST_N} proposals only")
    args = parser.parse_args()

    suffix = "_test" if args.test else ""
    EMBEDDINGS_DIR.mkdir(parents=True, exist_ok=True)

    embeddings_path = EMBEDDINGS_DIR / f"bioscience_proposal_embeddings{suffix}.pkl"
    umap_path = EMBEDDINGS_DIR / f"bioscience_proposal_umap2d{suffix}.npy"

    # Load proposals
    print("Loading proposals...")
    df = load_proposals(test=args.test)

    # Embed
    if embeddings_path.exists():
        print(f"Loading cached proposal embeddings from {embeddings_path.name}...")
        with open(embeddings_path, "rb") as f:
            payload = pickle.load(f)
        embeddings = np.asarray(payload["embeddings"], dtype=np.float32)
        print(f"  Embeddings shape: {embeddings.shape}")
    else:
        tokenizer, model, device = load_specter2()
        embeddings = embed_proposals(df, tokenizer, model, device)
        payload = {
            "embeddings": embeddings,
            "proposal_index": df[["_id", "call_id", "project_title", "funded", "year"]].reset_index(drop=True),
            "model_name": MODEL_NAME,
            "adapter": ADAPTER_NAME,
            "timestamp": datetime.now().isoformat(),
        }
        with open(embeddings_path, "wb") as f:
            pickle.dump(payload, f)
        print(f"  Saved → {embeddings_path.name} {embeddings.shape}")

    # Project into literature UMAP space
    if not umap_path.exists():
        if not UMAP_REDUCER_PATH.exists():
            print(f"ERROR: UMAP reducer not found at {UMAP_REDUCER_PATH}")
            print("Run build_literature_embeddings.py first.")
            return
        coords = project_umap(embeddings, UMAP_REDUCER_PATH)
        np.save(umap_path, coords)
        print(f"  Saved → {umap_path.name}")
    else:
        print(f"UMAP coords already exist ({umap_path.name}), skipping.")

    print("\nDone.")


if __name__ == "__main__":
    main()
