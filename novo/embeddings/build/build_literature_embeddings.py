"""
Embed the bioscience literature corpus with SPECTER2, then fit BERTopic and UMAP.

Steps:
  1. Load data/literature/bioscience_corpus.json
  2. Embed each article (title + abstract) with allenai/specter2_base + proximity adapter
  3. Fit BERTopic (MiniBatchKMeans, 12 clusters) on literature embeddings
  4. Fit UMAP 2D reducer on literature embeddings

Outputs (all in data/embeddings/):
  bioscience_literature_embeddings.pkl   — N×768 embeddings + article index
  bioscience_lit_bertopic_model.pkl      — fitted BERTopic model
  bioscience_lit_bertopic_assignments.csv
  bioscience_lit_bertopic_topic_info.csv
  bioscience_lit_umap_reducer.pkl        — fitted UMAP reducer
  bioscience_lit_umap2d.npy              — N×2 coordinates

Usage:
  python build/build_literature_embeddings.py           # full run
  python build/build_literature_embeddings.py --test    # 100-article smoke test
"""

from __future__ import annotations

import argparse
import json
import pickle
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
CORPUS_PATH = BASE_DIR / "data" / "literature" / "bioscience_corpus.json"
EMBEDDINGS_DIR = BASE_DIR / "data" / "embeddings"

MODEL_NAME = "allenai/specter2_base"
ADAPTER_NAME = "allenai/specter2"
EMBED_BATCH_SIZE = 16  # reduce to 8 if OOM on CPU
MAX_LEN = 512
TEST_N = 100


def load_corpus(path: Path, test: bool = False) -> pd.DataFrame:
    data = json.loads(path.read_text())
    articles = data["articles"]
    if test:
        articles = articles[:TEST_N]
        print(f"[test mode] Using {len(articles)} articles")
    records = []
    for idx, a in enumerate(articles):
        pub_date = str(a.get("publication_date") or "")
        records.append({
            "article_idx": idx,
            "pmid": a.get("pmid", ""),
            "title": a.get("title", ""),
            "abstract": a.get("abstract", ""),
            "publication_date": pub_date,
            "publication_year": int(pub_date[:4]) if pub_date[:4].isdigit() else None,
            "mesh_terms": a.get("mesh_terms", []),
        })
    return pd.DataFrame(records)


def load_specter2():
    """Load SPECTER2 base model with proximity adapter."""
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


def embed_articles(article_index: pd.DataFrame, tokenizer, model, device) -> np.ndarray:
    """Embed articles using SPECTER2 canonical format: title + SEP + abstract."""
    import torch
    from tqdm import tqdm

    texts = [
        f"{row['title']}{tokenizer.sep_token}{row['abstract']}"
        for _, row in article_index.fillna("").iterrows()
    ]

    all_embeddings = []
    with torch.no_grad():
        for i in tqdm(range(0, len(texts), EMBED_BATCH_SIZE), desc="Embedding"):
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


def fit_bertopic(article_index: pd.DataFrame, embeddings: np.ndarray, output_dir: Path):
    from bertopic import BERTopic
    from sklearn.cluster import MiniBatchKMeans
    from sklearn.feature_extraction.text import CountVectorizer
    import umap as umap_lib

    print("Fitting BERTopic...")
    texts = [
        f"{row['title']} {row['abstract']}"
        for _, row in article_index.fillna("").iterrows()
    ]

    umap_model = umap_lib.UMAP(
        n_neighbors=20, min_dist=0.0, n_components=5,
        metric="cosine", random_state=42, low_memory=True,
    )
    cluster_model = MiniBatchKMeans(n_clusters=12, random_state=42, batch_size=1024)
    vectorizer_model = CountVectorizer(
        stop_words="english", min_df=2, max_df=1.0,
        ngram_range=(1, 2), max_features=50000,
    )
    topic_model = BERTopic(
        embedding_model=None,
        umap_model=umap_model,
        hdbscan_model=cluster_model,
        vectorizer_model=vectorizer_model,
        calculate_probabilities=False,
        verbose=True,
    )
    topics, _ = topic_model.fit_transform(texts, embeddings=embeddings)

    topic_info = topic_model.get_topic_info().copy()
    if "Name" in topic_info.columns and "display_label" not in topic_info.columns:
        topic_info["display_label"] = topic_info["Name"]

    assignments = article_index[["article_idx", "pmid", "title"]].copy()
    assignments["bertopic_topic"] = np.asarray(topics, dtype=int)
    assignments["display_label"] = assignments["bertopic_topic"].map(
        topic_info.set_index("Topic")["display_label"].to_dict()
    )

    model_path = output_dir / "bioscience_lit_bertopic_model.pkl"
    assignments_path = output_dir / "bioscience_lit_bertopic_assignments.csv"
    topic_info_path = output_dir / "bioscience_lit_bertopic_topic_info.csv"

    with open(model_path, "wb") as f:
        pickle.dump(topic_model, f)
    assignments.to_csv(assignments_path, index=False)
    topic_info.to_csv(topic_info_path, index=False)

    print(f"  BERTopic saved → {model_path.name}")
    print(f"  Topic distribution:\n{assignments['display_label'].value_counts().to_string()}")
    return topic_model, assignments, topic_info


