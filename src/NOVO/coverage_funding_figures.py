"""Render the NOVO all-target geometry and funding association supplement."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter

from .concept_inventory import ENCODERS, GROUPS, LABELS

NAMES = dict(zip(ENCODERS, ["BioLinkBERT", "SPECTER2"]))
COLORS = ("#4e5966", "#266aa3", "#ac5c29", "#19795e")


def finish(fig, out, stem, note):
    fig.text(.045, .027, note, fontsize=8.5, color="#40515f", va="bottom")
    for ext in ("png", "pdf"):
        fig.savefig(out / f"{stem}.{ext}", dpi=160, facecolor="white")
    plt.close(fig)


def points(ax, x, intervals, y, color, marker="o"):
    ax.hlines(y, intervals.low, intervals.high, color=color, lw=1.7)
    ax.scatter(x, y, color=color, marker=marker, s=38, zorder=4)


def render(out):
    out = Path(out)
    target = pd.read_csv(out / "targets.csv")
    core = pd.read_csv(out / "core_summary.csv")
    direction = pd.read_csv(out / "direction_summary.csv")
    auc = pd.read_csv(out / "funding_summary.csv")
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False,
                         "axes.spines.right": False, "axes.labelcolor": "#263947"})
    fig, axes = plt.subplots(2, 3, figsize=(14.7, 8.1))
    fig.subplots_adjust(top=.84, bottom=.16, left=.075, right=.98, wspace=.39, hspace=.60)
    fig.suptitle("Which human proposals do AI proposals match?", y=.98, fontsize=19, weight="semibold")
    fig.text(.5, .928, f"NOVO · 49 shared calls · {target.uid.nunique():,} original human proposals · P05 abstract embeddings",
             ha="center", fontsize=10)
    fig.legend(handles=[Line2D([], [], marker=m, ls="", color=c, label=l)
                        for m, c, l in [("o", COLORS[1], "Human without AI match"),
                                        ("s", COLORS[0], "AI without human match")]],
               frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(.79, .903), fontsize=8)
    for enc, (a, b, c) in zip(ENCODERS, axes):
        t = target[target.encoder == enc].copy()
        a.scatter(t.call_edge_percentile, t.mean_ai_miss, s=6, alpha=.11, color=COLORS[1], rasterized=True)
        t["bin"] = np.minimum((t.call_edge_percentile * 10).astype(int), 9)
        line = t.groupby(["call", "bin"]).mean_ai_miss.mean().groupby("bin").mean()
        a.plot((line.index+.5)/10, line, color=COLORS[1], marker="o", ms=3, label="Equal-call bin mean")
        a.set(title=f"{NAMES[enc]} · Distance from center", xlabel="Distance rank within call",
              ylabel="Chance of no AI match", ylim=(-.05, 1.05), xlim=(0, 1))
        a.set_xticks([.1, .5, .9], ["Nearer", "Middle", "Farther"])
        a.yaxis.set_major_formatter(PercentFormatter(1))
        a.legend(loc="upper left", frameon=False, fontsize=7)
        block = core[(core.encoder == enc)].set_index("metric").loc[["core_miss", "middle_miss", "edge_miss"]]
        points(b, block.estimate, block, np.arange(3), COLORS[1])
        b.set(title="Density: core to edge", xlabel="Chance of no AI match", yticks=range(3),
              yticklabels=["Core", "Middle", "Edge"], xlim=(0, 1))
        b.invert_yaxis()
        b.xaxis.set_major_formatter(PercentFormatter(1))
        for i, (metric, color, marker) in enumerate([
            ("human_without_ai", COLORS[1], "o"), ("ai_without_human", COLORS[0], "s")]):
            block = direction[(direction.encoder == enc) & (direction.metric == metric)].set_index("condition").loc[list(GROUPS[1:])]
            points(c, block.estimate, block, np.arange(3) + (i-.5)*.24, color, marker)
        c.set(title="Matches in both directions", xlabel="Proposals without a match", yticks=range(3),
              yticklabels=LABELS[1:], xlim=(0, 1))
        c.invert_yaxis()
        c.xaxis.set_major_formatter(PercentFormatter(1))
        for ax in (a, b, c):
            ax.grid(axis="y", color="#eef2f3")
            ax.set_axisbelow(True)
    finish(fig, out, "novo_core_edge",
           "Left and center average the three AI conditions. Density groups are formed within calls, averaging random breaks of tied densities.\n"
           "Close matches use a same-call human distance cutoff and equal reference sizes. Bars show 95% program-family bootstrap intervals.")
    fig, axes = plt.subplots(1, 2, figsize=(11.6, 4.5), sharex=True)
    fig.subplots_adjust(top=.72, bottom=.28, left=.15, right=.96, wspace=.43)
    fig.suptitle("Does proposal similarity distinguish funded proposals?", y=.97, fontsize=17, weight="semibold")
    fig.text(.5, .88, f"NOVO · {auc.calls.iloc[0]} calls with funded and unfunded targets · Similarity-based AUC",
             ha="center", fontsize=10)
    fig.text(.5, .82, "Dashed line at 0.50 = chance ranking", ha="center", fontsize=9, color="#40515f")
    for ax, enc in zip(axes, ENCODERS):
        block = auc[auc.encoder == enc].set_index("group").loc[list(GROUPS)]
        ax.axvline(.50, linestyle="--", color="#677988", lw=1)
        for i, row in enumerate(block.itertuples()):
            points(ax, row.estimate, row, i, COLORS[i])
        ax.set(title=NAMES[enc], xlabel="Funding AUC", yticks=range(4),
               yticklabels=["Human reference", *LABELS[1:]], xlim=(.29, .71), xticks=[.3, .4, .5, .6, .7])
        ax.invert_yaxis()
        ax.grid(axis="y", color="#eef2f3")
        ax.set_axisbelow(True)
    finish(fig, out, "novo_geometry_funding_auc",
           "Predictor: chance a target has a close neighbor in an equally sized reference set. Human targets are excluded from their own human references.\n"
           "Equal-call means and 95% program-family bootstrap intervals. The AUCs use proposal text similarity. NCEMS Fig. 4C uses reviewer ratings.")
