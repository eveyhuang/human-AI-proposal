# Updated NCEMS manuscript figures

Run: `ncems_20261123_full_seqreviews_v2`. Analysis: `ncems_20261124_complete_v3`.

Figures 1–4 follow the draft’s structure; Figure 5 adds component compression and review attention. BioLinkBERT remains primary; parallel SPECTER2 figures are robustness supplements. The original Word document and comments are unchanged.

All results are descriptive for observed outputs from one pooled call. No scientific audit was required; accepted measurements remain unverified. Missing generations are not interpreted as absent scientific components.

## fig1_study_design

Updated version of draft Figure 1. Human proposals are the targets of both human and AI review panels; generated proposals are not the review targets. All proposal conditions generate complete proposals directly. Independent and persona requests use batch generation; sequential proposals and focus-diverse review chains use dependent standard requests. Observed proposal yield is 178/207 and review yield 646/765. Measurements are accepted, unverified; scientific audits are not an analysis gate.

![fig1_study_design](fig1_study_design.png)

## fig2_proposal_diversity_biolinkbert

Updated draft Figure 2. A: matched-set mean pairwise cosine spread and Vendi q=1, expressed as AI/human ratios (1 = parity). B: integrated neighbor excess relative to a pooled same-size reference; its radius range and null are calibrated separately for each comparison, so bars are not on a universal clustering scale. C: exploratory wording diagnostic: pooled distinct bigrams within the first 128 lowercase regex word tokens of each P05 scientific abstract, with no cross-document bigrams; identical saved size-matching draws to A. This measures wording in reframed abstracts, not the original generated prose. Different models remain separate. Incomplete GPT sequential uses only four proposals; Claude independent has 22 and persona 14. No confidence intervals or significance tests are shown.

![fig2_proposal_diversity_biolinkbert](fig2_proposal_diversity_biolinkbert.png)

## fig3_literature_coverage_biolinkbert

Updated draft Figure 3. A: inverse Simpson effective number of occupied regions from the encoder-specific 12-region map of 39,538 articles; proposal regions are assigned using the nearest literature article. Points average the exact saved size-matching draws; thin ranges, when visible, show matching sensitivity, not uncertainty intervals. Red = human, blue = AI. B: the same nine held-out targets for each model; vertical offsets only separate overlapping binary markers. No regression or p-value treats these repeated targets as independent observations. C: misses using a disjoint human split C=6 (calibration), H=8 (reference), T=9 (test), an eight-proposal AI reference, and the 90th percentile C-to-H nearest-neighbor distance threshold. Right labels are AI miss counts. GPT sequential has fewer than eight outputs and is unsupported. The split and threshold are fixed; this geometric screen does not establish scientific equivalence. The sign of excess omission changes across encoders, so the old manuscript claim that AI misses the scientific periphery is not retained.

![fig3_literature_coverage_biolinkbert](fig3_literature_coverage_biolinkbert.png)

## fig4_reviews_scores_biolinkbert

Updated draft Figure 4. A: target-level matched AI/human appraisal-spread ratios. Boxes show target quartiles and 1.5-IQR whiskers; dots include every supported target, and black diamonds are exp(mean log ratio), with targets weighted equally. These boxes describe target heterogeneity, not confidence intervals. B: corresponding aggregate ratios for all substantive appraisals, strengths, and weaknesses; stance supports can differ (exact target IDs and counts in plotted_metric_rows.json), so this is not a paired stance-effect test. C: human and AI funding AUC computed on the same eligible targets in each row; target sets differ across rows. Gemini focus-diverse has two scored targets, both funded, so AUC is undefined. Structured scores are excluded from semantic embeddings. No significance claims or legacy AUC intervals are reused.

![fig4_reviews_scores_biolinkbert](fig4_reviews_scores_biolinkbert.png)

## fig5_components_attention_biolinkbert

New component panel. A: AI/human proposal spread conditional on the component being present, with matched proposal count n. B: reviewers substantively discussing each component among resolved applicable reviews of human proposals where P05 records that component as present; fractions are first computed within target and then averaged equally across available targets. T is the number of targets in each cell. Hypotheses are present in 16/23 human proposals; the other four components are present in all 23, and all five occur in every returned AI proposal. Missing requests and unresolved extractions are excluded from this conditional attention denominator, and scheduled/observed counts are saved in conditional_component_attention.json. Attention denotes a component-level substantive appraisal, not proof of accurate recognition, item recovery, or correctness. C: within-target AI/human appraisal spread conditional on the review component being present, averaged over supported targets T. Supports differ across components; colors do not establish significant differences between components. The generated AI proposals in A are not the proposals reviewed in B/C, so these panels do not estimate a causal pathway from generated-proposal compression to review attention. B is encoder-independent; it is repeated in the SPECTER2 supplement for reading convenience.

![fig5_components_attention_biolinkbert](fig5_components_attention_biolinkbert.png)

## fig2_proposal_diversity_specter2

Updated draft Figure 2. A: matched-set mean pairwise cosine spread and Vendi q=1, expressed as AI/human ratios (1 = parity). B: integrated neighbor excess relative to a pooled same-size reference; its radius range and null are calibrated separately for each comparison, so bars are not on a universal clustering scale. C: exploratory wording diagnostic: pooled distinct bigrams within the first 128 lowercase regex word tokens of each P05 scientific abstract, with no cross-document bigrams; identical saved size-matching draws to A. This measures wording in reframed abstracts, not the original generated prose. Different models remain separate. Incomplete GPT sequential uses only four proposals; Claude independent has 22 and persona 14. No confidence intervals or significance tests are shown.

