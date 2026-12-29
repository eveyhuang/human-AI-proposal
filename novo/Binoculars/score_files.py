"""Score any text files with Binoculars, using the same chunk-and-average method as run_bino.py.

Usage (inside a GPU job):
    python score_files.py FILE [FILE ...] [--text-key KEY] [--out results.csv]

Supported files:
  .md / .txt  -> one document, or split at headings with --md-split-level N
                 (markdown formatting is stripped so it reads like plain prose)
  .json       -> a string            -> one document
                 a list of strings   -> one document per item
                 a list of objects   -> one document per object (uses --text-key, or the longest text field)
                 an object           -> each long text value becomes a document
  .jsonl      -> one JSON object/string per line, handled like a list
"""
import os
os.environ.setdefault("HF_HOME", "/gpfs/projects/p32824/NOVO/models")

import re
import sys
import json
import argparse
import numpy as np
import pandas as pd

CHUNK = 500      # tokens per chunk (same as run_bino.py)
MIN_LAST = 100   # drop a final leftover chunk shorter than this
BATCH = 8
THRESH = 0.854   # below = AI
MIN_CHARS = 200  # ignore tiny JSON strings (ids, labels, etc.)
MIN_SECTION_CHARS = 1000  # ignore short markdown sections (titles, notes) when splitting


SKIP_KEYS = set()


def docs_from_obj(obj, text_key, prefix):
    """Turn parsed JSON into a list of (doc_id, text)."""
    if isinstance(obj, str):
        return [(prefix, obj)]
    if isinstance(obj, list):
        out = []
        for i, item in enumerate(obj):
            if isinstance(item, str):
                out.append((f"{prefix}[{i}]", item))
            elif isinstance(item, dict):
                text = pick_text(item, text_key)
                if text:
                    label = item.get("proposal_id") or item.get("id") or i
                    title = item.get("proposal_title") or item.get("title") or ""
                    doc_id = f"{prefix}[{label}]" + (f" {str(title)[:50]}" if title else "")
                    out.append((doc_id, text))
        return out
    if isinstance(obj, dict):
        if text_key and isinstance(obj.get(text_key), str):
            return [(prefix, obj[text_key])]
        out = []
        for k, v in obj.items():
            if k in SKIP_KEYS:
                continue
            if isinstance(v, str) and len(v) >= MIN_CHARS:
                out.append((f"{prefix}.{k}", v))
            elif isinstance(v, (list, dict)):
                out.extend(docs_from_obj(v, text_key, f"{prefix}.{k}"))
        return out
    return []


def pick_text(d, text_key):
    if text_key:
        v = d.get(text_key)
        return v if isinstance(v, str) else None
    strings = [v for v in d.values() if isinstance(v, str)]
    longest = max(strings, key=len, default=None)
    return longest if longest and len(longest) >= MIN_CHARS else None


def strip_markdown(text):
    """Remove markdown syntax so the text reads like plain prose."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)                 # code blocks
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)         # heading markers
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)          # links/images -> label
    text = re.sub(r"(\*\*|__)(.+?)\1", r"\2", text)                    # bold
    text = re.sub(r"(?<![\w*])[*_](\S.*?)[*_](?![\w*])", r"\1", text)   # italics
    text = re.sub(r"`([^`]*)`", r"\1", text)                          # inline code
    text = re.sub(r"\|", " ", text)                                    # table pipes
    text = re.sub(r"^\s*([-*+]|\d+[.)])\s+", "", text, flags=re.M)     # bullets / numbered lists
    text = re.sub(r"^\s*>\s?", "", text, flags=re.M)                    # quotes
    text = re.sub(r"^\s*([-*_:]\s*){3,}$", "", text, flags=re.M)        # horizontal rules / table borders
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def heading_summary(raw, name):
    heads = re.findall(r"^(#{1,6})\s+(.*)$", raw, flags=re.M)
    print(f"  Headings in {name}:")
    for lvl in range(1, 7):
        hs = [h for l, h in heads if len(l) == lvl]
        if hs:
            print(f"    level {lvl} ({'#' * lvl}): {len(hs):5d} headings, e.g. {hs[:3]}")


def split_markdown(raw, level):
    """Split at headings of exactly `level` #'s; each section (with its heading) is a document."""
    pattern = re.compile(rf"^#{{{level}}}\s+.*$", flags=re.M)
    starts = [m.start() for m in pattern.finditer(raw)]
    if not starts:
        return []
    bounds = starts + [len(raw)]
    sections = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        sec = raw[a:b]
        title = sec.splitlines()[0].lstrip("#").strip()
        sections.append((title, sec))
    return sections


