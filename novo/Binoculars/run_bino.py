import os
os.environ.setdefault("HF_HOME", "/gpfs/projects/p32824/NOVO/models")

import sys
import json
import time
import logging
import numpy as np
import pandas as pd
import torch
from binoculars import Binoculars

# ---------------- Settings ----------------
DATA_PATH = "/gpfs/projects/p32824/NOVO/data/proposals_included.csv"
TEXT_COL  = "proposal_text"
OUT_PATH  = "/gpfs/projects/p32824/NOVO/data/ai_detect_included.csv"
LOG_DIR   = "/gpfs/projects/p32824/NOVO/logs"
LIMIT     = None       # number of rows to run; set to None for all rows
CHUNK     = 500     # tokens per chunk
MIN_LAST  = 100     # drop a final leftover chunk shorter than this
BATCH     = 8       # chunks scored at once (lower if out of memory)
THRESH    = 0.854   # Binoculars low-false-positive cutoff

# ---------------- Logger ----------------
os.makedirs(LOG_DIR, exist_ok=True)
job_id = os.environ.get("SLURM_JOB_ID", "local")
log_file = os.path.join(LOG_DIR, f"run_bino_{job_id}.log")

logger = logging.getLogger("bino")
logger.setLevel(logging.INFO)
fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%Y-%m-%d %H:%M:%S")
for handler in (logging.FileHandler(log_file), logging.StreamHandler(sys.stdout)):
    handler.setFormatter(fmt)
    logger.addHandler(handler)

def gpu_mem():
    if torch.cuda.is_available():
        return f"{torch.cuda.memory_allocated() / 1e9:.1f}GB used / {torch.cuda.max_memory_allocated() / 1e9:.1f}GB peak"
    return "no GPU"

# ---------------- Start ----------------
start = time.time()
logger.info(f"Job {job_id} started. Log file: {log_file}")
logger.info(f"GPU available: {torch.cuda.is_available()}"
            + (f" ({torch.cuda.get_device_name(0)})" if torch.cuda.is_available() else ""))
logger.info(f"Settings: LIMIT={LIMIT}, CHUNK={CHUNK}, BATCH={BATCH}, THRESH={THRESH}")

# ---------------- Load data ----------------
df = pd.read_csv(DATA_PATH)
logger.info(f"Loaded {len(df)} rows from {DATA_PATH}")
if LIMIT is not None:
    df = df.head(LIMIT)
logger.info(f"Running on {len(df)} rows")

# ---------------- Load models ----------------
t = time.time()
logger.info("Loading Binoculars models (first run downloads them)...")
bino = Binoculars()
tok = bino.tokenizer
logger.info(f"Models loaded in {time.time() - t:.0f}s | GPU memory: {gpu_mem()}")

def chunk_text(text):
    ids = tok(text, add_special_tokens=False)["input_ids"]
    pieces = [ids[i:i+CHUNK] for i in range(0, len(ids), CHUNK)]
    if len(pieces) > 1 and len(pieces[-1]) < MIN_LAST:
        pieces = pieces[:-1]
    return [tok.decode(p) for p in pieces], len(ids)

# ---------------- Score ----------------
rows = []
n_errors = 0
score_start = time.time()
for idx, text in enumerate(df[TEXT_COL].fillna("").astype(str)):
    t = time.time()
    try:
        if not text.strip():
            raise ValueError("empty text")
        chunks, n_tokens = chunk_text(text)
        scores = []
        for i in range(0, len(chunks), BATCH):
            s = bino.compute_score(chunks[i:i+BATCH])
            scores += list(np.atleast_1d(s))
        scores = np.array(scores)
        row = {
            "n_tokens": n_tokens,
            "n_chunks": len(scores),
            "chunk_scores": json.dumps([round(float(s), 5) for s in scores]),
            "mean_score": scores.mean(),
            "median_score": float(np.median(scores)),
            "std_score": scores.std(),
            "min_score": scores.min(),
            "max_score": scores.max(),
            "pct_chunks_ai": (scores < THRESH).mean(),
            "likely_ai": scores.mean() < THRESH,
            "too_short": n_tokens < 100,
            "error": None,
        }
        elapsed = time.time() - score_start
        done = idx + 1
        eta = elapsed / done * (len(df) - done)
        logger.info(f"Row {done}/{len(df)} | {n_tokens} tokens, {len(scores)} chunks | "
                    f"mean={row['mean_score']:.3f} min={row['min_score']:.3f} | "
                    f"{time.time() - t:.1f}s | ETA {eta/60:.1f} min | GPU {gpu_mem()}")
    except Exception as e:
        n_errors += 1
        logger.exception(f"Row {idx + 1} failed: {e}")
        row = {"n_tokens": None, "n_chunks": None, "chunk_scores": None, "mean_score": None,
               "median_score": None, "std_score": None, "min_score": None, "max_score": None,
               "pct_chunks_ai": None, "likely_ai": None, "too_short": None, "error": str(e)}
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    rows.append(row)

# ---------------- Save ----------------
results = pd.DataFrame(rows).add_prefix("bino_")   # prefix avoids clashing with existing columns
out = pd.concat([df.reset_index(drop=True), results], axis=1)
out.to_csv(OUT_PATH, index=False)

logger.info("\n" + out[["bino_n_tokens", "bino_n_chunks", "bino_mean_score", "bino_min_score",
                        "bino_pct_chunks_ai", "bino_likely_ai"]].to_string())
logger.info(f"Saved to {OUT_PATH}")
logger.info(f"Done: {len(df) - n_errors} succeeded, {n_errors} failed, total time {(time.time() - start)/60:.1f} min")
