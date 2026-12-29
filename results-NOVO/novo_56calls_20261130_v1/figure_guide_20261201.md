# How to read the revised NOVO figures

[Revised 13-page figure PDF](figures_revised_20261201/NOVO_56_calls_figures.pdf) · [Underlying estimates](synthesis.json) · [Pooled review results](pooled_review_sensitivity.json)

Independent AI proposals and reviews were closer together and more clustered than human outputs. The proposal coverage gap is clear for independent AI. Conclusions about sequential and persona coverage depend on how the texts are represented. Review diversity also depends on whether the comparison is within one proposal or across all proposals in a call.

## What the coverage gaps mean

The numbers below are averages across the calls eligible for each check. A **percentage point** is a direct subtraction. For example, a human benchmark of 86.8% and an AI reach of 22.8% differ by 64.0 percentage points. Roughly speaking, that is 64 fewer covered items per 100 on this scale. These are comparisons of how readily one text has a close neighbor in the embedding space.

| Proposal condition | BioLinkBERT human benchmark → AI reach | SPECTER2 human benchmark → AI reach | What it means |
|---|---:|---:|---|
| Independent (56 calls) | 84.5% → 22.9% (−61.5 points) | 88.5% → 54.2% (−34.3 points) | AI reaches less of the human territory under both encoders. Both adjusted p < 0.001. |
| Sequential (35 calls) | 86.8% → 22.8% (−64.0 points) | 89.7% → 87.0% (−2.8 points) | BioLinkBERT shows a large shortfall, adjusted p < 0.001. SPECTER2 shows a small estimated gap and supports either a small shortfall or a small gain, adjusted p = 0.456. |
| Persona (56 calls) | 84.3% → 58.0% (−26.3 points) | 88.8% → 97.9% (+9.1 points) | AI reaches less under BioLinkBERT and more under SPECTER2. Both tests detect a difference on their own scale, adjusted p < 0.001. The direction depends on the encoder. |

This neighborhood check uses an AI set of matched size and a human leave-one-out benchmark. A separate held-out check uses equal-size AI and human reference sets and the same target proposals for both. In that check, the independent BioLinkBERT human reference found a close neighbor for **78.3%** of held-out human proposals and AI did so for **34.3%**. Equivalently, the human reference missed **21.7 of every 100** on average and AI missed **65.7**, about **44 extra misses per 100**. SPECTER2 gives **81.0% vs. 65.7%** reached, or about **15 extra misses per 100**. Both checks support less reach for independent proposals. Under the held-out check, sequential reach is **−58.1 points with BioLinkBERT vs. +3.0 with SPECTER2**, and persona reach is **−18.2 vs. +8.5**. The sequential SPECTER2 interval includes zero. A scientific idea-equivalence claim requires checking the proposal content itself.

## Two ways to compare reviews

**Within a proposal.** The whole-review spread of independent AI appraisals is 25.5% of human spread with BioLinkBERT and 26.2% with SPECTER2, across 56 calls. Restricting review pairs to the same proposal makes this a comparison of different reviewers' judgments about the same scientific work. It also means that the neighborhood coverage analysis has enough reviews per panel in only 5 calls (81 targets across four program families). In these panels, AI reached about 51–57% versus 88% for the human benchmark with BioLinkBERT. SPECTER2 gives about 52–54% versus 93%. All four bootstrap-adjusted p-values are below 0.001, while the small-family exact sensitivity gives p = 0.125. The direction describes those panels and the broader conclusion remains uncertain.

**Across proposals.** The new sensitivity pools whole reviews within calls. It first matches review counts per proposal so both pools cover the same proposals in the same proportions, then measures diversity across the resulting review pools. The pool now includes variation between the proposals being reviewed.

| Pooled review condition | Spread, BioLinkBERT / SPECTER2 | Richness, BioLinkBERT / SPECTER2 | Coverage gap, BioLinkBERT / SPECTER2 |
|---|---:|---:|---:|
| Independent (56 calls, 6,559 reviews per source) | 64% / 101% of human | 81% / 97% of human | −65.9 / −40.9 percentage points |
| Focus-diverse (56 calls, 6,564 reviews per source) | 70% / 104% of human | 85% / 101% of human | −70.0 / −44.9 percentage points |

The four BioLinkBERT spread and richness contrasts and all four coverage contrasts have adjusted p < 0.001. SPECTER2 pooled spread and richness have adjusted p = 0.30–0.88. Reviewers can therefore sound much more alike when judging a particular proposal while the larger pool still shows variation across proposals. Similar overall spread can coexist with lower reach into specific human neighborhoods.

## Component comparisons

The extractor labels appraisals of the question, hypothesis, methods, data and contribution. For a methods comparison, we take the methods appraisals from human and AI reviews of the **same proposal**, measure how different the appraisals are within each panel, and compare the spreads. For example, two reviewers discussing different design risks would typically count as more varied than two raising the same risk. The measure uses the appraisal embeddings as evidence of similarity.

