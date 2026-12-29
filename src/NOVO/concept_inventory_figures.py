"""Figures and concise findings for the NOVO proposal-concept inventory."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

from .concept_inventory import ENCODERS, GROUPS, LABELS, VIEWS

COLORS = ("#414b55", "#2473a5", "#b36324", "#18836d")
ENCODER_NAMES = ("BioLinkBERT", "SPECTER2")
VIEW_NAMES = ("Whole abstract", "Question", "Hypothesis", "Methods", "Datasets", "Contribution")
GNAME = dict(zip(GROUPS, LABELS))
ILLUSTRATION = .95


def legend(fig, y=.89):
    handles = [Line2D([], [], color=c, lw=2.6, label=label) for c, label in zip(COLORS, LABELS)]
    fig.legend(handles=handles, frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(.5, y))


def identify(fig, title, subtitle):
    fig.suptitle(title, x=.5, y=.98, fontsize=18, weight="semibold")
    fig.text(.5, .928, subtitle, ha="center", va="top", fontsize=10, color="#41505c")


def finish(fig, out, name, note):
    fig.text(.06, .019, note, va="bottom", fontsize=9, color="#41505c")
    for extension in ("png", "pdf"):
        fig.savefig(out / f"{name}.{extension}", dpi=145, facecolor="white")
    plt.close(fig)


def format_threshold_axis(ax):
    ax.set(xlim=(.70, 1.0), xticks=[.70, .75, .80, .85, .90, .95, 1.0])
    ax.axvline(ILLUSTRATION, color="#b9c3cc", ls="--", lw=1, zorder=0)
    ax.grid(axis="y", alpha=.22)
    ax.set_axisbelow(True)


def threshold_plot(out, data, pooled=False, components=False):
    views = VIEWS[1:] if components else ("whole",)
    ncols, nrows = (5, 2) if components else (2, 1)
    fig, axes = plt.subplots(nrows, ncols, figsize=(17.2, 7.6) if components else (12.5, 5.5),
                             squeeze=False)
    fig.subplots_adjust(top=.78, bottom=.15, wspace=.27, hspace=.55, left=.07, right=.98)
    measured = "mean_clusters" if pooled else "groups_per_100"
    for enc_idx, (encoder, encoder_name) in enumerate(zip(ENCODERS, ENCODER_NAMES)):
        for j, view in enumerate(views):
            ax = axes[enc_idx, j] if components else axes[0, enc_idx]
            subset = data[(data.encoder == encoder) & (data.view == view)]
            for group, color in zip(GROUPS, COLORS):
                points = subset[subset.group == group].sort_values("threshold")
                ax.plot(points.threshold, points[measured], color=color, lw=1.9)
                if pooled and group != "human":
                    ax.fill_between(points.threshold, points.p025, points.p975, color=color, alpha=.12, linewidth=0)
            n = subset.matched_n.iloc[0]
            name = VIEW_NAMES[VIEWS.index(view)] if components else ""
            ax.set_title(f"{encoder_name} · {name}\n{n:,} proposals per source" if components
                         else f"{encoder_name} · {n:,} proposals per source", fontsize=10.5)
            format_threshold_axis(ax)
            if not components or enc_idx == 1:
                ax.set_xlabel("Minimum cosine similarity")
            if j == 0 and (components or enc_idx == 0):
                ax.set_ylabel("Groups in matched pool" if pooled else "Groups per 100 proposals")
            if not pooled:
                ax.set_ylim(0, 103)
    unit = "Component" if components else "Concept"
    title = f"{unit} groups across the NOVO archive" if pooled else f"{unit} groups within each NOVO call"
    subtitle = "49 shared calls · Equal numbers of human, independent, sequential and persona proposals within each call"
    identify(fig, title, subtitle)
    legend(fig)
    names = {
        (False, False): "01_whole_thresholds", (False, True): "02_component_thresholds",
        (True, False): "05_pooled_thresholds", (True, True): "07_pooled_components",
    }
    name = names[pooled, components]
    note = ("Clusters are defined across all 56 calls. Bands show matched-panel selection ranges (middle 95%)."
            if pooled else "Clusters are defined within each call. Every call receives equal weight.")
    finish(fig, out, name, note + "\nThe dashed line marks 0.95, an illustrative cutoff. Moving right requires greater similarity to group proposals.")
    return name


def grouped_bars(ax, frame, x_col, value, bins):
    x = np.arange(len(bins))
    for i, (group, color) in enumerate(zip(GROUPS, COLORS)):
        points = frame[frame.group == group].set_index(x_col)[value].reindex(bins, fill_value=0)
        ax.bar(x + .19 * (i-1.5), points, width=.18, color=color)
    ax.set_xticks(x, [str(k) for k in bins])
    ax.grid(axis="y", alpha=.22)
    ax.set_axisbelow(True)


def local_recurrence(out, dest):
    rec = pd.read_csv(dest / "call_recurrence.csv").query("view == 'whole' and threshold == 0.95").copy()
    support = rec[["encoder", "group", "call"]].drop_duplicates().groupby(["encoder", "group"]).size()
    rec["bucket"] = rec.occurrences.clip(upper=4)
    rec["groups_per_100"] = 100 * rec.mean_clusters / rec.matched_n
    means = (rec.groupby(["encoder", "group", "bucket"]).groups_per_100.sum()
             .div(support).rename("groups_per_100").reset_index())
    fig, axes = plt.subplots(1, 2, figsize=(11.8, 5.3), sharey=True)
    fig.subplots_adjust(top=.76, bottom=.19, wspace=.18, left=.09, right=.98)
    matched_n = rec.query("group == 'human' and encoder == 'biolinkbert'").drop_duplicates("call").matched_n.sum()
    identify(fig, "How often does a concept group recur within a call?",
             f"Whole proposals · cosine cutoff {ILLUSTRATION:.2f} · {rec.call.nunique()} calls · "
             f"{matched_n:,} proposals per source")
    legend(fig)
    for ax, encoder, name in zip(axes, ENCODERS, ENCODER_NAMES):
        grouped_bars(ax, means[means.encoder == encoder], "bucket", "groups_per_100", [1, 2, 3, 4])
        ax.set(xticklabels=["Once", "Twice", "3 times", "4+ times"], xlabel="Number of proposals in a group", title=name)
    axes[0].set_ylabel("Groups per 100 proposals")
    finish(fig, out, "03_recurrence", "Equal-weight average across calls. Groups represented in four or more proposals are combined in the final bar.")
    return "03_recurrence"


def accumulation(out, dest):
    data = pd.read_csv(dest / "call_accumulation.csv").query("threshold == 0.95 and sample_size <= 20")
    curve = data.groupby(["encoder", "group", "sample_size"], as_index=False).agg(
        mean_clusters=("mean_clusters", "mean"), calls=("call", "nunique"))
    fig, axes = plt.subplots(2, 2, figsize=(12.2, 6.5), gridspec_kw={"height_ratios": [4, 1]}, sharex="col")
    fig.subplots_adjust(top=.76, bottom=.16, left=.085, right=.98, wspace=.23)
    identify(fig, "How quickly do new proposal groups appear?",
             f"Within-call accumulation · cosine cutoff {ILLUSTRATION:.2f} · up to {data.call.nunique()} shared calls")
    legend(fig)
    for i, (enc, name) in enumerate(zip(ENCODERS, ENCODER_NAMES)):
        for g, color in zip(GROUPS, COLORS):
            p = curve[(curve.encoder == enc) & (curve.group == g)]
            axes[0, i].plot(p.sample_size, p.mean_clusters, color=color, lw=2)
        p = curve[(curve.encoder == enc) & (curve.group == "human")]
        axes[0, i].set_title(name)
        axes[0, i].grid(axis="y", alpha=.22)
        axes[1, i].fill_between(p.sample_size, p.calls, step="mid", color="#d3e3ed")
        axes[1, i].step(p.sample_size, p.calls, where="mid", color="#506d84")
        axes[1, i].set(xlabel="Proposals added within a call", xlim=(1, 20), xticks=[1, 5, 10, 15, 20],
                       ylim=(0, 52), yticks=[0, 25, 49])
    axes[0, 0].set_ylabel("Mean occupied groups")
    axes[1, 0].set_ylabel("Calls")
    finish(fig, out, "04_accumulation",
           "All sources use the same eligible calls at each count. The plot shows up to 20 proposals and the table retains larger budgets.\n"
           "Sequential uses observed slot order. Other lines average random draws without replacement.")
    return "04_accumulation"


def pooled_recurrence(out, dest):
    rec = pd.read_csv(dest / "pooled_recurrence.csv").query("view == 'whole' and threshold == 0.95").copy()
    rec["bucket"] = rec.occurrences.clip(upper=4)
    rr = rec.groupby(["encoder", "group", "bucket"], as_index=False).mean_clusters.sum()
    clusters = pd.read_csv(dest / "pooled_clusters.csv").query("view == 'whole' and threshold == 0.95")
    breadth = []
    for encoder in ENCODERS:
        part = clusters[clusters.encoder == encoder]
        for group, label in GNAME.items():
            values = part[f"{label.lower()}_calls"]
            n = values.gt(0).sum()
            for k, count in zip([1, 2, 3], [values.eq(1).sum(), values.eq(2).sum(), values.ge(3).sum()]):
                breadth.append(dict(encoder=encoder, group=group, call_bucket=k, percent=100*count/n))
    breadth = pd.DataFrame(breadth)
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8))
    fig.subplots_adjust(top=.79, bottom=.125, left=.09, right=.97, hspace=.52, wspace=.27)
    identify(fig, "Which proposal groups recur across the archive?",
             f"Whole proposals · cosine cutoff {ILLUSTRATION:.2f} · one partition across 56 calls")
    legend(fig, y=.89)
    for i, (encoder, name) in enumerate(zip(ENCODERS, ENCODER_NAMES)):
        ax = axes[i, 0]
        grouped_bars(ax, rr[rr.encoder == encoder], "bucket", "mean_clusters", [1, 2, 3, 4])
        ax.set(title=f"{name} · 49 matched calls, {rec.matched_n.iloc[0]:,} proposals per source",
               xticklabels=["Once", "Twice", "3 times", "4+ times"],
               xlabel="Number of proposals in a group", ylabel="Mean groups in matched pool")
        ax = axes[i, 1]
        grouped_bars(ax, breadth[breadth.encoder == encoder], "call_bucket", "percent", [1, 2, 3])
        ax.set(title=f"{name} · full observed pools", xticklabels=["1 call", "2 calls", "3+ calls"],
               xlabel="Calls in which a source occupies a group", ylabel="Percent of source’s groups", ylim=(0, 100))
    finish(fig, out, "06_pooled_recurrence",
           "Left uses equal counts per call. Right retains all observed proposals, whose numbers differ by source.\n"
           "A group counts in more than one call when the same source occupies it in those calls.")
    return "06_pooled_recurrence"


def render(dest):
    dest = Path(dest)
    out = dest / "figures"
    out.mkdir(exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "axes.spines.top": False, "axes.spines.right": False,
                         "axes.labelcolor": "#293946", "text.color": "#20303d"})
    main = pd.read_csv(dest / "call_threshold_summary.csv").query("scope == 'shared'")
    pooled = pd.read_csv(dest / "pooled_thresholds.csv").query("scope == 'shared'")
    return [threshold_plot(out, main), threshold_plot(out, main, components=True),
            local_recurrence(out, dest), accumulation(out, dest),
            threshold_plot(out, pooled, pooled=True), pooled_recurrence(out, dest),
            threshold_plot(out, pooled, pooled=True, components=True)]


def write_findings(dest):
    dest = Path(dest)
    local = pd.read_csv(dest / "call_threshold_summary.csv")
    main = local.query("scope == 'shared' and view == 'whole' and threshold == 0.95")
    pooled = pd.read_csv(dest / "pooled_thresholds.csv").query("scope == 'shared' and view == 'whole' and threshold == 0.95")
    full = pd.read_csv(dest / "pooled_full_counts.csv").query("view == 'whole' and threshold == 0.95")
    recur = pd.read_csv(dest / "call_recurrence.csv").query("view == 'whole' and threshold == 0.95")
    recur = recur.groupby(["encoder", "group", "occurrences"]).mean_clusters.sum()
    lines = [
        "# NOVO proposal-concept and component-profile inventory",
        "",
        "The main figures compare equal-size human and AI samples within each call. The pooled analysis "
        "allows proposals from different calls to share groups. Both reuse accepted P05 embeddings and "
        "use NCEMS’s complete-linkage rule. A group contains only profiles whose pairwise cosine similarity "
        "exceeds the cutoff. The thresholds are illustrative and neither encoder is calibrated to scientific equivalence.",
        "",
        "## Whole proposals at the illustrative 0.95 cutoff",
        "",
        f"The shared comparison uses {main.calls.iloc[0]} calls and {main.matched_n.iloc[0]:,} abstracts per source. "
        "Within-call values are groups per 100 proposals averaged with equal call weights. "
        "Pooled matched values are mean occupied groups across the same matched panels. "
        "Full-pool values count occupied groups in all available abstracts.",
        "",
        "| Encoder | Source | Within-call groups per 100 | Pooled matched groups | Full-pool groups / proposals |",
        "|---|---|---:|---:|---:|",
    ]
    for encoder, name in zip(ENCODERS, ENCODER_NAMES):
        for group in GROUPS:
            a = main[(main.encoder == encoder) & (main.group == group)].iloc[0]
            b = pooled[(pooled.encoder == encoder) & (pooled.group == group)].iloc[0]
            c = full[(full.encoder == encoder) & (full.group == group)].iloc[0]
            lines.append(f"| {name} | {GNAME[group]} | {a.groups_per_100:.1f} | {b.mean_clusters:.1f} | {c.clusters:,} / {c.proposals:,} |")
    whole_grid = local.query("scope == 'shared' and view == 'whole' and group == 'G-independent'")
    grid_counts = [whole_grid[whole_grid.encoder == e].gap.lt(-1e-8).sum() for e in ENCODERS]
    method = local.query("scope == 'shared' and view == 'methods' and threshold == 0.95")
    method_h = method[method.group == "human"].set_index("encoder").groups_per_100
    method_a = method[method.group == GROUPS[1]].set_index("encoder").groups_per_100
    lines.extend(("", f"Independent AI occupied fewer groups than humans at {grid_counts[0]} of 119 cutoffs with "
                  f"BioLinkBERT and {grid_counts[1]} with SPECTER2, and tied at the other cutoffs. "
                  "Sequential and persona prompts occupied more groups than independent AI at all four illustrated cutoffs "
                  "within calls. The counts and size of the gap depend on how strictly we group texts.",
                  "", "Methods showed the largest independent AI shortfall among the five component profiles at 0.95 "
                  f"with both encoders. BioLinkBERT gives {method_a['biolinkbert']:.1f} groups per 100 for independent AI "
                  f"and {method_h['biolinkbert']:.1f} for humans. SPECTER2 gives {method_a['specter2']:.1f} and "
                  f"{method_h['specter2']:.1f}, respectively."))
    lines.extend(("", "## How often a group recurred within its call", "",
                  "At 0.95, the table sums the expected number of call-specific groups at each frequency "
                  "over the 49 calls. A group in one call is counted separately from a group in another. "
                  "Matched sample averaging can produce fractional counts.",
                  "", "| Encoder | Source | Once | Twice | Three times | Four or more |",
                  "|---|---|---:|---:|---:|---:|"))
    for encoder, name in zip(ENCODERS, ENCODER_NAMES):
        for group in GROUPS:
            values = recur.loc[encoder, group]
            bins = [values.get(k, 0.) for k in (1, 2, 3)] + [values[values.index >= 4].sum()]
            lines.append(f"| {name} | {GNAME[group]} | " + " | ".join(f"{x:.1f}" for x in bins) + " |")
    cross = pd.read_csv(dest / "pooled_clusters.csv").query("view == 'whole' and threshold == 0.95")
    cross_counts = [cross[cross.encoder == e].calls.agg(["size", "max"]) for e in ENCODERS]
    multi = [cross[cross.encoder == e].calls.gt(1).sum() for e in ENCODERS]
    lines.extend(("", f"Across the full archive, {multi[0]:,} of {cross_counts[0]['size']:,} joint BioLinkBERT groups "
                  f"and {multi[1]:,} of {cross_counts[1]['size']:,} joint SPECTER2 groups appeared in more than one call. "
                  "This combines human and AI membership, so the same group can contain both sources.",
                  "", "## Figures", "",
                  "1. [Whole-proposal thresholds within calls](figures/01_whole_thresholds.png)",
                  "2. [Five component threshold curves](figures/02_component_thresholds.png)",
                  "3. [Recurrence within calls](figures/03_recurrence.png)",
                  "4. [Within-call accumulation](figures/04_accumulation.png)",
                  "5. [Thresholds in the pooled archive](figures/05_pooled_thresholds.png)",
                  "6. [Recurrence and cross-call breadth in the pooled archive](figures/06_pooled_recurrence.png)",
                  "7. [Pooled component threshold curves](figures/07_pooled_components.png)",
                  "", "Panel-selection ranges describe how counts vary across size-matched draws. "
                  "The analysis reports descriptive results for the saved calls and includes no population p-values. "
                  "[Input and execution manifest](manifest.json)."))
    (dest / "findings.md").write_text("\n".join(lines) + "\n")
