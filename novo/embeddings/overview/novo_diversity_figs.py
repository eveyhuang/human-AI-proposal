"""
Figures 2 and 3 for the NOVO data, in the style of the original figures
(Figure 2 composite; figure3_regions.py; core_edge_analysis.py). Reads overview/diversity/.

Only changes from the originals, all forced by the NOVO design:
  - conditions: baseline / one-at-a-time / persona  ->  independent / sequential / persona
  - human set is subsampled to the AI size each draw (958 humans, not a fixed 23), so the human
    value is the mean over draws and n labels say so
  - Fig 3B: smaller scatter points (958 proposals, not 23); the "~10% chance" line is the measured
    human-vs-human rate at the same n (about 10%, as in the original)
  - panel titles use the original wording where the NOVO results support it, otherwise state the NOVO result
Writes PNGs: diversity/fig2_diversity.png, fig3_regions.png, fig3_core_edge.png
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.gridspec as gridspec
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from scipy.stats import spearmanr

D = Path(__file__).resolve().parent / "diversity"
summ = pd.read_csv(D / "summary.csv")
draws = pd.read_csv(D / "draws.csv")
ce = pd.read_csv(D / "core_edge.csv")
ces = json.load(open(D / "core_edge_summary.json"))
N = int(summ["n_per_draw"].iloc[0])
ND = int(draws["draw"].nunique())

HC, AC, INK = "#DC143C", "#4A90E2", "#333333"          # original PALETTE Human / AI
SPREAD_C, RICH_C, WORD_C = "#1f3d7a", "#7aadd8", "#7b4fa0"
GROUPS = ["AI independent", "AI sequential", "AI persona"]
CLABEL = ["independent", "sequential", "persona"]


def S(g, m):
    return summ[(summ.group == g) & (summ.metric == m)].iloc[0]


def save_fig(fig, name):
    fig.savefig(D / f"{name}.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved → diversity/{name}.png")


# =============================== Figure 2 ====================================
fig = plt.figure(figsize=(9.6, 7.2))
gs = gridspec.GridSpec(2, 2, height_ratios=[1, 1.15], hspace=0.55, wspace=0.32, figure=fig)

# A: AI ÷ human diversity
ax = fig.add_subplot(gs[0, :])
spr = [S(g, "mean_pairwise") for g in GROUPS]
ric = [S(g, "vendi_q1") for g in GROUPS]
for i, (s, r) in enumerate(zip(spr, ric)):
    y = len(GROUPS) - 1 - i
    ax.plot([s.ratio_lo, s.ratio_hi], [y + 0.12] * 2, color=SPREAD_C, lw=1.8)
    ax.scatter(s.ratio_ai_over_human, y + 0.12, s=70, color=SPREAD_C, edgecolors="black", lw=0.6, zorder=3)
    ax.text(s.ratio_ai_over_human, y + 0.22, f"{s.ratio_ai_over_human:.2f}", ha="center", va="bottom", fontsize=8, color=SPREAD_C)
    ax.plot([r.ratio_lo, r.ratio_hi], [y - 0.12] * 2, color=RICH_C, lw=1.8)
    ax.scatter(r.ratio_ai_over_human, y - 0.12, s=70, color=RICH_C, edgecolors="black", lw=0.6, zorder=3)
    ax.text(r.ratio_ai_over_human, y - 0.22, f"{r.ratio_ai_over_human:.2f}", ha="center", va="top", fontsize=8, color=RICH_C)
ax.axvline(1.0, color="#404040", ls="--", lw=1.2)
ax.text(1.01, len(GROUPS) - 0.45, "human\nparity", fontsize=7, color="#666666", va="top")
ax.set_yticks(range(len(GROUPS)), CLABEL[::-1])
lo = min(min(s.ratio_lo for s in spr), min(r.ratio_lo for r in ric))
ax.set_xlim(max(0, lo - 0.05), 1.15)
ax.set_ylim(-0.6, len(GROUPS) - 0.4)
ax.set_xlabel("AI ÷ human diversity   (← AI less diverse)", fontsize=9)
ax.grid(axis="x", alpha=0.25)
ax.legend(handles=[Line2D([0], [0], marker="o", color="w", markerfacecolor=SPREAD_C, markeredgecolor="black", markersize=8, label="spread (mean pairwise)"),
                   Line2D([0], [0], marker="o", color="w", markerfacecolor=RICH_C, markeredgecolor="black", markersize=8, label="richness (Vendi)")],
          loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2, fontsize=8, frameon=True)
lo_r = min(s.ratio_ai_over_human for s in spr + ric)
hi_r = max(s.ratio_ai_over_human for s in spr + ric)
ax.set_title(f"A   AI holds {lo_r:.0%}–{hi_r:.0%} of human diversity", fontsize=10, loc="left")

# B: evenness (Ripley excess)
ax = fig.add_subplot(gs[1, 0])
for i, g in enumerate(GROUPS):
    y = len(GROUPS) - 1 - i
    r = S(g, "ripley_excess")
    ax.barh(y, r.human_mean, 0.55, color=HC, alpha=0.85, label="human" if i == 0 else None)
    ax.barh(y, r.ai_mean, 0.55, color=AC, alpha=0.85, label="AI" if i == 0 else None)
ax.axvline(0, color="#404040", lw=1.2)
ax.set_yticks(range(len(GROUPS)), CLABEL[::-1])
ax.set_xlabel("← more even than chance     more clumped →", fontsize=8)
ax.legend(fontsize=7.5, loc="lower right", frameon=True)
ax.set_title("B   Evenness: AI clumps, humans do not", fontsize=10, loc="left")

# C: wording vs ideas
ax = fig.add_subplot(gs[1, 1])
x = np.arange(len(GROUPS))
wv = [S(g, "distinct_2").ratio_ai_over_human for g in GROUPS]
iv = [S(g, "vendi_q1").ratio_ai_over_human for g in GROUPS]
ax.axhline(1.0, color="#404040", ls="--", lw=1)
ax.plot(x, wv, "-o", color=WORD_C, lw=2, ms=7, label="wording (distinct-2gram)")
ax.plot(x, iv, "-s", color=AC, lw=2, ms=7, label="ideas (richness)")
for xi, a, b in zip(x, wv, iv):
    ax.text(xi, a + 0.015, f"{a:.2f}", ha="center", va="bottom", fontsize=7.5, color=WORD_C)
    ax.text(xi, b - 0.015, f"{b:.2f}", ha="center", va="top", fontsize=7.5, color=AC)
allv = wv + iv + [1.0]
ax.set_ylim(min(allv) - 0.08, max(allv) + 0.06)
ax.text(-0.1, 1.0 + 0.01, "human parity", fontsize=7, color="#666666", va="bottom")
ax.set_xticks(x, CLABEL)
ax.set_xlim(-0.25, len(GROUPS) - 0.75)
ax.set_ylabel("AI ÷ human ratio", fontsize=9)
ax.grid(axis="y", alpha=0.25)
ax.legend(fontsize=7.5, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=True)
# original title only if persona leaves idea diversity where it was while closing the wording gap
if abs(iv[-1] - iv[0]) < 0.05 and wv[-1] >= 0.95:
    c_title = "C   Persona changes wording, not ideas"
elif wv[-1] >= 0.95 and iv[-1] < 0.9:
    c_title = "C   Wording reaches human parity; ideas stay below it"
else:
    c_title = "C   Wording vs ideas"
ax.set_title(c_title, fontsize=10, loc="left", pad=24)

fig.suptitle("Figure 2 · AI proposal sets are less diverse and less evenly spread", fontsize=11.5)
save_fig(fig, "fig2_diversity")

# =============================== Figure 3A (figure3_regions.py) ====================
rng = np.random.RandomState(7)
fig, ax = plt.subplots(figsize=(6.8, 4.6))
HUM = draws.loc[draws.group == "Human", "eff_regions"].mean()
allvals = []
for ci, g in enumerate(GROUPS):
    vals = draws.loc[draws.group == g, "eff_regions"].to_numpy()
    allvals.append(vals)
    ax.boxplot(vals[np.isfinite(vals)], positions=[ci], widths=0.5, patch_artist=True, showfliers=False,
               medianprops=dict(color="black", lw=1.8), whiskerprops=dict(color=AC), capprops=dict(color=AC),
               boxprops=dict(facecolor=AC, alpha=0.30, edgecolor=AC))
    show = rng.choice(len(vals), min(120, len(vals)), replace=False)
    ax.scatter(ci + rng.uniform(-0.16, 0.16, len(show)), vals[show], s=10, color=AC, alpha=0.35, zorder=3, edgecolors="none")
    ax.scatter(ci, HUM, marker="D", s=90, color=HC, edgecolors="black", linewidths=0.6, zorder=5)
ax.axhline(HUM, color=HC, ls="--", lw=1.3, zorder=1)
ax.text(2.42, HUM + 0.06, f"human set = {HUM:.2f}", color=HC, fontsize=8, ha="right", va="bottom")
ax.set_xticks(range(3), CLABEL, fontsize=9)
ax.set_ylabel("effective number of literature regions occupied\n(inverse Simpson, of 12; higher = spread across more regions)", fontsize=8.6)
ax.set_title("A   AI concentrates in fewer literature regions than humans", fontsize=11, loc="left")
ymin = min(1.5, np.nanmin(np.concatenate(allvals)) - 0.2)
ax.set_ylim(ymin, max(5.6, HUM + 0.4))
ax.grid(axis="y", alpha=0.25)
ax.legend(handles=[Line2D([0], [0], marker="D", color="w", markerfacecolor=HC, markersize=9, label=f"human set (n={N}, mean of {ND:,} subsamples)"),
                   Line2D([0], [0], marker="s", color="w", markerfacecolor=AC, markersize=9, label=f"AI at n={N} ({ND:,}×)")],
          fontsize=8, loc="center left")
fig.tight_layout()
save_fig(fig, "fig3_regions")

# =============================== Figure 3B (core_edge_analysis.py) =================
ce = ce[np.isfinite(ce["miss_AI_mean_of_conditions"])].reset_index(drop=True)
x = ce["centroid_dist"].to_numpy()
y = 100 * ce["miss_AI_mean_of_conditions"].to_numpy()
rho, p = spearmanr(x, y)
fig = plt.figure(figsize=(9.2, 4.8))
gs = gridspec.GridSpec(2, 2, width_ratios=[1.85, 1.0], height_ratios=[1, 1], wspace=0.42, hspace=0.55, figure=fig)

ax = fig.add_subplot(gs[:, 0])
ax.scatter(x, y, c=y, cmap="Blues", vmin=0, vmax=100, s=14, edgecolors="black", linewidths=0.2, zorder=3)
z = np.polyfit(x, y, 1)
xs = np.linspace(x.min(), x.max(), 50)
ax.plot(xs, np.polyval(z, xs), color="#404040", ls="--", lw=1.2)
ax.set_xlabel("how distinctive a human idea is\n(distance from center of human idea space) →", fontsize=8.5)
ax.set_ylabel("% of equal-sized AI pools that MISS it →", fontsize=8.5)
pstr = "p < 0.001" if p < 0.001 else f"p = {p:.3f}"
core_miss = float(np.nanmean(y[np.array_split(np.argsort(-ce["local_density"].to_numpy()), 3)[0]]))
headline = ("AI reproduces the core, thins the distinctive edges" if core_miss < 20
            else "AI misses most human ideas, the distinctive edges most often")
ax.set_title(f"B   {headline}\n(Spearman ρ = {rho:+.2f}, {pstr}, n = {int(np.isfinite(y).sum())})", fontsize=10, loc="left")
ax.grid(alpha=0.2)
ax.set_ylim(-5, 105)
i_core, i_edge = np.argmin(x), np.argmax(x)
ax.annotate("core ideas:\nalways reproduced" if core_miss < 5 else "core ideas", xy=(x[i_core], y[i_core]), xytext=(0.03, 0.45), textcoords="axes fraction",
            fontsize=7.4, color=INK, arrowprops=dict(arrowstyle="->", color=INK, lw=0.8))
ax.annotate("distinctive edge ideas:\noften missed", xy=(x[i_edge], y[i_edge]), xytext=(0.66, 0.22),
            textcoords="axes fraction", fontsize=7.4, color=INK, arrowprops=dict(arrowstyle="->", color=INK, lw=0.8))

axT = fig.add_subplot(gs[0, 1])
ters = np.array_split(np.argsort(-ce["local_density"].to_numpy()), 3)
mt = [float(y[t].mean()) for t in ters]
axT.bar([0, 1, 2], mt, color=["#c6dbef", "#6baed6", "#08519c"])
for i, m in enumerate(mt):
    axT.text(i, m + 3, f"{m:.0f}%", ha="center", fontsize=7.5)
axT.set_xticks([0, 1, 2], ["core", "mid", "edge"], fontsize=7.3)
axT.set_ylim(0, max(85, max(mt) * 1.15))
axT.set_ylabel("% missed", fontsize=7.8)
axT.set_title("miss-rate by density tertile", fontsize=8)
axT.grid(axis="y", alpha=0.2)

axS = fig.add_subplot(gs[1, 1])
ho = [ces["groups"][g]["human_only_pct"] for g in GROUPS]
ao = [ces["groups"][g]["ai_only_pct"] for g in GROUPS]
ref = ces["groups"]["Human reference"]["human_only_pct"]
xx, w = np.arange(3), 0.36
axS.bar(xx - w / 2, ho, w, color=HC, label="human w/ no AI")
axS.bar(xx + w / 2, ao, w, color=AC, label="AI w/ no human")
axS.axhline(ref, color="#404040", ls="--", lw=1, label=f"~{ref:.0f}% chance")
for i, v in enumerate(ho):
    axS.text(i - w / 2, v + 0.6, f"{v:.0f}", ha="center", fontsize=6.6)
for i, v in enumerate(ao):
    axS.text(i + w / 2, v + 0.6, f"{v:.0f}", ha="center", fontsize=6.6)
axS.set_xticks(xx, ["indep", "seq", "pers"], fontsize=7)
axS.set_ylabel("% uncovered", fontsize=7.8)
near = all(abs(a - ref) <= 3 for a in ao)
axS.set_title("humans leave more uncovered\nground than AI" + (" (AI near chance)" if near else ""), fontsize=7.6)
axS.legend(fontsize=6, loc="upper center")
axS.grid(axis="y", alpha=0.2)
axS.set_ylim(0, max(max(ho), max(ao), ref, 12) * 1.5)
save_fig(fig, "fig3_core_edge")