![fig2_proposal_diversity_specter2](fig2_proposal_diversity_specter2.png)

## fig3_literature_coverage_specter2

Updated draft Figure 3. A: inverse Simpson effective number of occupied regions from the encoder-specific 12-region map of 39,538 articles; proposal regions are assigned using the nearest literature article. Points average the exact saved size-matching draws; thin ranges, when visible, show matching sensitivity, not uncertainty intervals. Red = human, blue = AI. B: the same nine held-out targets for each model; vertical offsets only separate overlapping binary markers. No regression or p-value treats these repeated targets as independent observations. C: misses using a disjoint human split C=6 (calibration), H=8 (reference), T=9 (test), an eight-proposal AI reference, and the 90th percentile C-to-H nearest-neighbor distance threshold. Right labels are AI miss counts. GPT sequential has fewer than eight outputs and is unsupported. The split and threshold are fixed; this geometric screen does not establish scientific equivalence. The sign of excess omission changes across encoders, so the old manuscript claim that AI misses the scientific periphery is not retained.

![fig3_literature_coverage_specter2](fig3_literature_coverage_specter2.png)

## fig4_reviews_scores_specter2

Updated draft Figure 4. A: target-level matched AI/human appraisal-spread ratios. Boxes show target quartiles and 1.5-IQR whiskers; dots include every supported target, and black diamonds are exp(mean log ratio), with targets weighted equally. These boxes describe target heterogeneity, not confidence intervals. B: corresponding aggregate ratios for all substantive appraisals, strengths, and weaknesses; stance supports can differ (exact target IDs and counts in plotted_metric_rows.json), so this is not a paired stance-effect test. C: human and AI funding AUC computed on the same eligible targets in each row; target sets differ across rows. Gemini focus-diverse has two scored targets, both funded, so AUC is undefined. Structured scores are excluded from semantic embeddings. No significance claims or legacy AUC intervals are reused.

![fig4_reviews_scores_specter2](fig4_reviews_scores_specter2.png)

## fig5_components_attention_specter2

New component panel. A: AI/human proposal spread conditional on the component being present, with matched proposal count n. B: reviewers substantively discussing each component among resolved applicable reviews of human proposals where P05 records that component as present; fractions are first computed within target and then averaged equally across available targets. T is the number of targets in each cell. Hypotheses are present in 16/23 human proposals; the other four components are present in all 23, and all five occur in every returned AI proposal. Missing requests and unresolved extractions are excluded from this conditional attention denominator, and scheduled/observed counts are saved in conditional_component_attention.json. Attention denotes a component-level substantive appraisal, not proof of accurate recognition, item recovery, or correctness. C: within-target AI/human appraisal spread conditional on the review component being present, averaged over supported targets T. Supports differ across components; colors do not establish significant differences between components. The generated AI proposals in A are not the proposals reviewed in B/C, so these panels do not estimate a causal pathway from generated-proposal compression to review attention. B is encoder-independent; it is repeated in the SPECTER2 supplement for reading convenience.

![fig5_components_attention_specter2](fig5_components_attention_specter2.png)

## literature_proposal_projection

Gray: fixed 39,538-article literature reference. Whole-proposal scientific abstracts projected onto literature-only PCA.
Axes are encoder-specific; 2D overlap is not equivalence or a diversity test. Incomplete generated cells remain incomplete.

![literature_proposal_projection](literature_proposal_projection.png)

## supplement_projection_diagnostics

Geometry diagnostics on the same 201 proposal abstracts. A: variance explained by the literature-only PCA in its own 39,538-article fitting corpus. B: fraction of centered NCEMS proposal variance retained by those same two axes. C: descriptive rank correlation across all proposal pairs between full-space cosine distance and projected Euclidean distance. Pair distances are dependent; no significance test is used. None of these quantities validates scientific similarity or establishes encoder superiority.

![supplement_projection_diagnostics](supplement_projection_diagnostics.png)

## Embedding interpretation

The two six-panel rows use different literature-fitted PCA bases and different learned geometries. Axes, scales, signs, and cluster boundaries are not interchangeable. The full-space metrics, rather than overlap on a 2D projection, determine the compression comparisons.

SPECTER2 was trained for scientific-document representations with citation-based training and task-specific adapters; this run uses its proximity adapter. BioLinkBERT was pretrained on linked PubMed documents, and here uses mean-pooled hidden states. Objective, training domain, dimension, and pooling all differ. Our complete-content weighted chunk pooling also extends SPECTER2 beyond its standard title-and-abstract example. A clearer-looking plot is not evidence that one encoder recovers scientific similarity more accurately.

Sources: [SPECTER2 model card](https://huggingface.co/allenai/specter2); [SciRepEval paper](https://arxiv.org/abs/2211.13308); [BioLinkBERT model card](https://huggingface.co/michiyasunaga/BioLinkBERT-large).

Diagnostics are saved in embedding_geometry_diagnostics.json. Compare the two encoders as a sensitivity analysis; neither these plots nor their agreement substitute for a task-specific similarity benchmark.
