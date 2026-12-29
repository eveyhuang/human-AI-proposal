# Pooled NCEMS main figures

Analysis: `ncems_20261124_complete_v3`. Seed: 42.

**Reporting decision, December 9, 2026: SPECTER2 is primary; BioLinkBERT is robustness. Main literature results use archived BERTopic article labels with current encoder-specific retrieval. This retrospective user decision leaves frozen execution provenance and descriptive inference unchanged.**

Start with [main SPECTER2 packet](NCEMS_main_figures.pdf) and [BioLinkBERT robustness packet](NCEMS_robustness_biolinkbert.pdf). Unsuffixed Fig1–Fig5 are the main figures. Main Figure 3 includes all 23 human targets; FigS1 retains the held-out analysis.

These pooled main figures supersede the model-separated manuscript figures for presentation. Existing per-model results remain unchanged as supplements. Pooling means uniform selection of available outputs, not equal-model weighting. Proposal pools are 68/50/60; sequential contains only four GPT outputs. The analysis describes the observed mixture, and condition differences also reflect differing model shares.

All intervals are 95% subsampling ranges conditional on observed outputs. No population confidence intervals or p-values are introduced. Repeated sets and panels do not constitute independent experiments. All metric calculations use full-space embeddings.

## Fig1_pooled_design

Pooled-model design. Reviews evaluate human proposals, not generated proposals. Main figures combine model outputs within each condition; they do not average model-level diversity estimates. Pool composition is documented in pool_composition.csv. Direct, complete-proposal generation and the current dependent sequential/focus-diverse policies are retained.

![Fig1_pooled_design](Fig1_pooled_design.png)

## Fig2_pooled_proposals_specter2

A: combine models within each condition and draw 23 distinct AI proposals uniformly without replacement, 1,000 times. Points are arithmetic mean AI/human metric ratios; bars are 2.5th–97.5th percentiles of subsample values, not population confidence intervals. The same source IDs are used by both encoders. B: matched-n integrated neighbor excess with a separately calibrated comparison-specific radius range and 1,000 pooled null-reference draws; bars show mean excess, with AI subsampling ranges. C: fixed-128-word-token distinct-bigram ratios on P05 scientific abstracts and Vendi q=1 using the same samples. Shading shows subsampling ranges. Pools contain 68 independent, 50 sequential, and 60 persona proposals; model shares differ because of missing generations. No significance tests or independent-chain replication are implied.

![Fig2_pooled_proposals_specter2](Fig2_pooled_proposals_specter2.png)

## FigS1_heldout_coverage_specter2

A uses archived BERTopic article labels transferred by PMID to current encoder-specific nearest articles. B/C retain the disjoint C=6/H=8/T=9 geometry and human-only threshold. AI references are size eight, sampled 1,000 times. This is a secondary finite-reference comparison, distinct from main Figure 3, which evaluates all 23 humans. Ranges are subsampling ranges, not confidence intervals; matching is unvalidated geometry.

![FigS1_heldout_coverage_specter2](FigS1_heldout_coverage_specter2.png)

## Fig3_pooled_coverage_specter2

A: inverse Simpson effective occupied regions using archived BERTopic article labels, joined by PMID to each current encoder’s nearest literature article. Same 1,000 size-23 samples as Figure 2; human set fixed at 23. B–D: all-23 descriptive core–edge reproduction; cutoff is the human q90 leave-one-out nearest-neighbor cosine distance. B: distance from the normalized human-vector centroid versus miss probability, averaged equally over the three conditions. C: density tertiles contain 8/8/7 humans; SPECTER2 ties cross group boundaries, so the nonmonotonic middle/core pattern is grouping-sensitive. D: mean human-without-AI and AI-without-human proportions for each condition. These are geometric counterparts, not validated idea identities; no inferential p-values or universal chance line. The disjoint nine-target endpoint is retained as FigS1. The direct full-space literature partition remains a sensitivity analysis.

![Fig3_pooled_coverage_specter2](Fig3_pooled_coverage_specter2.png)

## Fig4_pooled_reviews_specter2

A: each dot is one target proposal (23 in every condition). Human values use the actual panel; each AI value averages spread over every possible same-size panel from the pooled model reviews of that target. Boxes describe heterogeneity across targets, not independent resampling replicates. B: exp(equal-target mean log ratio) of expected exact-size AI-panel spread to human-panel spread; all/strength/weakness supports are stored separately. C: sample 2,000 joint panels across the same 14 human-scored targets (8 funded, 6 not), with each AI panel matching its target’s human scored-review count. Blue points are mean AUC over joint-panel draws and bars their 95% subsampling ranges; red points are fixed human AUC. These are panel-selection ranges, not population confidence intervals. Scores retain the NCEMS rubric and are excluded from semantic vectors. Focus-diverse source reviews retain their sequential dependence; no new independent review chains are implied.

![Fig4_pooled_reviews_specter2](Fig4_pooled_reviews_specter2.png)

## Fig5_pooled_components_specter2

A: component-present proposal sets; 1,000 pooled AI samples match the human component count (hypothesis n=16; other primary components n=23). Numbers are mean AI/human spread ratios. B: pool resolved applicable reviews within target and condition, measure the fraction substantively discussing a component present in the human proposal, then average targets equally. This fraction equals the expected fraction in a uniformly sampled same-size panel; it measures attention, not validated recognition or correctness. T counts supported targets and missing requests are excluded, with scheduled counts retained in the table. C: enumerate pooled review panels at the number of human reviews containing the component, then compare spread within target and average log ratios equally over supported targets. Different component supports are labeled; cell differences are not significance tests. AI proposals in A are not the targets reviewed in B/C. Attention is encoder-independent and repeated in the robustness version.

