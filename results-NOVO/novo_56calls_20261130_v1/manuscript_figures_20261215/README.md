# NCEMS and NOVO manuscript figures

The first 27 pages of the [comparison PDF](manuscript_figures.pdf) follow the order of the deck. Each slide combines one finding with its original notebook figure, method and interpretation. Speaker notes include the notebook cell and figure path. The final five pages are supplementary analyses. The [NCEMS collection](../../../results-NCEMS/figures/production/manuscript_20261215/manuscript_figures.pdf) and the [NOVO collection](NOVO/manuscript_figures.pdf) contain the corresponding results for each study.

Crimson identifies human submissions or reviews. Blue identifies AI. On the combined proposal plot, dark blue circles show spread and light blue squares show effective richness. Panel titles identify the dataset or text model. The dashed line marks the comparison value or, for the group curves, the 0.95 cutoff.

NCEMS proposal ranges describe variation across matched samples. The review and funding intervals resample proposals. NOVO confidence intervals account for related calls. An asterisk accompanies the reported p-value when it falls below 0.05. The tests compare groups within each study. They do not establish a difference between studies.

## Figure index

| PDF page | Slide | Figure | Files |
|---:|---:|---|---|
| 1 | 1 | Proposal spread and effective richness | [PNG](abstracts.png) · [SVG](abstracts.svg) · [PDF](abstracts.pdf) |
| 2 | 2 | Spread of reviews of the same proposal | [PNG](reviews.png) · [SVG](reviews.svg) · [PDF](reviews.pdf) |
| 3 | 3 | Proposal spread relative to independent Gemini | [PNG](prompts.png) · [SVG](prompts.svg) · [PDF](prompts.pdf) |
| 4 | 4 | Effective richness relative to human proposals | [PNG](richness.png) · [SVG](richness.svg) · [PDF](richness.pdf) |
| 5 | 5 | Groups of similar proposals | [PNG](groups.png) · [SVG](groups.svg) · [PDF](groups.pdf) |
| 6 | 6 | Proposal pairs at or below 0.95 similarity | [PNG](neighbors.png) · [SVG](neighbors.svg) · [PDF](neighbors.pdf) |
| 7 | 7 | Matching held-out human proposals | [PNG](held.png) · [SVG](held.svg) · [PDF](held.pdf) |
| 8 | 8 | AI matches by the number of similar human proposals | [PNG](edges.png) · [SVG](edges.svg) · [PDF](edges.pdf) |
| 9 | 9 | Matches by starting set | [PNG](direction.png) · [SVG](direction.svg) · [PDF](direction.pdf) |
| 10 | 10 | Spread of AI judgments relative to human judgments | [PNG](appraisals.png) · [SVG](appraisals.svg) · [PDF](appraisals.pdf) |
| 11 | 11 | Reviews that mention methods | [PNG](mention.png) · [SVG](mention.svg) · [PDF](mention.pdf) |
| 12 | 12 | NCEMS spread by proposal component | [PNG](partsC.png) · [SVG](partsC.svg) · [PDF](partsC.pdf) |
| 13 | 13 | NOVO spread by proposal component | [PNG](partsV.png) · [SVG](partsV.svg) · [PDF](partsV.pdf) |
| 14 | 14 | NCEMS spread of praise and criticism | [PNG](stanceC.png) · [SVG](stanceC.svg) · [PDF](stanceC.pdf) |
| 15 | 15 | NOVO spread of praise and criticism | [PNG](stanceV.png) · [SVG](stanceV.svg) · [PDF](stanceV.pdf) |
| 16 | 16 | NCEMS effective number of research areas | [PNG](literature.png) · [SVG](literature.svg) · [PDF](literature.pdf) |
| 17 | 17 | NCEMS reviewer scores and funding | [PNG](score.png) · [SVG](score.svg) · [PDF](score.pdf) |
| 18 | 18 | NOVO similarity and funding | [PNG](fund.png) · [SVG](fund.svg) · [PDF](fund.pdf) |
| 19 | 19 | NOVO review spread within proposals and calls | [PNG](pool.png) · [SVG](pool.svg) · [PDF](pool.pdf) |
| 20 | 20 | NOVO human reviews with a similar review | [PNG](reach.png) · [SVG](reach.svg) · [PDF](reach.pdf) |
| 21 | 21 | NOVO sequential proposals in complete calls | [PNG](chains.png) · [SVG](chains.svg) · [PDF](chains.pdf) |
| 22 | 22 | Independent AI relative to humans (BioLinkBERT) | [PNG](primary.png) · [SVG](primary.svg) · [PDF](primary.pdf) |
| 23 | 23 | Matching held-out human proposals (BioLinkBERT) | [PNG](heldB.png) · [SVG](heldB.svg) · [PDF](heldB.pdf) |
| 24 | 24 | NCEMS sequential AI matches | [PNG](seqC.png) · [SVG](seqC.svg) · [PDF](seqC.pdf) |
| 25 | 25 | NOVO sequential AI matches | [PNG](seqV.png) · [SVG](seqV.svg) · [PDF](seqV.pdf) |
| 26 | 26 | NOVO review spread by text model | [PNG](poolB.png) · [SVG](poolB.svg) · [PDF](poolB.pdf) |
| 27 | 27 | NOVO similarity and funding by text model | [PNG](fundB.png) · [SVG](fundB.svg) · [PDF](fundB.pdf) |
| 28 | Supplement | NCEMS two-word phrase diversity | [PNG](wordC.png) · [SVG](wordC.svg) · [PDF](wordC.pdf) |
| 29 | Supplement | NOVO distinct words in 50-word windows | [PNG](wordV.png) · [SVG](wordV.svg) · [PDF](wordV.pdf) |
| 30 | Supplement | Spread after matching length | [PNG](length.png) · [SVG](length.svg) · [PDF](length.pdf) |
| 31 | Supplement | Groups per 100 matched proposals | [PNG](group_rates.png) · [SVG](group_rates.svg) · [PDF](group_rates.pdf) |
| 32 | Supplement | Excess close neighbors | [PNG](multiscale.png) · [SVG](multiscale.svg) · [PDF](multiscale.pdf) |

## Reproduction

Run [joint notebook 10](../../../notebooks-NOVO/10_ncems_novo_findings.ipynb) using the saved inputs, then [NCEMS notebook 09](../../../notebooks-NCEMS/09_manuscript_figures.ipynb). Both use [the shared plotting module](../../../src/paper_figures.py). The notebooks save 17.8 cm plots in PDF, SVG and 400 dpi PNG. The [full panel values](panels.json) and [supplementary tests](exploratory_tests.json) match the December 14 results. The [manifest](figure_manifest.json) records the hash of each PNG.

The [regression tests](../../../tests/test_paper_figures.py) check the color assignments, the original numerical results, the figure exports and the images embedded by IPython.
