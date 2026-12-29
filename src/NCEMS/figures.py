"""Render declared NCEMS result tables with support-aware captions."""
from __future__ import annotations

import json
from pathlib import Path
from .synthesis import _write_json
from .inference import support_hash


def build(synthesis_or_path, output_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    source = synthesis_or_path
    if isinstance(source, (str, Path)):
        path = Path(source)
        source = json.loads((path / "synthesis.json" if path.is_dir() else path).read_text())
    if not isinstance(source, dict) or "manifest" not in source:
        raise ValueError("Explicit NCEMS synthesis result required")
    out = Path(output_dir); out.mkdir(parents=True, exist_ok=True)
    artifacts = []
    def finish(fig, name, caption, status, input_rows):
        if source.get("manifest", {}).get("metadata", {}).get("fixture_only"):
            fig.suptitle("SYNTHETIC FIXTURE — test encoders, not experimental results", fontsize=11, color="#9b251d")
            caption = "SYNTHETIC FIXTURE — not experimental results.\n" + caption
        fig.tight_layout(rect=(0, .08, 1, 1))
        fig.text(.02, .015, caption, fontsize=8, ha="left", va="bottom", wrap=True)
        files = []
        for ext in ("png", "pdf"):
            path = out / (name + "." + ext); fig.savefig(path, dpi=160, bbox_inches="tight"); files.append(str(path.resolve()))
        plt.close(fig)
        artifacts.append({"name": name, "status": status, "files": files, "caption": caption,
                          "input_rows": len(input_rows), "input_hash": support_hash(input_rows)})
    def empty(ax, title, reason):
        ax.set_title(title); ax.axis("off"); ax.text(.5, .5, reason, ha="center", va="center", transform=ax.transAxes, wrap=True)
    def label(row):
        parts = [row.get("model", ""), row.get("condition", ""), row.get("component", ""), row.get("stance", "")]
        return " | ".join(str(p) for p in parts if p and p not in {"whole", "all"})
    rows = [r for r in source.get("metric_rows", []) if not r.get("target_uid")]
    encoders = sorted({r.get("encoder_key") for r in rows if r.get("encoder_key")}) or ["pending"]
    for encoder in encoders:
        for task in ("proposals", "reviews"):
            available = [r for r in rows if r.get("encoder_key") == encoder and r.get("task") == task and r.get("metric") == "spread" and r.get("stance") in {"whole", "all"}]
            good = [r for r in available if r.get("effect") is not None]
            fig, ax = plt.subplots(figsize=(11, max(4, len(good) * .24 + 1.5)))
            if good:
                positions = list(range(len(good))); ax.scatter([r["effect"] for r in good], positions, color="#237f8c", s=26)
                ax.set_yticks(positions); ax.set_yticklabels([label(r) for r in good], fontsize=8)
                ax.axvline(0, color="#888888", lw=1); ax.set_xlabel("log(AI / human) matched spread")
                ax.set_title(task.title() + " · whole and component spread · " + encoder)
                ax.spines[["top", "right"]].set_visible(False)
            else: empty(ax, task.title() + " spread · " + encoder, "Pending: no supported new-run spread estimates")
            counts = "Targets weighted equally; panel sizes recorded in tables." if task == "reviews" else "Matched proposal sets; membership and sizes recorded in tables."
            caption = "NCEMS pooled call. " + counts + " Descriptive effects; no population confidence intervals.\nAccepted, unverified measurements. Unsupported cells: " + str(len(available) - len(good)) + "."
            finish(fig, task + "_spread_" + encoder, caption, "supported" if good else "pending", available)
    for name, table, value, title in (("component_presence", "presence", "present_fraction_eligible", "Component presence"),
                                     ("review_attention", "attention", "attention_fraction", "Review attention")):
        available = [r for r in source.get(table, []) if r.get('task') == ('proposals' if table=='presence' else 'reviews')]
        # Show aggregated origin/condition/view means; keep full target denominators in tables.
        groups = {}
        for row in available:
            if row.get(value) is None or row.get("component") in {"whole", "all"} or row.get("stance") not in {"whole", "all"}: continue
            key = (row.get("origin"), row.get("model"), row.get("condition"), row.get("component"), row.get("stance"), row.get("encoder_key"))
            groups.setdefault(key, []).append(row[value])
        fig, ax = plt.subplots(figsize=(11, max(4, len(groups) * .22 + 1.5)))
        if groups:
            items = sorted(groups.items(), key=str)
            ax.barh(range(len(items)), [sum(v) / len(v) for _, v in items], color="#538c70")
            ax.set_yticks(range(len(items))); ax.set_yticklabels([" | ".join(str(v) for v in k if v) for k, _ in items], fontsize=7)
            ax.set_xlim(0, 1); ax.set_xlabel("Fraction of eligible sources with substantive representation"); ax.set_title(title)
        else: empty(ax, title, "Pending: component presence/attention tables unavailable")
        finish(fig, name, "NCEMS pooled call. Missing extraction is unresolved, not absent.\nReview target fractions are averaged equally; exact present/absent/unresolved denominators are retained in tables.", "supported" if groups else "pending", available)
    def selected_contrast(row):
        view = row.get("left_view", (None, None, None))
        if row.get("contrast_axis") == "component":
            return row.get("condition") in {"G-independent", "R-independent"} and view[2] in {"whole", "all"}
        return view[1] in {"whole", "all"}
    contrasts = [r for r in source.get("contrasts", []) if not r.get("target_uid") and r.get("metric") == "spread" and selected_contrast(r)]
    good = [r for r in contrasts if r.get("effect") is not None]
    fig, ax = plt.subplots(figsize=(12, max(4, len(good) * .25 + 1.5)))
    if good:
        ax.scatter([r["effect"] for r in good], range(len(good)), color="#ae6b32")
        def contrast_label(row):
            axis = row.get("contrast_axis")
            if axis == "condition": contrast = row["contrast"]
            else:
                position = 1 if axis == "component" else 2
                contrast = row.get("condition", "") + ": " + row["left_view"][position] + " minus " + row["right_view"][position]
            return str(row.get("model")) + " | " + contrast + " | " + row.get("encoder_key", "")
        ax.set_yticks(range(len(good))); ax.set_yticklabels([contrast_label(r) for r in good], fontsize=7)
        if max(abs(r["effect"]) for r in good) < .05:
            ax.set_xlim(-.05, .05)  # do not magnify numerical noise into apparent effects
        ax.axvline(0, lw=1, color="#888888"); ax.set_xlabel("Difference in matched log spread effects"); ax.set_title("Direct contrasts on common support")
    else: empty(ax, "Direct contrasts on common support", "Pending: paired condition/component/stance support unavailable")
    finish(fig, "direct_contrasts", "Whole-view condition/stance contrasts and independent-condition component contrasts; full contrasts retained in tables.\nSame human sources and corresponding generated slots or source IDs. Targets paired before averaging; descriptive effects.", "supported" if good else "pending", contrasts)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    coverage = source.get("coverage", []); good_cov = [r for r in coverage if r.get('encoder_key')=='biolinkbert' and r.get('component')=='whole' and r.get("peripherality") is not None and r.get("excess_omission") is not None]
    if good_cov:
        axes[0].scatter([r["peripherality"] for r in good_cov], [r["excess_omission"] for r in good_cov]); axes[0].set_xlabel("Peripherality from calibration set"); axes[0].set_ylabel("AI minus human geometric omission"); axes[0].set_title("Exploratory geometric coverage")
    else: empty(axes[0], "Geometric coverage", "Pending: disjoint partition / threshold results unavailable")
    scores = source.get("outcome_summary", []); good_scores = [r for r in scores if r.get("auc_difference") is not None]
    if good_scores:
        axes[1].barh(range(len(good_scores)), [r["auc_difference"] for r in good_scores]); axes[1].set_yticks(range(len(good_scores))); axes[1].set_yticklabels([label(r) for r in good_scores], fontsize=7); axes[1].set_xlabel("AI minus human funding AUC"); axes[1].set_title("Matched scored panels")
    else: empty(axes[1], "Scored panels / funding", "Pending: verified score anchors and both-class matched targets required")
    finish(fig, "coverage_scores", "Coverage panel: BioLinkBERT whole-proposal abstracts only; geometric screening, not validated scientific equivalence.\nFunding analyses are exploratory and institution-dependent; scores remain separate from appraisal embeddings.", "supported" if good_cov or good_scores else "pending", good_cov + scores)
    robust = source.get("encoder_robustness", []); good_robust = [r for r in robust if r.get("status") == "supported_same_support" and r.get("metric") == "spread"]
    fig, ax = plt.subplots(figsize=(6, 5))
    if good_robust:
        ax.scatter([r["primary_effect"] for r in good_robust], [r["robustness_effect"] for r in good_robust], color="#75539a")
        ax.axvline(0, color="#bbbbbb", lw=1); ax.axhline(0, color="#bbbbbb", lw=1)
        ax.set_xlabel("BioLinkBERT log spread effect"); ax.set_ylabel("SPECTER2 log spread effect"); ax.set_title("Encoder robustness · identical support")
    else: empty(ax, "Encoder robustness", "Pending: both encoders on identical supported IDs")
    finish(fig, "encoder_robustness", "Separate vector spaces; identical supported IDs only.\nAgreement concerns effect direction and magnitude, not identical raw metric scales.", "supported" if good_robust else "pending", robust)
    from .summary_figures import build as build_summary
    build_summary(source,finish)
    from .literature_figures import build as build_literature
    build_literature(source,finish)
    manifest = {"schema_version": "ncems_figures_v1", "input_hash": support_hash(source), "artifacts": artifacts}
    _write_json(out / "figure_manifest.json", manifest)
    return manifest
