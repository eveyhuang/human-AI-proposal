"""
Qian et al. (PNAS 2026) Fig. 1, for the NOVO proposals, using the Liang et al. distributional method
exactly as in liang_estimate.py (same reference file, split, vocabulary rule and MLE; same defaults).

  A  Corpus level: alpha estimated on rolling three-month windows (each focal month pooled with its
     two adjacent months), shown as points, with a locally weighted regression line; dashed line at
     30 Nov 2022 (ChatGPT release).
  B  Individual level: density histogram of per-proposal alpha for proposals from 2023 onward.

Differences from Qian, both forced by the NOVO data:
  - x-axis is application month (NOVO has application dates, not grant start dates)
  - proposals used to build the human/AI reference are left out of panel A, as in liang_estimate.py
    (Qian's reference came from separate 2021 abstracts; ours came from the NOVO pre-ChatGPT proposals)
Locally weighted regression: LOWESS, frac = 2/3, 3 robustifying iterations (the standard defaults;
Qian do not state their settings).

Usage (embeddings or NOVO env; CPU, a few minutes):
  python liang_fig1.py --ref /gpfs/projects/p32824/NOVO/data/liang_allpre/liang_reference_allpre.csv \
                       --out-dir /gpfs/projects/p32824/NOVO/data/liang_allpre
"""
import argparse
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

DATA = "/gpfs/projects/p32824/NOVO/data"
GRID = np.linspace(0, 1, 1001)
WORD = re.compile(r"[a-z]+")
SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
CHATGPT = pd.Timestamp("2022-11-30")
COLOR = "#DC143C"          # Human colour from the paper palette (plotting.py PALETTE["Human"])


# ---------------- Liang et al. estimator (identical to liang_estimate.py) ----------------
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
        self.vocab = sorted(w for w in set(ch) & set(ca) if ch[w] >= min_count and ca[w] >= min_count)
        self.index = {w: i for i, w in enumerate(self.vocab)}
        nh, na = len(human_sents), len(ai_sents)
        p = np.array([(ch[w] + 1) / (nh + 2) for w in self.vocab])
        q = np.array([(ca[w] + 1) / (na + 2) for w in self.vocab])
        self.base_diff = np.log1p(-q).sum() - np.log1p(-p).sum()
        self.word_diff = (np.log(q) - np.log1p(-q)) - (np.log(p) - np.log1p(-p))

    def d(self, sents):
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


