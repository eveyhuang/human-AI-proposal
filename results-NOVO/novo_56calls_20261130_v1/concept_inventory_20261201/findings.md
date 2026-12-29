# NOVO proposal-concept and component-profile inventory

The main figures compare equal-size human and AI samples within each call. The pooled analysis allows proposals from different calls to share groups. Both reuse accepted P05 embeddings and use NCEMS’s complete-linkage rule. A group contains only profiles whose pairwise cosine similarity exceeds the cutoff. The thresholds are illustrative and neither encoder is calibrated to scientific equivalence.

## Whole proposals at the illustrative 0.95 cutoff

The shared comparison uses 49 calls and 702 abstracts per source. Within-call values are groups per 100 proposals averaged with equal call weights. Pooled matched values are mean occupied groups across the same matched panels. Full-pool values count occupied groups in all available abstracts.

| Encoder | Source | Within-call groups per 100 | Pooled matched groups | Full-pool groups / proposals |
|---|---|---:|---:|---:|
| BioLinkBERT | Human | 77.6 | 340.2 | 501 / 2,083 |
| BioLinkBERT | Independent | 23.9 | 43.0 | 52 / 2,049 |
| BioLinkBERT | Sequential | 52.4 | 116.5 | 117 / 729 |
| BioLinkBERT | Persona | 64.3 | 226.7 | 300 / 2,005 |
| SPECTER2 | Human | 98.9 | 622.8 | 1,560 / 2,083 |
| SPECTER2 | Independent | 32.6 | 86.9 | 121 / 2,049 |
| SPECTER2 | Sequential | 86.6 | 276.6 | 280 / 729 |
| SPECTER2 | Persona | 92.8 | 502.0 | 1,043 / 2,005 |

Independent AI occupied fewer groups than humans at 77 of 119 cutoffs with BioLinkBERT and 90 with SPECTER2, and tied at the other cutoffs. Sequential and persona prompts occupied more groups than independent AI at all four illustrated cutoffs within calls. The counts and size of the gap depend on how strictly we group texts.

Methods showed the largest independent AI shortfall among the five component profiles at 0.95 with both encoders. BioLinkBERT gives 28.4 groups per 100 for independent AI and 90.0 for humans. SPECTER2 gives 41.9 and 98.8, respectively.

## How often a group recurred within its call

At 0.95, the table sums the expected number of call-specific groups at each frequency over the 49 calls. A group in one call is counted separately from a group in another. Matched sample averaging can produce fractional counts.

| Encoder | Source | Once | Twice | Three times | Four or more |
|---|---|---:|---:|---:|---:|
| BioLinkBERT | Human | 309.8 | 82.5 | 26.7 | 27.9 |
| BioLinkBERT | Independent | 18.0 | 13.4 | 6.7 | 45.9 |
| BioLinkBERT | Sequential | 102.1 | 50.2 | 10.6 | 52.9 |
| BioLinkBERT | Persona | 198.1 | 70.5 | 31.8 | 31.8 |
| SPECTER2 | Human | 661.3 | 18.6 | 1.2 | 0.0 |
| SPECTER2 | Independent | 45.1 | 18.1 | 11.0 | 52.5 |
| SPECTER2 | Sequential | 331.7 | 70.4 | 21.6 | 26.0 |
| SPECTER2 | Persona | 524.7 | 32.7 | 7.8 | 12.7 |

Across the full archive, 643 of 715 joint BioLinkBERT groups and 1,071 of 2,637 joint SPECTER2 groups appeared in more than one call. This combines human and AI membership, so the same group can contain both sources.

## Figures

1. [Whole-proposal thresholds within calls](figures/01_whole_thresholds.png)
2. [Five component threshold curves](figures/02_component_thresholds.png)
3. [Recurrence within calls](figures/03_recurrence.png)
4. [Within-call accumulation](figures/04_accumulation.png)
5. [Thresholds in the pooled archive](figures/05_pooled_thresholds.png)
6. [Recurrence and cross-call breadth in the pooled archive](figures/06_pooled_recurrence.png)
7. [Pooled component threshold curves](figures/07_pooled_components.png)

Panel-selection ranges describe how counts vary across size-matched draws. The analysis reports descriptive results for the saved calls and includes no population p-values. [Input and execution manifest](manifest.json).