def load_docs(path, text_key, md_split_level=None, keep_md=False, show_headings=False):
    name = os.path.basename(path)
    ext = os.path.splitext(path)[1].lower()
    with open(path, encoding="utf-8-sig") as f:   # utf-8-sig also handles a hidden BOM
        raw = f.read()
    if ext in (".json", ".jsonl"):
        if not raw.strip():
            sys.exit(f"{path} is empty (0 characters). Re-upload it.")
        try:
            return docs_from_obj(json.loads(raw), text_key, name)
        except json.JSONDecodeError:
            pass
        try:  # maybe one JSON record per line
            items = [json.loads(line) for line in raw.splitlines() if line.strip()]
            return docs_from_obj(items, text_key, name)
        except json.JSONDecodeError as e:
            sys.exit(f"{path} is not valid JSON or JSON Lines ({e}).\n"
                     f"It starts with: {raw[:120]!r}")
    # .md, .txt, anything else
    if show_headings:
        heading_summary(raw, name)
    if md_split_level:
        sections = split_markdown(raw, md_split_level)
        docs = []
        for i, (title, sec) in enumerate(sections):
            text = sec if keep_md else strip_markdown(sec)
            if len(text) >= MIN_SECTION_CHARS:
                docs.append((f"{name}#{i}: {title[:60]}", text))
        skipped = len(sections) - len(docs)
        if skipped:
            print(f"  ({skipped} short section(s) under {MIN_SECTION_CHARS} chars skipped)")
        return docs
    return [(name, raw if keep_md else strip_markdown(raw))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--text-key", default=None, help="JSON field holding the text (default: longest text field)")
    ap.add_argument("--out", default="/gpfs/projects/p32824/NOVO/data/test_file_scores.csv")
    ap.add_argument("--dry-run", action="store_true", help="only list the documents found; don't load models")
    ap.add_argument("--md-split-level", type=int, default=None,
                    help="split markdown files at headings of this level (2 = '## ')")
    ap.add_argument("--keep-md", action="store_true", help="don't strip markdown formatting")
    ap.add_argument("--skip-keys", default="call",
                    help="comma-separated JSON keys to ignore (default: call)")
    args = ap.parse_args()
    SKIP_KEYS.update(k.strip() for k in args.skip_keys.split(",") if k.strip())

    docs = []
    for path in args.files:
        found = load_docs(path, args.text_key, args.md_split_level, args.keep_md,
                          show_headings=args.dry_run)
        print(f"{path}: {len(found)} document(s) found")
        docs.extend((os.path.basename(path), doc_id, text) for doc_id, text in found)
    if not docs:
        sys.exit("No documents found. Check the file format or pass --text-key.")
    if args.dry_run:
        for f, doc_id, text in docs[:20]:
            print(f"  {doc_id}: {len(text)} chars | {text[:80]!r}")
        return

    from binoculars import Binoculars
    bino = Binoculars()
    tok = bino.tokenizer

    rows = []
    for fname, doc_id, text in docs:
        ids = tok(text, add_special_tokens=False)["input_ids"]
        pieces = [ids[i:i + CHUNK] for i in range(0, len(ids), CHUNK)]
        if len(pieces) > 1 and len(pieces[-1]) < MIN_LAST:
            pieces = pieces[:-1]
        chunks = [tok.decode(p) for p in pieces]
        scores = []
        for i in range(0, len(chunks), BATCH):
            scores += list(np.atleast_1d(bino.compute_score(chunks[i:i + BATCH])))
        scores = np.array(scores)
        rows.append({
            "file": fname,
            "doc_id": doc_id,
            "n_tokens": len(ids),
            "n_chunks": len(scores),
            "mean_score": round(scores.mean(), 4),
            "min_score": round(scores.min(), 4),
            "max_score": round(scores.max(), 4),
            "pct_chunks_ai": round((scores < THRESH).mean(), 3),
            "likely_ai": scores.mean() < THRESH,
            "too_short": len(ids) < 100,
            "chunk_scores": json.dumps([round(float(s), 4) for s in scores]),
        })

    res = pd.DataFrame(rows)
    res.to_csv(args.out, index=False)
    pd.set_option("display.width", 200)
    print("\n=== Per document ===")
    print(res.drop(columns=["chunk_scores"]).to_string(index=False))
    print("\n=== Per file ===")
    summary = res.groupby("file").agg(
        docs=("doc_id", "count"),
        mean_score=("mean_score", "mean"),
        min_doc_score=("mean_score", "min"),
        max_doc_score=("mean_score", "max"),
        flagged_ai=("likely_ai", "sum"),
    ).round(3)
    print(summary.to_string())
    print(f"\nThreshold: {THRESH} (below = AI). Saved to {args.out}")


if __name__ == "__main__":
    main()