![Fig5_pooled_components_specter2](Fig5_pooled_components_specter2.png)

## Fig2_pooled_proposals_biolinkbert

A: combine models within each condition and draw 23 distinct AI proposals uniformly without replacement, 1,000 times. Points are arithmetic mean AI/human metric ratios; bars are 2.5th–97.5th percentiles of subsample values, not population confidence intervals. The same source IDs are used by both encoders. B: matched-n integrated neighbor excess with a separately calibrated comparison-specific radius range and 1,000 pooled null-reference draws; bars show mean excess, with AI subsampling ranges. C: fixed-128-word-token distinct-bigram ratios on P05 scientific abstracts and Vendi q=1 using the same samples. Shading shows subsampling ranges. Pools contain 68 independent, 50 sequential, and 60 persona proposals; model shares differ because of missing generations. No significance tests or independent-chain replication are implied.

![Fig2_pooled_proposals_biolinkbert](Fig2_pooled_proposals_biolinkbert.png)

## FigS1_heldout_coverage_biolinkbert

A uses archived BERTopic article labels transferred by PMID to current encoder-specific nearest articles. B/C retain the disjoint C=6/H=8/T=9 geometry and human-only threshold. AI references are size eight, sampled 1,000 times. This is a secondary finite-reference comparison, distinct from main Figure 3, which evaluates all 23 humans. Ranges are subsampling ranges, not confidence intervals; matching is unvalidated geometry.

![FigS1_heldout_coverage_biolinkbert](FigS1_heldout_coverage_biolinkbert.png)

## Fig3_pooled_coverage_biolinkbert

A: inverse Simpson effective occupied regions using archived BERTopic article labels, joined by PMID to each current encoder’s nearest literature article. Same 1,000 size-23 samples as Figure 2; human set fixed at 23. B–D: all-23 descriptive core–edge reproduction; cutoff is the human q90 leave-one-out nearest-neighbor cosine distance. B: distance from the normalized human-vector centroid versus miss probability, averaged equally over the three conditions. C: density tertiles contain 8/8/7 humans; SPECTER2 ties cross group boundaries, so the nonmonotonic middle/core pattern is grouping-sensitive. D: mean human-without-AI and AI-without-human proportions for each condition. These are geometric counterparts, not validated idea identities; no inferential p-values or universal chance line. The disjoint nine-target endpoint is retained as FigS1. The direct full-space literature partition remains a sensitivity analysis.

![Fig3_pooled_coverage_biolinkbert](Fig3_pooled_coverage_biolinkbert.png)

## Fig4_pooled_reviews_biolinkbert

A: each dot is one target proposal (23 in every condition). Human values use the actual panel; each AI value averages spread over every possible same-size panel from the pooled model reviews of that target. Boxes describe heterogeneity across targets, not independent resampling replicates. B: exp(equal-target mean log ratio) of expected exact-size AI-panel spread to human-panel spread; all/strength/weakness supports are stored separately. C: sample 2,000 joint panels across the same 14 human-scored targets (8 funded, 6 not), with each AI panel matching its target’s human scored-review count. Blue points are mean AUC over joint-panel draws and bars their 95% subsampling ranges; red points are fixed human AUC. These are panel-selection ranges, not population confidence intervals. Scores retain the NCEMS rubric and are excluded from semantic vectors. Focus-diverse source reviews retain their sequential dependence; no new independent review chains are implied.

![Fig4_pooled_reviews_biolinkbert](Fig4_pooled_reviews_biolinkbert.png)

## Fig5_pooled_components_biolinkbert

A: component-present proposal sets; 1,000 pooled AI samples match the human component count (hypothesis n=16; other primary components n=23). Numbers are mean AI/human spread ratios. B: pool resolved applicable reviews within target and condition, measure the fraction substantively discussing a component present in the human proposal, then average targets equally. This fraction equals the expected fraction in a uniformly sampled same-size panel; it measures attention, not validated recognition or correctness. T counts supported targets and missing requests are excluded, with scheduled counts retained in the table. C: enumerate pooled review panels at the number of human reviews containing the component, then compare spread within target and average log ratios equally over supported targets. Different component supports are labeled; cell differences are not significance tests. AI proposals in A are not the targets reviewed in B/C. Attention is encoder-independent and repeated in the robustness version.

![Fig5_pooled_components_biolinkbert](Fig5_pooled_components_biolinkbert.png)

## Compact pooled results

| Encoder | Condition | Proposal spread AI/H | Vendi AI/H | Review spread AI/H |
|---|---|---:|---:|---:|
| SPECTER2 | Independent | 0.347 | 0.719 | 0.517 |
| SPECTER2 | Sequential | 0.735 | 0.883 | 0.602 |
| SPECTER2 | Persona | 0.708 | 0.867 | 0.515 |
| BioLinkBERT | Independent | 0.468 | 0.855 | 0.434 |
| BioLinkBERT | Sequential | 0.826 | 0.951 | 0.480 |
| BioLinkBERT | Persona | 0.724 | 0.925 | 0.428 |

## Main literature-region results

| Encoder / role | Human | Independent AI | Sequential AI | Persona AI |
|---|---:|---:|---:|---:|
| SPECTER2 / primary | 6.373 | 2.933 | 5.901 | 6.111 |
| BioLinkBERT / robustness | 4.372 | 2.832 | 1.906 | 3.531 |
