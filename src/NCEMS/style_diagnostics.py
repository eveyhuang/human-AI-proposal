"""Post-hoc surface-style diagnostics on the exact P05 whole-proposal texts.

No provider calls. Classification measures source separability; cross-fitted
linear adjustment is a sensitivity analysis, not identification of pure style.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import balanced_accuracy_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .pooled_figures import _array_records

VERSION = "style_diagnostics_20261130"
CONDITIONS = ("G-independent", "G-sequential-different", "G-persona")
LABELS = ("Independent", "Sequential", "Persona")
FEATURES = ("char_len", "word_count", "sentence_count", "avg_sentence_len",
            "type_token_ratio", "comma_rate", "digit_rate", "uppercase_rate")
FEATURE_SETS = {"all_8": FEATURES, "length_only": FEATURES[:3],
                "without_length_counts": FEATURES[3:]}
SEEDS = tuple(range(42, 52))


def surface_features(text):
    """Exact eight-feature definition retained from proposal_comparison.py.

    These are surface proxies, NOT content-free style measurements. In
    particular, TTR depends on length, digits on detail, capitals on acronyms.
    """
    words = re.findall(r"\b\w+\b", text)
    ns = max(len([s for s in re.split(r"[.!?]+", text) if s.strip()]), 1)
    nw, nc = max(len(words), 1), max(len(text), 1)
    return dict(zip(FEATURES, (len(text), len(words), ns, len(words) / ns,
        len(set(w.lower() for w in words)) / nw, text.count(",") / nw,
        sum(c.isdigit() for c in text) / nc, sum(c.isupper() for c in text) / nc)))


def adjusted_vectors(features, vectors, strata, seed=42, alpha=10.):
    """Remove only out-of-fold predicted deviations from the training mean.

    Each fold's scaler and Ridge model see training sources only. Preserve the
    mean embedding, then unit-normalize for cosine/Vendi. Source labels are
    used solely to stratify splits, never as regression predictors.
    """
    out = np.empty_like(vectors); folds = np.empty(len(vectors), dtype=int)
    predicted = np.empty_like(vectors); baseline = np.empty_like(vectors)
    for fold, (tr, te) in enumerate(StratifiedKFold(5, shuffle=True, random_state=seed).split(features, strata)):
        model = make_pipeline(StandardScaler(), Ridge(alpha=alpha))
        model.fit(features[tr], vectors[tr])
        predicted[te] = model.predict(features[te])
        baseline[te] = vectors[tr].mean(axis=0)
        out[te] = vectors[te] - predicted[te] + baseline[te]
        folds[te] = fold
    norms = np.linalg.norm(out, axis=1)
    assert np.isfinite(out).all() and np.all(norms > 0)
    # Positive means the measured features improve prediction over fold means.
    r2 = 1 - np.square(vectors - predicted).sum() / np.square(vectors - baseline).sum()
    return out / norms[:, None], folds, float(r2)


def panel_ratios(vectors, ids, registry):
    """Reuse every archived main-figure panel; never resample or change support."""
    index = {uid: i for i, uid in enumerate(ids)}; output = {}
    for condition in CONDITIONS:
        reg = registry[f"proposal|{condition}|whole"]
        h = vectors[[index[i] for i in reg["human_ids"]]]
        a = vectors[[index[i] for i in reg["ai_pool_ids"]]]
        panels = np.asarray(reg["ai_panel_indices"], dtype=int)
        n = len(h); ii, jj = np.triu_indices(n, 1)
        hg, ag = h @ h.T, a @ a.T
        spread_h = (1 - np.clip(hg, -1, 1))[ii, jj].mean()
        spread_a = (1 - np.clip(ag, -1, 1))[panels[:, ii], panels[:, jj]].mean(axis=1)
        def vendi(g):
            w = np.linalg.eigvalsh(g / n)
            return np.exp(-np.sum(np.where(w > 1e-12, w * np.log(np.maximum(w, 1e-12)), 0), axis=-1))
        output[(condition, "spread")] = spread_a / spread_h
        output[(condition, "vendi")] = vendi(ag[panels[:, :, None], panels[:, None, :]]) / vendi(hg)
    return output


def _digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def build(prepared_base, result_dir):
    prepared_base, result_dir = Path(prepared_base), Path(result_dir)
    out = result_dir / VERSION; out.mkdir(parents=True, exist_ok=True)
    reg_path = result_dir / "main_figures_pooled/sampling_registry.json"
    registry = json.loads(reg_path.read_text())
    conditions = {}; human_ids = None
    for cond in CONDITIONS:
        reg = registry[f"proposal|{cond}|whole"]
        h = set(reg["human_ids"])
        if human_ids is None: human_ids = h
        assert human_ids == h
        for uid in reg["ai_pool_ids"]:
            assert uid not in conditions and uid not in h
            conditions[uid] = cond
    conditions.update({uid: "Human" for uid in human_ids})
    rep_path = prepared_base / "biolinkbert/proposals/representations.json"
    reps = {r["sample_uid"]: r for r in _array_records(rep_path)
            if r["component"] == "whole" and r["stance"] == "whole"}
    assert set(reps) == set(conditions)
    ids = sorted(reps); feature_rows = []
    for uid in ids:
        r = reps[uid]
        assert r["representation"] == "scientific_abstract_v1" and r["text"].strip()
        original = "\n\n".join(s["text"] for s in r["source_sections"] if s.get("text"))
        assert original.strip()
        for representation, text in (("source_sections", original), ("p05_abstract", r["text"])):
            feature_rows.append({"sample_uid": uid, "condition": conditions[uid],
                "is_ai": int(uid not in human_ids), "representation": representation,
                "text_sha256": hashlib.sha256(text.encode()).hexdigest(), **surface_features(text)})
    features = pd.DataFrame(feature_rows)
    features.to_csv(out / "features_by_source.csv", index=False)
    # Stable IDs ensure paired original/P05 comparisons use the same CV splits.
    classification, predictions, coef = [], [], []
    for representation in ("source_sections", "p05_abstract"):
        rep = features[features.representation == representation].set_index("sample_uid").loc[ids]
        for subset in ("All AI", *CONDITIONS):
            frame = rep if subset == "All AI" else rep[rep.condition.isin(["Human", subset])]
            y = frame.is_ai.to_numpy()
            for fset, cols in FEATURE_SETS.items():
                x = frame[list(cols)].to_numpy()
                for seed in SEEDS:
                    pred = np.empty(len(y)); folds = np.empty(len(y), dtype=int)
                    for fold, (tr, te) in enumerate(StratifiedKFold(5, shuffle=True, random_state=seed).split(x, y)):
                        model = make_pipeline(StandardScaler(), LogisticRegression(C=1., class_weight="balanced", max_iter=5000))
                        model.fit(x[tr], y[tr]); pred[te] = model.predict_proba(x[te])[:, 1]; folds[te] = fold
                        if representation == "p05_abstract" and subset == "All AI" and fset == "all_8":
                            coef.extend({"seed": seed, "fold": fold, "feature": f, "coefficient": float(c)}
                                        for f, c in zip(cols, model[-1].coef_[0]))
                    classification.append({"representation": representation, "subset": subset, "feature_set": fset,
                        "seed": seed, "n_human": int(sum(y == 0)), "n_ai": int(sum(y == 1)),
                        "auc": roc_auc_score(y, pred), "balanced_accuracy": balanced_accuracy_score(y, pred >= .5)})
                    predictions.extend({"sample_uid": uid, "representation": representation, "subset": subset,
                        "feature_set": fset, "seed": seed, "fold": int(fold), "is_ai": int(yi), "probability_ai": float(pi)}
                        for uid, fold, yi, pi in zip(frame.index, folds, y, pred))
    pd.DataFrame(classification).to_csv(out / "classification_by_split.csv", index=False)
    pd.DataFrame(predictions).to_csv(out / "classification_predictions.csv", index=False)
    pd.DataFrame(coef).to_csv(out / "classifier_coefficients.csv", index=False)
    clf = pd.DataFrame(classification)
    summary = clf.groupby(["representation", "subset", "feature_set"]).agg(
        auc_mean=("auc", "mean"), auc_min=("auc", "min"), auc_max=("auc", "max"),
        balanced_accuracy_mean=("balanced_accuracy", "mean"), n_human=("n_human", "first"), n_ai=("n_ai", "first")).reset_index()
    summary.to_csv(out / "classification_summary.csv", index=False)
    p05 = features[features.representation == "p05_abstract"].set_index("sample_uid").loc[ids]
    descriptors = []
    for cond in ("All AI", *CONDITIONS):
        h = p05[p05.is_ai == 0]; a = p05[p05.is_ai == 1] if cond == "All AI" else p05[p05.condition == cond]
        for f in FEATURES:
            sd = np.sqrt(((len(h)-1)*h[f].var()+(len(a)-1)*a[f].var())/(len(h)+len(a)-2))
            descriptors.append({"condition": cond, "feature": f, "human_mean": h[f].mean(), "ai_mean": a[f].mean(),
                "human_median": h[f].median(), "ai_median": a[f].median(), "standardized_mean_difference": (a[f].mean()-h[f].mean())/sd if sd else 0.})
    pd.DataFrame(descriptors).to_csv(out / "p05_feature_differences.csv", index=False)
    adjustments, fold_records, arrays = [], [], {}
    fingerprints = {str(p): _digest(p) for p in (rep_path, reg_path)}
    # Fixed sensitivity grid; no choice based on which adjustment closes a gap.
    configs = [("all_8", 10., seed) for seed in SEEDS[:5]]
    configs += [("all_8", alpha, 42) for alpha in (1., 100.)]
    configs += [("length_only", 10., seed) for seed in SEEDS[:5]]
    for encoder in ("biolinkbert", "specter2"):
        ep = prepared_base / encoder / "proposals/embeddings.json"
        other_reps = {r["sample_uid"]: r["text"] for r in _array_records(prepared_base / encoder / "proposals/representations.json")
                      if r["component"] == "whole" and r["stance"] == "whole"}
        assert other_reps == {uid: r["text"] for uid, r in reps.items()}
        emb = {r["sample_uid"]: r for r in _array_records(ep) if r["component"] == "whole" and r["stance"] == "whole"}
        assert set(emb) == set(ids)
        for uid in ids:
            assert emb[uid]["measurement_hash"] == reps[uid]["measurement_hash"]
        e = np.asarray([emb[uid]["vector"] for uid in ids], dtype=float)
        e /= np.linalg.norm(e, axis=1)[:, None]; fingerprints[str(ep)] = _digest(ep)
        jobs = [("unadjusted", None, None, e, None)]
        for fset, alpha, seed in configs:
            adjusted, folds, r2 = adjusted_vectors(p05[list(FEATURE_SETS[fset])].to_numpy(), e, p05.condition, seed, alpha)
            jobs.append((fset, alpha, seed, adjusted, r2))
            fold_records.extend({"encoder": encoder, "feature_set": fset, "alpha": alpha, "seed": seed,
                "sample_uid": uid, "fold": int(fold)} for uid, fold in zip(ids, folds))
        for fset, alpha, seed, vec, r2 in jobs:
            for (cond, metric), values in panel_ratios(vec, ids, registry).items():
                key = f"{encoder}|{fset}|{alpha}|{seed}|{cond}|{metric}"; arrays[key] = values
                adjustments.append({"encoder": encoder, "feature_set": fset, "alpha": alpha, "seed": seed,
                    "condition": cond, "metric": metric, "ratio_mean": float(values.mean()),
                    "subsample_p025": float(np.quantile(values, .025)), "subsample_p975": float(np.quantile(values, .975)),
                    "crossfit_prediction_r2": r2})
    pd.DataFrame(adjustments).to_csv(out / "diversity_sensitivity.csv", index=False)
    pd.DataFrame(fold_records).to_csv(out / "adjustment_folds.csv", index=False)
    np.savez_compressed(out / "matched_panel_ratios.npz", **arrays)
    main_path = result_dir / "main_figures_pooled/pooled_results.json"
    matched = 0
    for row in json.loads(main_path.read_text())["proposals"]:
        if row["component"] != "whole": continue
        for metric in ("spread", "vendi"):
            key = f"{row['encoder_key']}|unadjusted|None|None|{row['condition']}|{metric}"
            np.testing.assert_allclose(arrays[key], row[metric]["draws"], rtol=1e-10, atol=1e-12)
            matched += len(arrays[key])
    fingerprints[str(main_path)] = _digest(main_path)
    manifest = {"version": VERSION, "post_hoc": True, "n_human": len(human_ids), "n_ai": len(ids)-len(human_ids),
        "classification": "5-fold OOF logistic regression, C=1, balanced classes, train-fold scaling; 10 fixed seeds; no p-values",
        "adjustment": "5-fold cross-fitted Ridge on P05 surface features, preserve train mean then unit normalize; all 8 and length-only alpha=10 across 5 seeds; all-8 alpha=1/100 seed=42 sensitivity",
        "interpretation": "Source-origin separability is not pure style or proof of a diversity confound. Adjustment can also remove content correlated with surface features. CV split ranges and panel subsampling ranges are not population confidence intervals. Sequential outputs are dependent; these are within-corpus diagnostics, not held-out-chain or held-out-model validation.",
        "features": FEATURE_SETS, "classification_seeds": SEEDS, "input_sha256": fingerprints}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    (out / "validation.json").write_text(json.dumps({"original_draw_metrics_reproduced": matched,
        "identical_text_and_measurement_hash_across_encoders": True, "matched_source_ids": len(ids),
        "classification_fold_scaling": "train only", "adjustment_fold_scaling_and_fit": "train only"}, indent=2)+"\n")
    render(out)
    write_findings(out)
    return {"output": str(out), "n_human": len(human_ids), "n_ai": len(ids)-len(human_ids), "classification_rows": len(classification), "sensitivity_rows": len(adjustments)}


def render(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out = Path(out)
    clf = pd.read_csv(out / "classification_summary.csv")
    div = pd.read_csv(out / "diversity_sensitivity.csv")
    fig, axes = plt.subplots(2, 2, figsize=(11.8, 8.3))
    colors = ("#69737e", "#167c80")
    ax = axes[0, 0]
    for j, (rep, label) in enumerate((("source_sections", "Original source sections"), ("p05_abstract", "P05 scientific abstract"))):
        rows = clf[(clf.representation == rep) & (clf.feature_set == "all_8")].set_index("subset").loc[list(CONDITIONS)]
        y = rows.auc_mean.to_numpy(); x = np.arange(3)+(j-.5)*.23
        ax.errorbar(x, y, yerr=np.stack([y-rows.auc_min, rows.auc_max-y]), fmt="o", capsize=3, color=colors[j], label=label)
    ax.axhline(.5, color="gray", ls="--", lw=1); ax.set_ylim(.35, 1.03)
    ax.set_xticks(range(3), LABELS); ax.set_ylabel("Held-out AUROC"); ax.set_title("A  Can surface features identify source?", loc="left", fontsize=11)
    ax.legend(fontsize=8, loc="lower right")
    ax = axes[0, 1]
    rows = clf[(clf.representation == "p05_abstract") & (clf.subset == "All AI")].set_index("feature_set").loc[list(FEATURE_SETS)]
    y = rows.auc_mean.to_numpy()
    ax.errorbar(range(3), y, yerr=np.stack([y-rows.auc_min, rows.auc_max-y]), fmt="o", capsize=4, color=colors[1])
    for i, value in enumerate(y): ax.text(i, value+.045, f"{value:.2f}", ha="center", fontsize=10)
    ax.axhline(.5, color="gray", ls="--", lw=1); ax.set_ylim(.35, 1.08)
    ax.set_xticks(range(3), ["All 8 features", "Length counts\nonly", "Without length\ncounts"])
    ax.set_ylabel("Held-out AUROC"); ax.set_title("B  P05 source discrimination: all AI pooled", loc="left", fontsize=11)
    for ax, enc, title in zip(axes[1], ("biolinkbert", "specter2"), ("C  BioLinkBERT", "D  SPECTER2")):
        d = div[(div.encoder == enc) & (div.metric == "spread")]
        for j, (fset, label, color) in enumerate((("unadjusted", "Unadjusted", "#222222"), ("length_only", "Length-adjusted", "#b57829"), ("all_8", "8-feature-adjusted", "#167c80"))):
            sub = d[d.feature_set == fset]
            if fset != "unadjusted": sub = sub[sub.alpha == 10.]
            groups = sub.groupby("condition").ratio_mean
            y = groups.mean().reindex(CONDITIONS).to_numpy(); lo = groups.min().reindex(CONDITIONS).to_numpy(); hi = groups.max().reindex(CONDITIONS).to_numpy()
            ax.errorbar(np.arange(3)+(j-1)*.18, y, yerr=np.stack([y-lo, hi-y]), fmt="o-", lw=1, capsize=3, color=color, label=label)
        ax.axhline(1, ls="--", color="gray", lw=1); ax.set_ylim(.2, 1.12)
        ax.set_xticks(range(3), LABELS); ax.set_ylabel("Mean matched semantic spread AI / human")
        ax.set_title(title+": adjustment sensitivity", loc="left", fontsize=11)
    axes[1, 0].legend(fontsize=8, loc="lower right")
    fig.suptitle("NCEMS: surface differences and whole-proposal diversity", fontsize=14)
    fig.text(.5, .025, "Points average fixed CV splits; bars show split ranges, not confidence intervals.\n"
             "Diversity reuses 1,000 matched n=23 panels. Adjustment is exploratory and can remove content-associated variation.", ha="center", fontsize=9)
    fig.tight_layout(rect=(0, .075, 1, .96))
    for ext in ("png", "pdf", "svg"):
        fig.savefig(out / f"style_diagnostics.{ext}", dpi=180)
    plt.close(fig)
    return str(out / "style_diagnostics.png")


def write_findings(out):
    out = Path(out)
    clf = pd.read_csv(out / "classification_summary.csv")
    div = pd.read_csv(out / "diversity_sensitivity.csv")
    lines = ["# NCEMS P05 surface-style diagnostic (November 30, 2026)", "",
        "Post-hoc local analysis of the exact scientific abstracts used for whole-proposal embeddings: 23 human-origin and 178 AI-origin proposals. AI is pooled across GPT, Claude and Gemini. The three pools contain 68 independent, 50 sequential and 60 persona outputs. No provider calls or new embeddings.", "",
        "## Historical analysis", "",
        "The old eight-feature classifier survives in `src/proposal_comparison.py` (simple_style_features and style_classifier_permutation), but was not called by the current NCEMS notebooks. Historical saved original/rephrased AUROCs are 0.986/0.653 for baseline, 1.000/0.731 for one_at_a_time and 0.999/0.573 for persona. These are older generation conditions and corpora, not estimates for the new experiment. A separate archived 18-feature baseline-minimal analysis reported AUROC 0.521 and permutation p=0.4496; the archive explicitly says that proposed style-residualized embedding analyses were not rendered. The v2 plan retained lexical controls and original/rephrased sensitivity language, but did not establish universal style removal.", "",
        "## Source discrimination", "",
        "Features reproduce the legacy eight definitions: character, word and sentence counts; mean sentence length; type/token ratio; comma, digit and uppercase rates. Five-fold out-of-fold logistic regression, train-fold scaling, C=1 and balanced class weights; ten fixed split seeds 42–51. Original source sections and P05 abstracts are compared on the same source IDs and folds. Class balancing is an explicit change from the legacy helper. No topic vocabulary, model names, titles or origin labels are added as features. The original-text comparator joins the source sections supplied to P05; differing source formats/lengths remain part of that comparator.", "",
        "| Source pool | Original-section AUROC | P05 AUROC | P05 balanced accuracy |", "|---|---:|---:|---:|"]
    for subset, label in (("All AI", "All AI"), *zip(CONDITIONS, LABELS)):
        a = clf[(clf.subset == subset) & (clf.feature_set == "all_8")].set_index("representation")
        lines.append(f"| {label} | {a.loc['source_sections','auc_mean']:.3f} | {a.loc['p05_abstract','auc_mean']:.3f} | {a.loc['p05_abstract','balanced_accuracy_mean']:.3f} |")
    a = clf[(clf.subset == "All AI") & (clf.representation == "p05_abstract")].set_index("feature_set")
    lines.extend(["", f"P05 length-count-only AUROC is {a.loc['length_only','auc_mean']:.3f}; omitting the three length counts gives {a.loc['without_length_counts','auc_mean']:.3f}. The latter is not length-independent: sentence length and type/token ratio still depend on length. AUROC 0.5 is chance ranking; AUROC is not percent accuracy. Split ranges are saved in classification_summary.csv and plotted; they are not population confidence intervals.", "",
        "P05 abstracts are produced by a common extraction model for both source groups. The target is original proposal source, not the literal author of the rewritten abstract. Surface differences may reflect numbers, scientific terminology, entity density or the extractor's response to different source content. Strong discrimination is therefore evidence of remaining surface differences, not proof of a pure stylistic confound.", "",
        "## Does surface adjustment remove the diversity gap?", "",
        "Fit five-fold cross-fitted Ridge from standardized P05 features to normalized embeddings, without source labels as predictors. For each held-out source: adjusted vector = original vector − predicted vector + training-fold mean; then normalize. Use alpha=10 across five split seeds 42–46 for all eight features and separately for length counts. Also retain all-eight alpha=1 and 100 at seed 42. Nothing is selected based on closing the diversity gap. Reuse every one of the main figures' 1,000 size-23 AI panels against the same 23 humans. Both cosine spread and Vendi are recomputed; original draw values are verified against the main-figure artifacts.", "",
        "| Encoder | Condition | Original spread AI/H | Length-adjusted | Eight-feature-adjusted | Original Vendi AI/H | Eight-feature-adjusted Vendi |", "|---|---|---:|---:|---:|---:|---:|"])
    for enc, name in (("biolinkbert", "BioLinkBERT"), ("specter2", "SPECTER2")):
        for cond, label in zip(CONDITIONS, LABELS):
            rows = div[(div.encoder == enc) & (div.condition == cond)]
            def value(fset, metric):
                r = rows[(rows.feature_set == fset) & (rows.metric == metric)]
                if fset != "unadjusted": r = r[r.alpha == 10.]
                return r.ratio_mean.mean()
            lines.append(f"| {name} | {label} | {value('unadjusted','spread'):.3f} | {value('length_only','spread'):.3f} | {value('all_8','spread'):.3f} | {value('unadjusted','vendi'):.3f} | {value('all_8','vendi'):.3f} |")
    lines.extend(["", "Lower AI spread and Vendi remain after these measured-surface adjustments. This check does not explain away the diversity gap. It also does not establish that all style effects have been removed: a linear surface-feature adjustment is incomplete and can subtract genuine scientific variation correlated with the features. The adjusted estimates are sensitivity results, not replacements for the primary semantic measurements.", "",
        "CV folds split proposals within the observed corpus. Sequential chains can cross folds; there is no held-out-chain, held-out-author, held-out-call or held-out-model generalization claim. No inferential permutation p-values are added. Classification split ranges, adjustment split ranges and matched-panel subsampling ranges are different quantities; none is a population confidence interval.", "",
        "## Artifacts and reproduction", "",
        "Notebook 05 executes this diagnostic after pooled main-figure sampling is built. Module: `src/NCEMS/style_diagnostics.py`. CSVs retain source-level features, every out-of-fold probability, classifier coefficients, split summaries, feature differences, adjustment fold membership and diversity sensitivity. `matched_panel_ratios.npz` retains all adjusted panel ratios; `manifest.json` records input SHA256 hashes and settings; `validation.json` records exact main-result reproduction. Figure is exported as PNG/PDF/SVG.", "",
        "Train-fold preprocessing follows the [scikit-learn leakage guidance](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage).", ""])
    (out / "findings.md").write_text("\n".join(lines))
