"""
Embed the AI-generated proposals into the same SPECTER2 space as the literature and human proposals.

Reads   data/proposals/<call_id>_<condition>.json   (only calls that appear in data/bioscience_proposals.parquet)
Writes  data/ai_proposals_parsed.parquet               one row per AI proposal (metadata, title, abstract, full text)
        data/embeddings/ai_proposal_embeddings.pkl     {"embeddings": N x 768, "record_id": [...]}
        data/embeddings/ai_proposal_umap2d.npy         2D positions from the literature UMAP reducer

Embedding text: title + [SEP] + abstract, the same recipe as the human proposals (title + [SEP] + proposal_brief).

Built-in check: re-embeds 20 human proposals with the original recipe and compares them with the saved
human embeddings. Cosine near 1.00 means this script matches the original embedding code.

Usage (from NOVO/embeddings):
  $EPY build/embed_ai_proposals.py --dry-run      # load and report only, no model (fine on the login node)
  sbatch build/embed_ai.sh                        # full run on a GPU
"""
import argparse
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent          # NOVO/embeddings
NOVO_DIR = BASE_DIR.parent                                 # NOVO
AI_DIR = NOVO_DIR / "data" / "proposals"
PROPS_PATH = BASE_DIR / "data" / "bioscience_proposals.parquet"
EMBED_DIR = BASE_DIR / "data" / "embeddings"
HUMAN_EMB = EMBED_DIR / "bioscience_proposal_embeddings.pkl"
REDUCER = EMBED_DIR / "bioscience_lit_umap_reducer.pkl"
CONDITIONS = ["independent", "persona", "sequential"]


def s(x):
    return "" if x is None or (isinstance(x, float) and np.isnan(x)) else str(x).strip()


def load_file(path, call_id, condition):
    rows = []
    for k, p in enumerate(json.load(open(path, encoding="utf-8"))):
        full = "\n\n".join(s(sec.get("text")) for sec in (p.get("sections") or []))
        src = p.get("abstract_source") or {}
        rows.append({
            "record_id": s(p.get("record_id")) or f"{call_id}_{condition}_{k + 1}",
            "call_id": call_id,
            "condition": condition,
            "json_call_id": s(p.get("call_id")),
            "json_condition": s(p.get("condition")),
            "title": s(p.get("title")),
            "abstract": s(p.get("abstract")),
            "abstract_kind": s(src.get("kind")),
            "model": s(p.get("model")),
            "slot_index": p.get("slot_index"),
            "persona_id": s(p.get("persona_id")) or None,
            "matched_human_proposal_uid": s(p.get("matched_human_proposal_uid")) or None,
            "full_text": full,
        })
    return rows


def words(x):
    return len(str(x).split())


