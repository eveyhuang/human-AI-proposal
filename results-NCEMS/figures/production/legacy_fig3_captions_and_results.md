# NCEMS production-method audit and Figure 3 reproduction — December 8, 2026

This is a post-hoc descriptive supplement on the current P05 representations. Existing production Figure 3 and its held-out analysis are retained. No new provider calls or embeddings were made.

## Evenness: retained metric, small implementation changes

Both versions integrate K(r) minus the mean K(r) of same-size samples from the pooled human/AI cloud. K(r) is the average number of other proposals within cosine distance r. Positive excess means more clumping (less evenness), not more evenness. This is a geometric operationalization, not categorical entropy and not a pure measure independent of spread.

Legacy: 20 empirical quantile radii from the 1st–50th percentiles; 999 null draws. Current pooled production: 32 evenly spaced radii between those same quantile endpoints; 1,000 null draws and a different seeded RNG. Both use 1,000 size-23 AI panels. Current per-model tables use different smaller draw settings and are not the source of the pooled figure.

The archived plan already prescribes this metric (diversity_facets_design_spec_v2 §7; analysis_plan_v2 §4). NCEMS retains it at §4. The grid/RNG changes are implementation choices, not changes requested by Matt. The archived production title hardcodes P=.001; its pooled table computes a tail proportion across AI subsamples, not independent experimental replication. Current descriptive_v1 does not reuse that p-value.

| Encoder | Condition | Current human / AI | Legacy grid and null on current inputs: human / AI |
|---|---|---:|---:|
| specter2 | G-independent | -0.1497 / 0.1251 | -0.1516 / 0.1234 |
| specter2 | G-sequential-different | -0.1017 / 0.1182 | -0.1022 / 0.1193 |
| specter2 | G-persona | -0.1286 / 0.0990 | -0.1276 / 0.1012 |
| biolinkbert | G-independent | -0.0920 / 0.0751 | -0.0938 / 0.0734 |
| biolinkbert | G-sequential-different | -0.0147 / 0.0958 | -0.0155 / 0.0956 |
| biolinkbert | G-persona | -0.0569 / 0.0608 | -0.0568 / 0.0612 |

## Literature: same corpus, different representations and partition

All 39,538 PMIDs, titles and abstracts are identical across the stored old and current corpus. The old literature input adds Title:/Abstract: labels. Its saved BioLinkBERT vectors use the legacy CLS pipeline, truncating at 512 tokens. Current literature joins title and abstract without those labels, pools all content tokens over 448-token overlapping chunks, and normalizes. The checkpoint family is the same; the measurement operation is not.

For region retrieval, the old proposal input is the rephrased abstract (all 23 human abstract_text fields equal rephrased_abstract), encoded with CLS. Current retrieval uses the P05 scientific abstract with complete-content token-mean pooling. Full rephrased proposals were used for old proposal-only geometry, not old literature retrieval.

The old BERTopic builder ALSO uses MiniBatchKMeans with 12 groups, after a five-dimensional UMAP reduction. Current maps fit MiniBatchKMeans directly on full-space normalized literature vectors, separately for each encoder; 12 retains the historical resolution. This is not a switch from density clustering to KMeans. The current plan records the choice; re-encoding compatible literature is required, but replacing the partition was not required by reviewer feedback. No validation establishes either partition as scientifically superior.

The controlled sensitivity keeps current proposal/literature vectors and nearest articles fixed, then looks up the archived label by PMID. It transfers fixed article labels, not old vectors or centroids into a new vector space. It does not refit BERTopic or reproduce the entire old representation pipeline.

| Encoder / region labels | Human | Independent AI | Sequential AI | Persona AI |
|---|---:|---:|---:|---:|
| specter2 / current_kmeans | 2.989 | 1.061 | 1.615 | 2.064 |
| specter2 / archived_bertopic | 6.373 | 2.933 | 5.901 | 6.111 |
| biolinkbert / current_kmeans | 1.434 | 1.752 | 1.535 | 1.941 |
| biolinkbert / archived_bertopic | 4.372 | 2.832 | 1.906 | 3.531 |

For BioLinkBERT, the human crossed check is: old nearest articles + old labels 4.944; old nearest articles + new labels 5.038; new nearest articles + old labels 4.372; new nearest articles + new labels 1.434. Only 1/23 human proposals retains its nearest article. With new labels, 19/23 proposals fall in one region and two each in two others; inverse Simpson is 529/369 = 1.434. Retrieval and partition interact, so the total difference cannot be uniquely assigned to only one cause.

