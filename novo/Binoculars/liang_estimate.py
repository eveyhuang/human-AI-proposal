"""Step 2 of the Liang et al. distributional method (as used in Qian et al., PNAS 2026):
estimate alpha, the fraction of LLM-modified sentences, at corpus level (per year) and per proposal.

Method (Liang et al., ICML 2024; Nat. Hum. Behav. 2025):
  - Each sentence is represented by which words it contains.
  - p_t / q_t = share of human / AI reference sentences containing word t.
  - A target corpus is modeled as a mixture: (1 - alpha) * Human + alpha * AI.
  - alpha is found by maximum likelihood.

Validation built in (all on held-out reference texts the distributions never saw):
  - held-out human texts      -> alpha should be ~0
  - held-out AI rewrites      -> alpha should be ~1
  - known mixtures (5-50% AI) -> estimates should recover the true alpha

No GPU needed. Usage:
  python liang_estimate.py
"""
import re
import argparse
import numpy as np
import pandas as pd

DATA = "/gpfs/projects/p32824/NOVO/data"
REF_CSV = f"{DATA}/liang_reference.csv"
PROPOSALS_CSV = f"{DATA}/proposals_included.csv"
OUT_DIR = f"{DATA}/liang"
CUTOFF = "2022-12-01"
GRID = np.linspace(0, 1, 1001)
WORD = re.compile(r"[a-z]+")
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")


def sentences(text, min_words):
    out = []
    for s in SENT_SPLIT.split(str(text)):
        words = set(WORD.findall(s.lower()))
        if len(words) >= min_words:
            out.append(words)
    return out


class Estimator:
    def __init__(self, human_sents, ai_sents, min_count):
        def counts(sents):
            c = {}
            for s in sents:
                for w in s:
                    c[w] = c.get(w, 0) + 1
            return c
        ch, ca = counts(human_sents), counts(ai_sents)
        # vocabulary: words seen in enough sentences of BOTH corpora (avoids topic-specific rare words)
        self.vocab = sorted(w for w in set(ch) & set(ca) if ch[w] >= min_count and ca[w] >= min_count)
        self.index = {w: i for i, w in enumerate(self.vocab)}
        nh, na = len(human_sents), len(ai_sents)
        p = np.array([(ch[w] + 1) / (nh + 2) for w in self.vocab])
        q = np.array([(ca[w] + 1) / (na + 2) for w in self.vocab])
        # log P(sentence) = sum_t log(1-p_t) + sum_{t in sentence} [log p_t - log(1-p_t)]
        self.base_diff = np.log1p(-q).sum() - np.log1p(-p).sum()
        self.word_diff = (np.log(q) - np.log1p(-q)) - (np.log(p) - np.log1p(-p))

    def d(self, sents):
        """log Q(s) - log P(s) for each sentence."""
        return np.array([self.base_diff + sum(self.word_diff[self.index[w]] for w in s if w in self.index)
                         for s in sents])

    @staticmethod
    def alpha_from_d(d):
        if len(d) == 0:
            return np.nan
        a = GRID[:, None]
        with np.errstate(divide="ignore"):
            ll = np.logaddexp(np.log1p(-a), np.log(a) + d[None, :]).sum(axis=1)
        return float(GRID[int(np.argmax(ll))])

    def alpha(self, sents):
        return self.alpha_from_d(self.d(sents))