# ---------------------------------------------------------------- embedding
def load_specter():
    import torch
    from transformers import AutoTokenizer
    from adapters import AutoAdapterModel
    tok = AutoTokenizer.from_pretrained("allenai/specter2_base")
    model = AutoAdapterModel.from_pretrained("allenai/specter2_base")
    model.load_adapter("allenai/specter2", source="hf", load_as="proximity", set_active=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model.to(device).eval()
    print(f"SPECTER2 loaded on {device}", flush=True)
    return tok, model, device


def embed(texts, tok, model, device, batch=32):
    import torch
    out = []
    for b in range(0, len(texts), batch):
        enc = tok(texts[b:b + batch], padding=True, truncation=True, max_length=512,
                  return_tensors="pt", return_token_type_ids=False).to(device)
        with torch.no_grad():
            out.append(model(**enc).last_hidden_state[:, 0, :].float().cpu().numpy())   # CLS token
        if (b // batch) % 10 == 0:
            print(f"  embedded {min(b + batch, len(texts))}/{len(texts)}", flush=True)
    return np.vstack(out)


def load_saved(path):
    obj = pickle.load(open(path, "rb"))
    if isinstance(obj, dict):
        return next(v for v in obj.values() if isinstance(v, np.ndarray) and v.ndim == 2)
    return np.asarray(obj)


def cos(a, b):
    a = a / np.linalg.norm(a, axis=1, keepdims=True)
    b = b / np.linalg.norm(b, axis=1, keepdims=True)
    return (a * b).sum(1)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="load and report only, no model")
    args = ap.parse_args()

    props = pd.read_parquet(PROPS_PATH)
    calls = sorted(props["call_id"].astype(str).unique())
    print(f"{len(calls)} human calls: {', '.join(calls)}")

    rows, report = [], []
    for c in calls:
        for cond in CONDITIONS:
            f = AI_DIR / f"{c}_{cond}.json"
            if not f.exists():
                report.append((c, cond, 0, "MISSING FILE"))
                continue
            r = load_file(f, c, cond)
            rows += r
            report.append((c, cond, len(r), ""))
    print("\nProposals per file:")
    print(pd.DataFrame(report, columns=["call_id", "condition", "n", "note"]).to_string(index=False))

    ai = pd.DataFrame(rows)
    print(f"\nTotal AI proposals: {len(ai)}")
    print(ai.groupby("condition").size().to_string())
    print(f"Condition labels in JSON: {sorted(ai['json_condition'].unique())}")
    print(f"call_id in JSON differs from filename: {(ai['json_call_id'] != ai['call_id']).sum()}")
    print(f"Missing title: {(ai['title'] == '').sum()}   Missing abstract: {(ai['abstract'] == '').sum()}")
    print(f"Duplicate record IDs: {ai['record_id'].duplicated().sum()}")
    print(f"Abstract source kinds: {ai['abstract_kind'].value_counts().to_dict()}")

    q = [0, .25, .5, .75, 1]
    print("\nWords per abstract   AI:", ai["abstract"].map(words).quantile(q).round(0).tolist())
    print("Words per brief   human:", props["proposal_brief"].fillna("").map(words).quantile(q).round(0).tolist())
    ex = ai.iloc[0]
    print(f"\nExample: [{ex['call_id']} {ex['condition']}] {ex['title']}\n  {' '.join(ex['abstract'].split()[:60])} ...")

    ai = ai[ai["abstract"] != ""].reset_index(drop=True)
    ai.to_parquet(BASE_DIR / "data" / "ai_proposals_parsed.parquet", index=False)
    if args.dry_run:
        print("\nDry run: parsed file saved, no embeddings.")
        return

    tok, model, device = load_specter()
    sep = tok.sep_token

    # consistency check against the saved human embeddings (original recipe: title + sep + proposal_brief)
    saved = load_saved(HUMAN_EMB)
    idx = np.random.default_rng(0).choice(len(props), size=min(20, len(props)), replace=False)
    sub = props.iloc[idx]
    check = (sub["project_title"].fillna("").astype(str) + sep + sub["proposal_brief"].fillna("").astype(str)).tolist()
    c = cos(embed(check, tok, model, device), saved[idx])
    print(f"\nConsistency check vs saved human embeddings: mean cosine {c.mean():.4f} (min {c.min():.4f})")
    if c.min() < 0.98:
        print("  WARNING: does not match the original embedding code closely. Check title/sep/pooling in embed_proposals.py.")

    texts = (ai["title"] + sep + ai["abstract"]).tolist()
    print(f"\nEmbedding {len(texts)} AI proposals (title + abstract)", flush=True)
    E = embed(texts, tok, model, device)
    E = E / np.linalg.norm(E, axis=1, keepdims=True)    # L2-normalise, as for the human and literature files
    pickle.dump({"embeddings": E, "record_id": ai["record_id"].tolist()},
                open(EMBED_DIR / "ai_proposal_embeddings.pkl", "wb"))
    print("Saved ai_proposal_embeddings.pkl", flush=True)

    import umap  # noqa: F401  (needed to unpickle the reducer)
    reducer = pickle.load(open(REDUCER, "rb"))
    np.save(EMBED_DIR / "ai_proposal_umap2d.npy", reducer.transform(E))
    print("Saved ai_proposal_umap2d.npy")


if __name__ == "__main__":
    main()