Neither the absolute effective-region count nor the direction of the BioLinkBERT human/AI contrast is invariant to the literature partition. The archived partition restores lower AI effective-region occupancy under both encoders; this is sensitivity evidence, not grounds to choose the partition because it supports a preferred conclusion.

## Why nine held-out targets?

NOVO §Core–edge calibration calls for disjoint C (peripherality/calibration), H (human reference), T (targets), and an equally sized AI reference A. NCEMS adopts it at §6 and fixes C=6, H=8, T=9 in its execution settings. Matt explicitly questions human sample-size stability and idea-count interpretation, but does not request this split or the removal of all-23 displays. The v2 plan already acknowledges shared human geometry/thresholds and rejects the old claim that peripherality and misses share no inputs.

The benefit is an explicit human omission baseline for the same held-out targets, with equal human/AI reference sizes and no target entering threshold fitting. The cost is a threshold estimated from six calibration distances, eight-item references, only nine tested proposals, one fixed split and unstable estimates. It asks a different question and does not establish scientific equivalence or independent geometry. NOVO envisages frozen rotations; current NCEMS uses one split. Nine is an implementation allocation, not a reviewer requirement or a validated optimum.

## All-23 reproduction

Methods: use all 23 current P05 abstracts, human 90th-percentile leave-one-out nearest-neighbor cosine distance as the cutoff, Euclidean distance to the centroid of normalized human vectors, mean distance to three nearest humans and neighbor-count density. Apply the exact production registry of 1,000 without-replacement size-23 pooled AI samples per condition. Calculate per-human miss probabilities and both unmatched directions; average the three conditions equally for the scatter and density tertiles. Correlations are descriptive. The old ~10% chance line is omitted: a percentile-derived human diagnostic is not a universal chance model.

| Encoder | Centroid–miss Spearman | Density–miss Spearman | Core missed | Middle missed | Edge missed |
|---|---:|---:|---:|---:|---:|
| specter2 | 0.748 | -0.576 | 25.6% | 8.8% | 60.7% |
| biolinkbert | 0.721 | -0.686 | 17.6% | 44.0% | 89.8% |

| Encoder | Condition | Human without AI match | AI without human match |
|---|---|---:|---:|
| specter2 | G-independent | 38.9% | 0.0% |
| specter2 | G-sequential-different | 37.5% | 4.0% |
| specter2 | G-persona | 15.0% | 0.0% |
| biolinkbert | G-independent | 47.0% | 0.0% |
| biolinkbert | G-sequential-different | 65.6% | 54.1% |
| biolinkbert | G-persona | 33.7% | 10.1% |

BioLinkBERT supports a monotonic core-to-edge pattern. SPECTER2 has a positive continuous peripherality association but nonmonotonic density tertiles. Its equal-density ties cross both tertile boundaries: across 1,000 random tie breaks, core omission spans 18.2–25.6%, middle 8.9–19.2%, edge 57.3–60.7%. BioLinkBERT has no ties at its boundaries. Arbitrary tie splitting must not be interpreted as a substantive ordering.

Validation: the new function reproduces the archived core/edge outputs when given the archived distance matrices and sample memberships (centroid float32/float64 tolerance 2e-7; miss rates and tertiles agree). It also reproduces all 6,000 current literature-region draw values. Four targeted unit tests check categorical counts, cutoff inclusivity, bidirectional coverage, centroid geometry and invalid samples.

## Reproduce and inspect

Run `.venv/bin/python scripts/ncems/reproduce_legacy_fig3.py` from the repository root, or execute `notebooks-NCEMS/07_legacy_figure_audit.ipynb`. Results and proposal-level tables are in `results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/legacy_figure_audit_20261208/`.

Figures in the production folder (PNG/PDF/SVG): `fig3_core_edge` (SPECTER2 primary alias, updated December 9), `fig3_core_edge_biolinkbert` (robustness), `fig3_core_edge_specter2`, and `fig3_regions_map_sensitivity`. The core/edge figure shows the all-23 scatter, density tertiles, and bidirectional unmatched proportions. The map sensitivity figure compares full-space and archived labels using identical current matches; whiskers are panel-selection ranges, not population confidence intervals. The December 9 reporting decision promotes archived labels and SPECTER2 to main reporting; the numerical audit remains unchanged.