Methods had the lowest estimated independent review spread ratio under both encoders, at **25% / 32%** of the human equivalent. Direct comparisons using shared reviews and targets support stronger methods compression than for questions and datasets under both encoders. The methods differences from hypothesis and contribution are less consistent across encoders. On the proposal side, the analogous methods cell uses the proposed methods themselves across different proposals in the same call. With BioLinkBERT, independent AI methods had 32% of human spread and contributions had 58%.

The figure reports **calls** because the estimates give each call equal weight. This keeps a large competition from dominating the result. It also reports human proposal **targets** for review cells and matched proposals **per group** for proposal cells. For example, the independent methods review cell uses 737 proposal targets in 56 calls. Page 6 separately measures how often a method appraisal appears: 37.4% of human reviews, 58.6% of independent AI reviews and 58.9% of focus-diverse AI reviews, averaged within target and then by call.

## Page by page

| Page | How to read it and what it found |
|---|---|
| 1 · Overall diversity | **1 = human parity.** AI/human spread was 29–33% for independent proposals and about 26% for independent reviews, across 56 calls. Vendi richness was 65–79% and 83–84%, respectively. |
| 2 · Consistency across calls | A dot represents one call, with heights jittered for visibility. Independent proposal and review spread were below parity in 56 of 56 BioLinkBERT calls. Sequential proposal spread was below parity in 48 of 49. The earlier 28-call labels counted one page at a time. |
| 3 · Components | Read the ratio and both sample-size labels in each cell. The left panel looks at the component text in proposals. The right panel looks at how reviewers appraise the same component of a given proposal. The strongest estimated methods gaps are visible in both tasks. |
| 4 · Prompting changes | **1 = independent AI.** With BioLinkBERT, spread was 1.99× independent AI for sequential proposals, 2.26× for persona proposals and 1.70× for focus-diverse reviews. All three adjusted p < 0.001. The plots use paired, shared support. |
| 5 · Strengths and weaknesses | Left **1 = human parity** for each stance. Right **0 = equal compression for strengths and weaknesses** relative to their corresponding human baselines. In independent AI, weaknesses retain a larger share of human spread than strengths under both encoders. Focus-diverse reviews reverse that comparison. |
| 6 · Presence and attention | The bars show how often content appears. Legends sit above the plots and values sit at bar ends. Humans address methods in 37% of reviews and AI in about 59%. This measures frequency of attention. |
| 7 · Average richness curve | Both encoder panels share the same 49 calls. The x-axis moves from two proposals to all available outputs for each condition. The y-axis gives each set's richness as a share of the full human set in the same call. At the right end, BioLinkBERT gives **79% independent, 83% sequential, 92% persona**. SPECTER2 gives **65%, 72%, 86%**. Conditions can have different actual proposal counts at the same progress percentage. |
| 8 · Proposal evenness and reach | **Left of zero** means more AI clustering or less AI reach. All three AI conditions are more clustered under both encoders. Independent proposal reach is lower under both, while sequential and persona reach depend on the encoder. |
| 9 · Review evenness and reach | **Left of zero** has the same interpretation as page 8. AI reviews are more clustered within proposals across all 56 calls. The reach figures describe the 5 calls with large enough panels. |
| 10 · Held-out coverage | **0 = same hit rate.** Left of zero means AI reached fewer held-out human proposals. Independent AI is to the left under both encoders. The sequential and persona signs depend on the encoder. |
| 11 · Pooled reviews | Read each metric against its labeled reference. BioLinkBERT pooled spread remains lower and SPECTER2 spread is near parity. Both have lower geometric reach. Page 1 answers the separate within-proposal question. |
| 12 · Primary results | The three prespecified tests evaluate independent AI proposal spread and richness in 37 eligible calls, and independent AI review spread in 56. Human parity is 1. The ratios are 0.336, 0.792 and 0.255. |
| 13 · Sequential chain support | Compare 49 calls with at least two usable P03 proposals with the smaller subset of 12 fully completed chains. BioLinkBERT spread is 0.656 vs. 0.589 of human spread. Different samples and output budgets help explain why this comparison differs from the volume chart. |

## How the primary tests work

1. **Compare within each call.** For proposals, measure spread and Vendi for equal-size human and independent AI sets in the 37 calls with complete proposal and abstract records. For reviews, compare equal-size panels assessing each human proposal and average the proposal comparisons within each call.
2. **Give every call one effect.** Divide the AI score by the human score and take its log. On that scale, human parity is zero and reciprocal ratios such as ½ and 2 sit equally far in opposite directions. Average call effects and convert the result back to a ratio.
3. **Estimate how uncertain that average is.** The analysis takes 10,000 resamples of program families, keeping related calls together. The middle 95% of the resulting effects gives the interval. For the p-value, center the resampled differences on parity and ask how often an effect at least as large as the observed one occurs in either direction.
4. **Account for the three planned tests.** Holm adjustment gives p = 0.00030 for each. A separate check flips the signs of whole family effects and links review families that share human reviewers. It gives adjusted p = 0.00293 for each proposal test and 0.00781 for review spread. Both approaches support the direction of all three effects.
