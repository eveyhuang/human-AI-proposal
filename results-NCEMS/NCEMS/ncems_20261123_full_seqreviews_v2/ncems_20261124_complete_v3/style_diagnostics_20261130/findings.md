# NCEMS P05 surface-style diagnostic (November 30, 2026)

Post-hoc local analysis of the exact scientific abstracts used for whole-proposal embeddings: 23 human-origin and 178 AI-origin proposals. AI is pooled across GPT, Claude and Gemini. The three pools contain 68 independent, 50 sequential and 60 persona outputs. No provider calls or new embeddings.

## Historical analysis

The old eight-feature classifier survives in `src/proposal_comparison.py` (simple_style_features and style_classifier_permutation), but was not called by the current NCEMS notebooks. Historical saved original/rephrased AUROCs are 0.986/0.653 for baseline, 1.000/0.731 for one_at_a_time and 0.999/0.573 for persona. These are older generation conditions and corpora, not estimates for the new experiment. A separate archived 18-feature baseline-minimal analysis reported AUROC 0.521 and permutation p=0.4496; the archive explicitly says that proposed style-residualized embedding analyses were not rendered. The v2 plan retained lexical controls and original/rephrased sensitivity language, but did not establish universal style removal.

## Source discrimination

Features reproduce the legacy eight definitions: character, word and sentence counts; mean sentence length; type/token ratio; comma, digit and uppercase rates. Five-fold out-of-fold logistic regression, train-fold scaling, C=1 and balanced class weights; ten fixed split seeds 42–51. Original source sections and P05 abstracts are compared on the same source IDs and folds. Class balancing is an explicit change from the legacy helper. No topic vocabulary, model names, titles or origin labels are added as features. The original-text comparator joins the source sections supplied to P05; differing source formats/lengths remain part of that comparator.

| Source pool | Original-section AUROC | P05 AUROC | P05 balanced accuracy |
|---|---:|---:|---:|
| All AI | 0.962 | 0.909 | 0.811 |
| Independent | 0.963 | 0.924 | 0.824 |
| Sequential | 0.973 | 0.915 | 0.816 |
| Persona | 0.963 | 0.917 | 0.826 |

P05 length-count-only AUROC is 0.798; omitting the three length counts gives 0.836. The latter is not length-independent: sentence length and type/token ratio still depend on length. AUROC 0.5 is chance ranking; AUROC is not percent accuracy. Split ranges are saved in classification_summary.csv and plotted; they are not population confidence intervals.

P05 abstracts are produced by a common extraction model for both source groups. The target is original proposal source, not the literal author of the rewritten abstract. Surface differences may reflect numbers, scientific terminology, entity density or the extractor's response to different source content. Strong discrimination is therefore evidence of remaining surface differences, not proof of a pure stylistic confound.

## Does surface adjustment remove the diversity gap?

Fit five-fold cross-fitted Ridge from standardized P05 features to normalized embeddings, without source labels as predictors. For each held-out source: adjusted vector = original vector − predicted vector + training-fold mean; then normalize. Use alpha=10 across five split seeds 42–46 for all eight features and separately for length counts. Also retain all-eight alpha=1 and 100 at seed 42. Nothing is selected based on closing the diversity gap. Reuse every one of the main figures' 1,000 size-23 AI panels against the same 23 humans. Both cosine spread and Vendi are recomputed; original draw values are verified against the main-figure artifacts.

| Encoder | Condition | Original spread AI/H | Length-adjusted | Eight-feature-adjusted | Original Vendi AI/H | Eight-feature-adjusted Vendi |
|---|---|---:|---:|---:|---:|---:|
| BioLinkBERT | Independent | 0.468 | 0.461 | 0.415 | 0.855 | 0.839 |
| BioLinkBERT | Sequential | 0.826 | 0.785 | 0.730 | 0.951 | 0.927 |
| BioLinkBERT | Persona | 0.724 | 0.693 | 0.647 | 0.925 | 0.903 |
| SPECTER2 | Independent | 0.347 | 0.354 | 0.340 | 0.719 | 0.709 |
| SPECTER2 | Sequential | 0.735 | 0.727 | 0.708 | 0.883 | 0.868 |
| SPECTER2 | Persona | 0.708 | 0.698 | 0.664 | 0.867 | 0.844 |

Lower AI spread and Vendi remain after these measured-surface adjustments. This check does not explain away the diversity gap. It also does not establish that all style effects have been removed: a linear surface-feature adjustment is incomplete and can subtract genuine scientific variation correlated with the features. The adjusted estimates are sensitivity results, not replacements for the primary semantic measurements.

CV folds split proposals within the observed corpus. Sequential chains can cross folds; there is no held-out-chain, held-out-author, held-out-call or held-out-model generalization claim. No inferential permutation p-values are added. Classification split ranges, adjustment split ranges and matched-panel subsampling ranges are different quantities; none is a population confidence interval.

## Artifacts and reproduction

Notebook 05 executes this diagnostic after pooled main-figure sampling is built. Module: `src/NCEMS/style_diagnostics.py`. CSVs retain source-level features, every out-of-fold probability, classifier coefficients, split summaries, feature differences, adjustment fold membership and diversity sensitivity. `matched_panel_ratios.npz` retains all adjusted panel ratios; `manifest.json` records input SHA256 hashes and settings; `validation.json` records exact main-result reproduction. Figure is exported as PNG/PDF/SVG.

Train-fold preprocessing follows the [scikit-learn leakage guidance](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage).