def fit_umap(embeddings: np.ndarray, output_dir: Path):
    import umap as umap_lib

    print("Fitting UMAP 2D...")
    reducer = umap_lib.UMAP(
        n_neighbors=20, min_dist=0.1, n_components=2,
        metric="cosine", random_state=42, low_memory=True,
    )
    coords = reducer.fit_transform(embeddings)

    reducer_path = output_dir / "bioscience_lit_umap_reducer.pkl"
    coords_path = output_dir / "bioscience_lit_umap2d.npy"

    with open(reducer_path, "wb") as f:
        pickle.dump(reducer, f)
    np.save(coords_path, coords)

    print(f"  UMAP reducer saved → {reducer_path.name}")
    print(f"  Coords shape: {coords.shape}")
    return reducer, coords


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", help=f"Run on first {TEST_N} articles only")
    args = parser.parse_args()

    suffix = "_test" if args.test else ""
    output_dir = EMBEDDINGS_DIR
    output_dir.mkdir(parents=True, exist_ok=True)

    embeddings_path = output_dir / f"bioscience_literature_embeddings{suffix}.pkl"

    # Step 1: load corpus
    print(f"Loading corpus from {CORPUS_PATH.name}...")
    article_index = load_corpus(CORPUS_PATH, test=args.test)
    print(f"  {len(article_index):,} articles")

    # Step 2: embed (or load cached)
    if embeddings_path.exists():
        print(f"Loading cached embeddings from {embeddings_path.name}...")
        with open(embeddings_path, "rb") as f:
            payload = pickle.load(f)
        embeddings = np.asarray(payload["embeddings"], dtype=np.float32)
        print(f"  Embeddings shape: {embeddings.shape}")
    else:
        tokenizer, model, device = load_specter2()
        embeddings = embed_articles(article_index, tokenizer, model, device)
        payload = {
            "embeddings": embeddings,
            "article_index": article_index,
            "model_name": MODEL_NAME,
            "adapter": ADAPTER_NAME,
            "timestamp": datetime.now().isoformat(),
        }
        with open(embeddings_path, "wb") as f:
            pickle.dump(payload, f)
        print(f"  Embeddings saved → {embeddings_path.name} {embeddings.shape}")

    # Step 3: BERTopic
    bertopic_model_path = output_dir / f"bioscience_lit_bertopic_model{suffix}.pkl"
    if not bertopic_model_path.exists():
        fit_bertopic(article_index, embeddings, output_dir if not args.test else output_dir)
    else:
        print(f"BERTopic model already exists ({bertopic_model_path.name}), skipping.")

    # Step 4: UMAP
    umap_reducer_path = output_dir / f"bioscience_lit_umap_reducer{suffix}.pkl"
    if not umap_reducer_path.exists():
        fit_umap(embeddings, output_dir)
    else:
        print(f"UMAP reducer already exists ({umap_reducer_path.name}), skipping.")

    print("\nDone.")


if __name__ == "__main__":
    main()
