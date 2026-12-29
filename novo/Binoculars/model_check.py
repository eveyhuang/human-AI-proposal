"""Can a Binoculars model pair tell known-AI proposals from known-human ones?

Scores:
  AI    : generated_proposals.md (split at '## G-independent', markdown removed)
  HUMAN : full drafts from human-proposals-y1.json
          + a random sample of real proposals submitted before Dec 2022 (pre-ChatGPT)
Prints average scores per group and AUROC. Lower score = more AI-like.

Usage (in a GPU job):
  python model_check.py                                   # Qwen2.5-7B pair (default)
  python model_check.py --pair falcon                     # original Falcon pair, for comparison
"""
import os
os.environ.setdefault("HF_HOME", "/gpfs/projects/p32824/NOVO/models")

import re
import json
import argparse
import numpy as np
import pandas as pd

DATA = "/gpfs/projects/p32824/NOVO/data"
AI_FILE = f"{DATA}/test_texts/generated_proposals.md"
HUMAN_JSON = f"{DATA}/test_texts/human-proposals-y1.json"
PROPOSALS_CSV = f"{DATA}/proposals_included.csv"
PAIRS = {
    "qwen": ("Qwen/Qwen2.5-7B", "Qwen/Qwen2.5-7B-Instruct"),
    "falcon": ("tiiuae/falcon-7b", "tiiuae/falcon-7b-instruct"),
}
CHUNK, MIN_LAST = 500, 100


def strip_md(t):
    t = re.sub(r"^\s{0,3}#{1,6}\s*", "", t, flags=re.M)   # heading markers
    t = re.sub(r"\*\*(.+?)\*\*", r"\1", t)                # bold
    t = re.sub(r"^\s*[-*+]\s+", "", t, flags=re.M)        # bullets
    return t.strip()


def load_ai(n):
    md = open(AI_FILE, encoding="utf-8").read()
    rows = []
    for block in re.split(r"^## G-independent — ", md, flags=re.M)[1:]:
        lines = block.strip().splitlines()
        pid, rest = lines[0].strip(), lines[1:]
        # drop the title (first non-empty line) and the "Scientific proposal" label
        body, seen_title = [], False
        for line in rest:
            s = line.strip()
            if not seen_title and s:
                seen_title = True
                continue
            if s.lower() == "scientific proposal":
                continue
            body.append(line)
        text = strip_md("\n".join(body))
        if text:
            rows.append(("ai", "generated", pid, text))
    return rows[:n] if n else rows


def load_human_drafts():
    props = json.load(open(HUMAN_JSON, encoding="utf-8-sig"))["proposals"]
    return [("human", "draft", f"draft-{p.get('proposal_id')}", (p.get("full_draft") or "").strip())
            for p in props if (p.get("full_draft") or "").strip()]


def load_human_pre2022(n, seed):
    df = pd.read_csv(PROPOSALS_CSV, low_memory=False)
    df = df[df["proposal_text"].notna() & (df["proposal_text"].astype(str).str.len() > 1000)]
    dates = pd.to_datetime(df["Application date"], errors="coerce", utc=True)
    pre = df[dates < pd.Timestamp("2022-12-01", tz="UTC")]
    if len(pre) == 0:  # fall back to year if the date column can't be parsed
        pre = df[pd.to_numeric(df["year"], errors="coerce") <= 2021]
    sample = pre.sample(n=min(n, len(pre)), random_state=seed)
    return [("human", "pre-Dec-2022", str(r["_id"]), str(r["proposal_text"])) for _, r in sample.iterrows()]


def auroc(ai, human):
    """Probability a random AI proposal scores LOWER than a random human one (1.0 = perfect, 0.5 = chance)."""
    a, h = np.asarray(ai)[:, None], np.asarray(human)[None, :]
    return float((a < h).mean() + 0.5 * (a == h).mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", default="qwen", choices=PAIRS)
    ap.add_argument("--n-ai", type=int, default=0, help="number of AI proposals (0 = all)")
    ap.add_argument("--n-pre2022", type=int, default=50)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--batch", type=int, default=4, help="chunks scored at once (lower if out of memory)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    docs = load_ai(args.n_ai) + load_human_drafts() + load_human_pre2022(args.n_pre2022, args.seed)
    counts = pd.Series([f"{d[0]} / {d[1]}" for d in docs]).value_counts()
    print("Texts to score:\n" + counts.to_string())
    if args.dry_run:
        for d in [docs[0], docs[-1]]:
            print(f"\n[{d[0]} / {d[1]} / {d[2]}] {len(d[3])} chars: {d[3][:200]!r}")
        return

    from binoculars import Binoculars
    obs, perf = PAIRS[args.pair]
    print(f"\nModel pair: {obs} + {perf}")
    bino = Binoculars(observer_name_or_path=obs, performer_name_or_path=perf)
    tok = bino.tokenizer

    rows = []
    for i, (label, source, did, text) in enumerate(docs, 1):
        ids = tok(text, add_special_tokens=False)["input_ids"]
        pieces = [ids[j:j + CHUNK] for j in range(0, len(ids), CHUNK)]
        if len(pieces) > 1 and len(pieces[-1]) < MIN_LAST:
            pieces = pieces[:-1]
        chunks = [tok.decode(p) for p in pieces]
        scores = []
        for j in range(0, len(chunks), args.batch):
            scores += list(np.atleast_1d(bino.compute_score(chunks[j:j + args.batch])))
        rows.append({"label": label, "source": source, "id": did, "n_chunks": len(scores),
                     "score": float(np.mean(scores)), "min_chunk": float(np.min(scores))})
        if i % 20 == 0:
            print(f"  scored {i}/{len(docs)}", flush=True)

    res = pd.DataFrame(rows)
    out = f"{DATA}/model_check_{args.pair}.csv"
    res.to_csv(out, index=False)

    ai = res[res.label == "ai"].score.values
    hu = res[res.label == "human"].score.values
    print(f"\n=== {args.pair}: average score per group (lower = more AI-like) ===")
    print(res.groupby(["label", "source"]).score.agg(["count", "mean", "median", "min", "max"]).round(3).to_string())
    print(f"\nAUROC, AI vs all human:           {auroc(ai, hu):.3f}")
    for src in res[res.label == "human"].source.unique():
        print(f"AUROC, AI vs {src:18s}: {auroc(ai, res[res.source == src].score.values):.3f}")
    t1 = np.percentile(hu, 5)
    print(f"\nIf threshold = 5th percentile of human scores ({t1:.3f}): "
          f"{(ai < t1).mean():.0%} of AI proposals caught, {(hu < t1).mean():.0%} of humans flagged")
    print("\nHow to read AUROC: ~1.0 = separates well | ~0.5 = coin flip | below 0.5 = backwards")
    print(f"Saved per-proposal scores to {out}")


if __name__ == "__main__":
    main()