# ---------------- LOWESS (Cleveland 1979; frac 2/3, 3 robust iterations) ----------------
def lowess(x, y, frac=2 / 3, it=3):
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    r = max(int(np.ceil(frac * n)), 2)
    fit, rob = np.zeros(n), np.ones(n)
    for _ in range(it + 1):
        for i in range(n):
            dist = np.abs(x - x[i])
            h = np.sort(dist)[r - 1] or 1e-12
            w = np.clip(1 - (dist / h) ** 3, 0, None) ** 3 * rob
            W = w.sum()
            xm, ym = (w * x).sum() / W, (w * y).sum() / W
            sxx = (w * (x - xm) ** 2).sum()
            b = (w * (x - xm) * (y - ym)).sum() / sxx if sxx > 0 else 0.0
            fit[i] = ym + b * (x[i] - xm)
        res = y - fit
        s = np.median(np.abs(res))
        if s == 0:
            break
        rob = np.clip(1 - (res / (6 * s)) ** 2, 0, None) ** 2
    return fit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default=f"{DATA}/liang_allpre/liang_reference_allpre.csv")
    ap.add_argument("--proposals", default=f"{DATA}/proposals_included.csv")
    ap.add_argument("--out-dir", default=f"{DATA}/liang_allpre")
    ap.add_argument("--holdout", type=float, default=0.2)
    ap.add_argument("--min-count", type=int, default=5)
    ap.add_argument("--min-words", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--label", default="NNF proposals")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    # reference split exactly as liang_estimate.py
    ref = pd.read_csv(args.ref).dropna(subset=["human_text", "ai_text"])
    text_col = ref["text_col"].iloc[0]
    ref = ref.sample(frac=1, random_state=args.seed).reset_index(drop=True)
    n_hold = int(len(ref) * args.holdout)
    train = ref.iloc[n_hold:]
    train_ids = set(train["_id"].astype(str))
    est = Estimator([s for t in train.human_text for s in sentences(t, args.min_words)],
                    [s for t in train.ai_text for s in sentences(t, args.min_words)], args.min_count)
    print(f"Reference: {len(train)} training pairs, vocabulary {len(est.vocab)} words, text column {text_col}")

    df = pd.read_csv(args.proposals, low_memory=False)
    df = df[df[text_col].notna()].copy()
    df["date"] = pd.to_datetime(df["Application date"], errors="coerce", utc=True).dt.tz_localize(None)
    df = df[df["date"].notna()].copy()
    df["month"] = df["date"].dt.to_period("M")
    df["doc_d"] = [est.d(sentences(t, args.min_words)) for t in df[text_col]]
    df["alpha"] = df["doc_d"].apply(est.alpha_from_d)
    df["in_reference_training"] = df["_id"].astype(str).isin(train_ids)

    # ---- A: rolling three-month windows (focal month + two adjacent months) ----
    ev = df[~df["in_reference_training"]]
    months = pd.period_range(ev["month"].min(), ev["month"].max(), freq="M")
    rows = []
    for m in months:
        g = ev[ev["month"].isin([m - 1, m, m + 1])]
        if len(g):
            rows.append({"focal_month": str(m), "n_proposals": len(g),
                         "alpha": est.alpha_from_d(np.concatenate(list(g["doc_d"])))})
    roll = pd.DataFrame(rows)
    roll["t"] = [pd.Period(m, "M").ordinal for m in roll["focal_month"]]
    roll["lowess"] = lowess(roll["t"], roll["alpha"])
    roll.to_csv(f"{args.out_dir}/alpha_rolling3m.csv", index=False)

    # ---- B: individual level, 2023 onward ----
    post = df[df["date"] >= pd.Timestamp("2023-01-01")]
    y0, y1 = post["date"].dt.year.min(), post["date"].dt.year.max()
    post[["_id", "Application date", "alpha"]].to_csv(f"{args.out_dir}/alpha_individual_post2023.csv", index=False)

    # ---- figure ----
    fig, (axA, axB) = plt.subplots(2, 1, figsize=(3.4, 5.6), gridspec_kw={"hspace": 0.75})
    t0 = months[0].ordinal
    axA.scatter(roll["t"] - t0, roll["alpha"], s=10, color=COLOR, alpha=0.3, linewidths=0)
    axA.plot(roll["t"] - t0, roll["lowess"], color=COLOR, lw=2.5, label=args.label)
    xc = pd.Period(CHATGPT, "M").ordinal - t0 + (CHATGPT.day - 1) / 30
    ytop = max(0.05, roll["alpha"].max() * 1.15)
    axA.set_ylim(0, ytop)
    axA.axvline(xc, color="#888888", ls="--", lw=0.9)
    axA.text(xc - 0.4, ytop * 0.97, "ChatGPT launch: 30 Nov 2022",
             rotation=90, fontsize=5.5, color="#666666", ha="right", va="top")
    ticks = [p for p in months if p.month in (1, 7)]
    axA.set_xticks([p.ordinal - t0 for p in ticks], [f"{p.year}-{p.month}" for p in ticks], rotation=45, fontsize=7)
    axA.set_xlim(-1, len(months))
    axA.yaxis.set_major_formatter(mtick.PercentFormatter(1.0, decimals=0))
    axA.set_ylabel("Estimated α")
    axA.set_xlabel("Application month")
    axA.set_title(f"Corpus level ({months[0].year}-{months[-1].year})", fontsize=8)
    axA.legend(loc="upper left", fontsize=7, frameon=False, handlelength=1.2)
    axA.text(-0.28, 1.02, "A", transform=axA.transAxes, fontsize=13, va="bottom")

    axB.hist(post["alpha"].dropna(), bins=np.linspace(0, 1, 41), density=True, color=COLOR,
             rwidth=0.85, label=args.label)
    axB.set_xlim(0, 1.05)
    axB.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    axB.set_ylabel("Density of α")
    axB.set_xlabel("Estimated α")
    axB.set_title(f"Individual level ({y0}-{y1})", fontsize=8)
    axB.legend(loc="upper right", fontsize=7, frameon=False, handlelength=1.2)
    axB.text(-0.28, 1.02, "B", transform=axB.transAxes, fontsize=13, va="bottom")
    for ax in (axA, axB):
        ax.tick_params(labelsize=7)

    fig.suptitle(args.label, fontsize=10, fontweight="bold", y=0.99)
    out = f"{args.out_dir}/liang_fig1.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    print(f"Windows: {len(roll)} (months {months[0]}–{months[-1]}); individual panel: {len(post)} proposals "
          f"({y0}-{y1}), median alpha {post['alpha'].median():.3f}")
    print(roll[["focal_month", "n_proposals", "alpha"]].round(3).to_string(index=False))
    print(f"Saved {out}, alpha_rolling3m.csv, alpha_individual_post2023.csv")


if __name__ == "__main__":
    main()