def bootstrap_ci(doc_ds, n_boot, rng):
    """95% CI for corpus alpha, resampling documents."""
    if len(doc_ds) < 2:
        return np.nan, np.nan
    ests = []
    for _ in range(n_boot):
        idx = rng.integers(0, len(doc_ds), len(doc_ds))
        ests.append(Estimator.alpha_from_d(np.concatenate([doc_ds[i] for i in idx])))
    return float(np.percentile(ests, 2.5)), float(np.percentile(ests, 97.5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default=REF_CSV, help="human/AI reference pairs from liang_rewrite.py")
    ap.add_argument("--out-dir", default=OUT_DIR, help="folder for the results")
    ap.add_argument("--holdout", type=float, default=0.2, help="share of reference pairs held out for validation")
    ap.add_argument("--min-count", type=int, default=5, help="min sentences a word must appear in, in both corpora")
    ap.add_argument("--min-words", type=int, default=5, help="ignore sentences shorter than this")
    ap.add_argument("--n-boot", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--ai-check", default=f"{DATA}/test_texts/generated_proposals.md",
                    help="optional extra check: your generated proposals (set to '' to skip)")
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)
    import os
    out_dir = args.out_dir
    os.makedirs(out_dir, exist_ok=True)

    # ---------- reference corpora ----------
    ref = pd.read_csv(args.ref).dropna(subset=["human_text", "ai_text"])
    text_col = ref["text_col"].iloc[0]
    ref = ref.sample(frac=1, random_state=args.seed).reset_index(drop=True)
    n_hold = int(len(ref) * args.holdout)
    hold, train = ref.iloc[:n_hold], ref.iloc[n_hold:]
    train_ids = set(train["_id"].astype(str))
    hs = [s for t in train.human_text for s in sentences(t, args.min_words)]
    as_ = [s for t in train.ai_text for s in sentences(t, args.min_words)]
    est = Estimator(hs, as_, args.min_count)
    model_used = ref["rewrite_model"].iloc[0] if "rewrite_model" in ref.columns else "?"
    print(f"Rewrite model: {model_used}")
    print(f"Reference: {len(train)} training pairs ({len(hs)} human / {len(as_)} AI sentences), "
          f"{len(hold)} held out. Vocabulary: {len(est.vocab)} words. Text column: {text_col}")

    # ---------- validation ----------
    hh = [s for t in hold.human_text for s in sentences(t, args.min_words)]
    ha = [s for t in hold.ai_text for s in sentences(t, args.min_words)]
    dh, da = est.d(hh), est.d(ha)
    print("\n=== Validation on held-out reference texts ===")
    print(f"Held-out human texts:   alpha = {est.alpha_from_d(dh):.3f}  (should be ~0)")
    print(f"Held-out AI rewrites:   alpha = {est.alpha_from_d(da):.3f}  (should be ~1)")
    val = []
    for true_a in [0.0, 0.05, 0.10, 0.25, 0.50]:
        n_ai = int(round(true_a * len(dh) / (1 - true_a))) if true_a < 1 else len(da)
        n_ai = min(n_ai, len(da))
        mix = np.concatenate([dh, rng.choice(da, n_ai, replace=False)]) if n_ai else dh
        real_a = n_ai / len(mix)
        e = est.alpha_from_d(mix)
        val.append({"true_alpha": round(real_a, 3), "estimated_alpha": round(e, 3)})
        print(f"Known mixture {real_a:5.1%} AI sentences -> estimated {e:5.1%}")
    pd.DataFrame(val).to_csv(f"{out_dir}/validation.csv", index=False)

    # ---------- apply to all proposals ----------
    df = pd.read_csv(PROPOSALS_CSV, low_memory=False)
    df = df[df[text_col].notna()].copy()
    df["date"] = pd.to_datetime(df["Application date"], errors="coerce", utc=True)
    df["in_reference_training"] = df["_id"].astype(str).isin(train_ids)
    df["doc_d"] = [est.d(sentences(t, args.min_words)) for t in df[text_col]]
    df["n_sentences"] = df["doc_d"].apply(len)
    df["alpha"] = df["doc_d"].apply(est.alpha_from_d)
    df["period"] = np.where(df["date"].isna(), "unknown date",
                            np.where(df["date"] < pd.Timestamp(CUTOFF, tz="UTC"), "pre-ChatGPT", "post-ChatGPT"))

    # corpus level by year; exclude reference-training proposals so pre-2022 estimates are fair
    eval_df = df[~df["in_reference_training"]]
    rows = []
    for key, g in list(eval_df.groupby("year")) + list(eval_df.groupby("period")):
        lo, hi = bootstrap_ci(list(g["doc_d"]), args.n_boot, rng)
        rows.append({"group": key, "n_proposals": len(g),
                     "corpus_alpha": est.alpha_from_d(np.concatenate(list(g["doc_d"]))),
                     "ci_low": lo, "ci_high": hi,
                     "mean_proposal_alpha": g["alpha"].mean(),
                     "n_alpha_over_0.5": int((g["alpha"] > 0.5).sum()),
                     "pct_alpha_over_0.5": (g["alpha"] > 0.5).mean() * 100})
    corpus = pd.DataFrame(rows).round(3)
    corpus.to_csv(f"{out_dir}/corpus_alpha.csv", index=False)
    print("\n=== Estimated share of LLM-modified sentences (alpha), excluding reference-training proposals ===")
    print(corpus.to_string(index=False))

    df.drop(columns=["doc_d"]).loc[:, ["_id", "year", "Application date", "period", "n_sentences",
                                       "alpha", "in_reference_training"]].to_csv(
        f"{out_dir}/proposal_alpha.csv", index=False)

    # ---------- optional: your generated proposals ----------
    if args.ai_check and os.path.exists(args.ai_check):
        md = open(args.ai_check, encoding="utf-8").read()
        blocks = re.split(r"^## G-independent — ", md, flags=re.M)[1:]
        a = [est.alpha(sentences(re.sub(r"[#*]", "", b), args.min_words)) for b in blocks]
        print(f"\nYour {len(a)} generated proposals: mean alpha {np.nanmean(a):.3f}, "
              f"{np.mean(np.array(a) > 0.5):.0%} above 0.5")

    print(f"\nSaved: {out_dir}/validation.csv, corpus_alpha.csv, proposal_alpha.csv")


if __name__ == "__main__":
    main()
