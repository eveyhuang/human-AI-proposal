# NCEMS proposal-concept inventory figures

December 1, 2026. Exported from the executed `notebooks-NCEMS/06_idea_inventory.ipynb`. AI models are pooled by condition. Gemini equivalence judgments are deferred by user decision; no batch was submitted. These are threshold-sensitivity and illustrative clustering results, not calibrated unique scientific idea counts.

All seven figures are available as PNG, PDF and SVG. Captions and a SHA256 source-copy manifest are included.

## 01_whole_threshold_sensitivity

Full P05 abstracts; joint complete-linkage partition at each threshold. Threshold sensitivity is not semantic calibration. Bands are subsampling ranges, not confidence intervals.

![01_whole_threshold_sensitivity](01_whole_threshold_sensitivity.png)

[PDF](01_whole_threshold_sensitivity.pdf) · [SVG](01_whole_threshold_sensitivity.svg)

## 02_component_threshold_sensitivity

One vector per proposal/component. Hypothesis panels match 16 component-present humans; other panels match 23. Raw cutoffs are encoder- and component-dependent; cross-column height differences do not establish a ranking of scientific diversity.

![02_component_threshold_sensitivity](02_component_threshold_sensitivity.png)

[PDF](02_component_threshold_sensitivity.pdf) · [SVG](02_component_threshold_sensitivity.svg)

## 03_recurrence_biolinkbert

Cluster occupancy histogram, matching 23 proposals per source. Fractional AI heights average 1,000 panels. Same fixed corpus partition; not literal validated idea identities.

![03_recurrence_biolinkbert](03_recurrence_biolinkbert.png)

[PDF](03_recurrence_biolinkbert.pdf) · [SVG](03_recurrence_biolinkbert.svg)

## 03_recurrence_specter2

Cluster occupancy histogram, matching 23 proposals per source. Fractional AI heights average 1,000 panels. Same fixed corpus partition; not literal validated idea identities.

![03_recurrence_specter2](03_recurrence_specter2.png)

[PDF](03_recurrence_specter2.pdf) · [SVG](03_recurrence_specter2.svg)

## 04_accumulation_biolinkbert

Exact without-replacement rarefaction of fixed cluster memberships. Horizontal line is human richness at n=23. Curves stop at observed pool size, with no extrapolation. Matching richness does not imply covering the same human concepts.

![04_accumulation_biolinkbert](04_accumulation_biolinkbert.png)

[PDF](04_accumulation_biolinkbert.pdf) · [SVG](04_accumulation_biolinkbert.svg)

## 04_accumulation_specter2

Exact without-replacement rarefaction of fixed cluster memberships. Horizontal line is human richness at n=23. Curves stop at observed pool size, with no extrapolation. Matching richness does not imply covering the same human concepts.

![04_accumulation_specter2](04_accumulation_specter2.png)

[PDF](04_accumulation_specter2.pdf) · [SVG](04_accumulation_specter2.svg)

## 06_si_deduplication

Compare every proposal with ALL earlier proposals, including earlier duplicates; similarity > cutoff means duplicate. Means and 2.5–97.5% ranges over 200 randomized orders. These are order ranges, not population confidence intervals or actual generation-chain curves. Count is distinct from complete-linkage cluster occupancy.

![06_si_deduplication](06_si_deduplication.png)

[PDF](06_si_deduplication.pdf) · [SVG](06_si_deduplication.svg)
