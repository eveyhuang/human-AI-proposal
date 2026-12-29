# NCEMS analysis plan

## Overview

**Current reporting policy — December 9, 2026.** By explicit user decision, **SPECTER2 is the primary NCEMS reporting encoder; BioLinkBERT is robustness only**. Main literature-region results restore the archived BERTopic article labels, transferred by PMID to the nearest articles retrieved with each current encoder. Main Figure 3 combines literature breadth with the all-23 core–edge analysis; the nine-target held-out endpoint is supplemental. This is a retrospective reporting decision after inspecting the results, not a new preregistration or proof that one encoder is superior. The November execution configuration remains frozen for provenance; [the reporting policy](../../configs/ncems/reporting_20261209.json) governs current exports.

[Main SPECTER2 figures (PDF)](../../results-NCEMS/figures/production/NCEMS_main_figures.pdf) · [BioLinkBERT robustness figures (PDF)](../../results-NCEMS/figures/production/NCEMS_robustness_biolinkbert.pdf) · [Current captions and results](../../results-NCEMS/figures/production/captions_and_results.md)

**Protocol date: November 23, 2026. Execution update: November 24, 2026; all nine notebooks completed on available outputs, including all 23 recovered Gemini sequential proposals.** This plan follows the outline of [analysis plan v2](implemntation/analysis_plan_v2.md), incorporates the agreed NCEMS changes, and adopts the current scientific generation and measurement workflow from [the NOVO plan](analysis_plan_NOVO.md). It specifies the new NCEMS run and records its versioned execution and observed results below. Historical results, prompts, configurations and generated texts retain their original identities. See [implementation status and unresolved live inputs](implemntation/implementation_status_NCEMS.md).

**Implementation:** follow the [concrete NCEMS notebook and script migration plan](implemntation/implementation_plan_NCEMS.md). By explicit user decision, skip external scientific audits for both NCEMS and NOVO for now. Extraction, embedding and ordinary diversity analysis must not require `audited=True` or external scientific-validation approval. Retain technical integrity checks and truthful accepted/unverified metadata; do not mark skipped audits as passed. This supersedes any mandatory scientific-audit wording below.

The study asks whether AI narrows collective scientific search in proposal generation and scientific appraisal in reviews of the same applicant proposals. It tests whole-proposal diversity and locates differences in research questions, hypotheses, methods, datasets/materials, contributions and their relationships. Review analysis separates component attention, diversity conditional on attention, and appraisal stance. Scientific recognition correctness and proposal quality require evidence beyond semantic diversity.

**NCEMS is one analytical call containing 23 applicant proposals.** The two historical cohorts have the same instructions and are pooled by explicit study decision. Keep their original cohort/source labels for provenance and sensitivity; do not treat them as two independent call replications. The shared human reference is used once, not multiplied by models, conditions, encoders or representations.

All three generation models are enabled for all three conditions in each task. Proposal conditions are **G-independent, G-sequential-different and G-persona**. Review conditions are **R-independent, R-focus-diverse and R-persona**. NOVO's Gemini-primary execution restriction, optional GPT/Claude subset and disabled-persona defaults do not apply to NCEMS.

The primary proposal representation is the P05 source-linked scientific abstract; full extracted components support the component analyses. The primary review representation is substantive P10 appraisal text, with component and stance views. SPECTER2 with its pinned proximity adapter and complete-content chunk policy is the primary NCEMS reporting encoder. **BioLinkBERT-large is the NCEMS robustness encoder.** Both remain implemented; this NCEMS reporting decision does not change NOVO’s reporting policy. Original source prose remains the source/QA record; old standardized prose remains a legacy measurement branch.

### Evidence and scope

| Source | Role |
|---|---|
| User-approved NCEMS design, November 23, 2026 | Authority for three models, six task-specific conditions, native review-panel sizes, one analytical call, NOVO workflow adoption and SPECTER2 in both studies |
| [analysis_plan_v2.md](implemntation/analysis_plan_v2.md) | Section structure, historical NCEMS inventory, findings and reconciliation issues |
| [analysis_plan_NOVO.md](analysis_plan_NOVO.md) | Scientific component, appraisal, abstract, sequential-memory and coverage specifications; current amendments take precedence over older passages |
| [NOVO defaults](../../configs/novo/defaults_v2.yaml) and [current model policy](../../configs/novo/current_model_policy.json) | Exact selected model IDs and candidate provider settings; NCEMS needs its own frozen configuration |
| [NOVO current prompt bundle](../../prompts/novo/v10_measurement_parts/) | P05/P10 measurement contracts and generation-language reference, adapted to the NCEMS packet |
| `notebooks-NCEMS/*.ipynb` and `src/*.py` | Existing NCEMS implementation to migrate |
| `notebooks-NOVO/*.ipynb` and `src/NOVO/` | Reusable services and interfaces; existence is not proof of NCEMS readiness |
| `data/NCEMS-data/`, `results-NCEMS/archive/tables/`, historical audited report and manuscript | Legacy sources and outputs; no historical estimate is a result of this new run |

The protocol began with the agreed design and source/configuration inspection; the dated execution and results sections now record actual generated outputs, measurements, embeddings and notebook analyses. Counts distinguish the historical inventory, planned slots and available analyzable records. Provider identifiers are the repository's selected IDs; access and request compatibility are execution checks, not assumed from their names.

**Adoption rule:** use the agreed NCEMS design where it differs from NOVO; otherwise use NOVO's current accepted workflow, not superseded passages. In particular, use compact sampled sequential memory, P05 abstracts, optional P10 mapping and the current provisional measurement-acceptance policy. P04 expansion, P06 LLM auditing and P11 component-checklist review generation are retired. P07 rewriting is optional and unscheduled. P14 expert quality ratings are outside active scope.

### Current execution status

The nine core NCEMS notebooks call the explicit `NCEMS` services; a tenth notebook, `06_idea_inventory.ipynb`, adds the December 1 post-hoc proposal-concept inventory and threshold sensitivity. `00a` plans one-pass proposals; `00b` schedules target-specific scored review panels; `00c` plans P05/P10 extraction and inspects returned availability. Preparation and analyses use versioned paths, separate encoders and current conditions. The saved executed notebooks bind the explicit run and analysis version with local analysis enabled; provider dispatch still requires a separate explicit CLI action. Synthetic end-to-end tests exercise the complete local pipeline, without establishing scientific results.

The active NCEMS path adapter resolves `data/NCEMS-data/` and isolated run/analysis directories from the repository root. Legacy helpers and manifests may still contain obsolete roots; they are outside the new notebooks' execution path. Explicit source, run, measurement and analysis identities replace newest-file selection.

One correction to v2 is established by the inspected code: **legacy proposal embeddings use CLS pooling with a 512-token limit**, not the mean pooling stated in v2. Review embeddings use mean pooling through a token-limited helper. Complete-content chunk pooling is a new measurement version. The current NOVO `set_metrics()` helper implements spread and Vendi; migrating to NOVO interfaces alone does not preserve the entire NCEMS facet battery.

The resumed November 24 analysis composes `ncems_20261123_full_seqreviews_v2` with `ncems_20261124_gemini_sequential_recovery_v1`, under the new analysis identity **`ncems_20261124_complete_v3`**: **178/207 AI proposals and 646/765 AI reviews**, plus all **23 applicant proposals and 85 human reviews**. The 23 recovered Gemini sequential proposals replace their original failed/blocked logical slots, preserving the original attempts and scheduled denominators. They are not additional scheduled proposals. All **201 P05 and 731 P10 measurements** returned and parsed; all are retained as accepted, unverified. The prior `ncems_20261124_observed_v1` snapshot remains archived unchanged. This is an observed-output analysis, not a completed-generation claim: other refusals, incomplete chains, unattempted slots and the unresolved Gemini review request remain explicit. Existing NOVO outputs are unchanged.

## Data Used (Actual)

### Corpus and analysis units

| Data component | Historical inventory / planned rerun | Unit and qualification |
|---|---|---|
| Applicant proposals | 23: 12 y1 and 11 y2 | One analytical call; retain original cohort labels and current source hashes |
| New AI proposals | 23 per model × 3 models × 3 G conditions = **207 per complete generation replicate** | One complete proposal per scheduled slot; 69 AI proposals per condition |
| Human textual reviews | Historical inventory: 85; 2–5 per proposal | Verify distinct eligible reviewer/target records and recompute each target's R_i before scheduling |
| New AI reviews | R_i per model/target/condition; if sum R_i = 85, **765 per complete review replicate** | 255 AI reviews per condition; replaces the legacy 345 per condition / 1,035 total |
| Proposal master | Up to 23 human + 69 AI = 92 records per condition/replicate | Shared human records are not independent observations each time they appear |
| Review master | If all 85 human reviews qualify, up to 85 human + 255 AI = 340 records per condition/replicate | Actual representation availability may be smaller; do not retain fixed 430-row assertions |
| Human scores | Legacy: 14 targets with any score; 13 with at least two | Reconcile source values and verified anchors; textual and scored panel sizes differ |
| Funding outcomes | Legacy: 14 funded and 9 not funded; scored subset 8/6 | Analysis-only institutional outcomes, withheld from generation and measurement |
| Reference literature | Legacy manifest: 39,538 articles, 12 non-outlier regions, MeSH index | Revalidate source membership; legacy vectors/map are not automatically compatible with new encoders |
| Representations | P05 abstract and complete components; P10 appraisals/component/stance views | Multiple measurements of the same records, not additional samples |
| Encoders | SPECTER2 primary; BioLinkBERT-large robustness | Separate vector spaces, caches, result tables and figures |

These workload counts assume complete eligibility, persona coverage and successful generation. Preserve scheduled, attempted, returned, accepted and representation-available counts separately. Failures do not justify silently reducing the original generation target. A missing component is not necessarily a failed proposal.

Freeze generation, review-text, score, persona, component and calibrated-coverage eligibility with reasons. A source excluded from one endpoint remains available to other supported endpoints. Preserve genuine repeated scientific content and short substantive reviews. Do not label applicant-submitted writing as proven unaided human writing.

### Model versions and generation settings

| Role | Exact selected model / encoder | Scope |
|---|---|---|
| GPT generation | `gpt-5.6-sol` | All G and R conditions |
| Claude generation | `claude-opus-5-5` | All G and R conditions |
| Gemini generation | `gemini-4-carbon` | All G and R conditions |
| P05/P10 measurement | `gemini-3.8-flash` | Same prompt/settings across human and all AI sources |
| Primary embeddings | `michiyasunaga/BioLinkBERT-large` | Pinned model/tokenizer revision; complete-content token pooling |
| Robustness embeddings | `allenai/specter2_base` + `allenai/specter2` proximity adapter | Pinned base, tokenizer and adapter revisions; separate model-specific encoding path |

Use the selected generation IDs consistently across conditions within each family. NOVO's current starting settings are 32,768 output tokens with medium reasoning/effort/thinking as supported by each provider. These are provider-specific controls, not evidence of identical internal compute. Freeze supported settings after compatibility/format checks; do not carry forward temperature 0.9 blindly when it is unsupported or incompatible. Log requested and returned model IDs, settings, dates, usage and finish/refusal status.

P05/P10 adopt Flash medium thinking and Google Batch transport with the current output allowance. GPT, Claude and Gemini independent/persona proposal and review requests use their provider's Batch API. Sequential proposals and R-focus-diverse reviews, including each chain's first slot, use standard transport and explicit dependencies. Batch submission packages separate requests; it is not the retired shared-response batch-generation condition. Never silently fall back from Batch to standard-price requests.

Technical checks must not choose prompts or encoders according to whether they produce the desired compression effect. No silent fallback to another model. Freeze the number of independent generation replicates/chains in the run configuration before the main run; the counts above are per replicate and do not imply an unapproved larger workload. With one chain per cell, sequential results describe that realized chain and do not estimate between-chain variability.

### Data locations and provenance

Retain the actual NCEMS source root and call material: `data/NCEMS-data/` and `data/NCEMS-data/call_and_info.json`. New artifacts use distinct run/analysis namespaces; the following are **proposed destinations**, not existing-output claims:

```text
configs/ncems/{run_id}.yaml
prompts/ncems/{prompt_version}/
data/NCEMS-data/generated/{run_id}/
data/NCEMS-data/prepared/{analysis_version}/
data/NCEMS-data/embeddings/{analysis_version}/{encoder_key}/
results-NCEMS/NCEMS/{run_id}/{analysis_version}/{encoder_key}/
```

Resolve paths from the repository root regardless of the notebook working directory. Do not overwrite legacy `results-NCEMS/archive/tables/` or `results-NCEMS/archive/figures/production/`, and do not write NCEMS records into NOVO roots. Explicitly freeze source file hashes, eligible IDs, the common NCEMS call packet, persona assignments and review-chain policy, exact rendered prompts, model/settings, code/environment versions and measurement policies.

Human source versions may have changed since legacy extraction. Re-extract the current frozen human sources once under the new protocol and reuse those measurements across AI conditions. Reuse cached measurements only when source hash, prompt/schema, model/settings and acceptance policy match. Preserve raw responses and repair logs. Outcomes and source-origin labels must not enter model-visible extraction inputs; generators receive no applicant proposal titles/text, reviews or outcomes, except the complete applicant dossier required for review generation.

## Prepared Data Inventory (`01a` / `01b`)

Here **D = `data/NCEMS-data`**, **V = analysis version**, **E = encoder key**, and **C = task-specific condition**. Table names below define intended contracts; implementation may choose equivalent serialized formats while recording schema versions.

| Prepared artifact | Contents and contract | Producer → consumer |
|---|---|---|
| `source_manifest`, `call_packet`, `eligibility_manifest` | One analytical call, immutable source hashes, cohort metadata, verified/study-defined rules and endpoint eligibility | Setup → all stages |
| `generation_schedule`, `generation_records` | Model, condition, replicate/chain, slot, request/attempt, status, usage, history IDs/hashes and selected response | `00a`/`00b` → measurement and yield analyses |
| `persona_cards`, `persona_assignments`, `review_chain_policy` | Sanitized evidence separately from administrative identity mapping; persona assignments fixed across models; isolated full-prior-review histories | Setup → generation |
| `proposal_components`, `scientific_abstracts` | All P05 items, aims, relationships, quotes, missingness, abstract sentence mappings and omissions | `00c` → `01a`, coverage and audits |
| `review_claims`, `review_mapping_status` | P10 appraisals, stance, component labels, review evidence, optional item mapping and warnings | `00c` → `01b`, attention and claim analyses |
| `measurement_index`, `measurement_validation` | Source-to-response linkage, repairs, acceptance policy, warnings and representation availability | `00c` → preparation and sensitivity analyses |
| `proposal_master`, `review_master` | Stable IDs, source/model/condition/replicate metadata, representation references; no hardcoded complete-yield assumptions | `01a`/`01b` → analyses |
| `component_presence`, `review_attention` | Full eligible denominators, content presence and source absence versus extraction/mapping failure | `01a`/`01b` → `02`/`03` |
| `embeddings/V/E`, `embedding_manifest` | One vector per proposal/component or review/component/stance; exact encoder provenance, content coverage and normalization | `01a`/`01b` → metrics |
| Pairwise distances and literature-neighbor caches | Encoder- and representation-specific matrices with checked UID order | `01a`/`01b` → facets and mapping |
| `review_panel_registry`, `score_panel_registry` | Target-level R_i text/score counts, eligible members and matched comparison memberships | `01b` → `03` |
| `matched_sample_registry` | Seeds and IDs for without-replacement matching; common-support subsets and model-mixture rule | Preparation/analysis → reproducibility |
| `coverage_partitions`, `coverage_matches` | Disjoint calibration/reference/target IDs, equal AI/human reference sizes and matching provenance | Coverage preparation → `04` |
| Literature corpus, MeSH index and maps | Frozen source corpus, encoder-specific vectors/mappings; region labels derived from literature only | `01a` → domain coverage |
| Preparation manifests | Source/measurement/encoder/config hashes, UID order, schemas, field availability and artifact paths | `01a`/`01b` → all consumers |

**Component contract.** Primary types are `research_question`, `hypothesis`, `methods`, `datasets` and `contribution`. Preserve `system_scope`, `validation`, `preliminary_evidence`, `feasibility`, `resources` and `other_scientific_details` when stated. Retain all substantive aims and source-supported links such as tests, addresses, uses data and supports intended contribution. One representation per proposal/component contains its substantive items; item count does not multiply the proposal's statistical weight.

Keep `present`, `not_stated`, `explicitly_absent`, `not_applicable` and `unresolved` distinct. Preserve proposed-versus-completed status, uncertainty and negation. A missing hypothesis may be appropriate to the project. Empty components are not embedded as placeholder prose or converted to zero diversity. Distinguish source-level absence from absent/failed extraction and unusable returned text.

### Preparation sections replacing the old single notebook

`00c` supplies P05/P10 measurement records. `01a` assembles complete component texts and scientific abstracts, prepares literature representations and embeds proposals. `01b` assembles substantive appraisal views, attention counts, stance views, native target panels and separate scored-panel metadata. The human measurements are shared across AI conditions rather than regenerated for each condition.

**BioLinkBERT construction:** start from NOVO's 448-content-token chunks with 64-token overlap, leaving room for special tokens. Assign each source token position to one chunk for pooling; overlapping positions provide context but do not contribute twice. Mean-pool assigned non-special/non-padding token vectors, aggregate by assigned-token count and L2-normalize. Preserve every chunk and coverage assignment. Record settings and pinned revisions before analysis; no silent 512-token-prefix representation.

**SPECTER2 construction, for NCEMS and NOVO:** use the base model plus the active proximity adapter and its first-token document representation. The [official implementation](https://github.com/allenai/SPECTER2) documents title-plus-abstract inputs and a 512-token limit. Do not use the generic BioLinkBERT mean-token encoder unchanged. For the main encoder comparison, embed the same scientific text fields without adding source-specific titles or administrative labels. Inputs exceeding the model limit use an explicitly versioned extension: deterministic content chunks, first-token vectors per chunk, aggregation weighted by newly covered content tokens, then L2 normalization. This weighting does not make a CLS vector a token-exact additive representation; record overlap and aggregation limitations. A native title-plus-abstract sensitivity, if used, is separately labeled because its input differs.

Pin SPECTER2 base/tokenizer/adapter commits and freeze chunk settings before effects are inspected. Component and review embeddings are applications beyond its documented paper input format; examine suitability rather than assuming scientific validity. Apply the same branch to both datasets, without changing NOVO's generation scope. Recompute within each encoder; never combine BioLinkBERT and SPECTER2 vectors in one distance matrix or compare their raw distance scales as interchangeable.

Full P05 components remain separate from the abstract. No component inventory is reconstructed from a short abstract. Cosine distance is 0 for identical normalized vectors; similarity is 1. UMAP is for display, not hypothesis testing. When a reference corpus enters a comparison, encode it with the same encoder/aggregation policy as the corresponding proposal view and version all affected caches/maps.

### Output table inventory

New outputs live under the versioned NCEMS results root, with task, condition, model, representation, component, stance, replicate and encoder recorded in table columns and/or subdirectories.

| Output | Meaning |
|---|---|
| `generation_yield` / `measurement_availability` | Scheduled versus available records; failure, acceptance and representation-specific denominators |
| `facet_diversity_tests` / `facet_values` | Supported metrics, effects, inference method, raw/adjusted p-values where valid, intervals and support flags |
| `facet_review_paired_long` | Per-target human/AI panel values and effects |
| `component_presence` / `review_component_attention` | Presence and attention counts/rates, full denominators and missingness types |
| `component_contrasts` / `condition_contrasts` | Direct contrasts, matched support, test/interval provenance and residual human gaps |
| `facet_diversity_curves`, `matched_sample_registry` | Matched draws, curves and exact members; descriptive draws are not independent replications |
| `coverage_geometry`, `calibrated_omission`, `linked_coverage` | Geometric and scientifically calibrated endpoints kept separate |
| `domain_coverage` / `simpson_diversity` | Literature/MeSH breadth and effective occupancy; embedding and categorical diversity distinguished |
| `review_claim_comparison` | Source-linked matching and examples with mapping/validation status |
| `score_decision_analysis`, `decision_outcome_summary` | Matched scores, ranking and funding analyses with eligibility/class counts |
| `encoder_robustness` / `representation_audit` | Same-support results across encoders, abstract omissions, length and acceptance-policy sensitivities |
| `double_compression_summary` | New-run synthesis; historical estimates appear only in explicitly labeled legacy comparisons |

## Experiment Conditions

| Condition | Input and execution | Main contrast |
|---|---|---|
| **G-independent** | Common NCEMS packet; fresh request for one complete proposal plus memory summary; no previous proposals | Primary proposal comparison with the human set |
| **G-sequential-different** | Same packet/settings/output contract; prior-summary context and substantive differentiation instruction | Sequential minus independent; also report remaining human gap |
| **G-persona** | Same independent request plus supported applicant/team scientific expertise | Persona minus independent; also report remaining human gap |
| **R-independent** | Complete human proposal dossier and common NCEMS rubric; R_i fresh requests | Primary within-target appraisal comparison |
| **R-focus-diverse** | Same dossier/rubric; fresh first review, then all previous reviews from that target/model/replicate and an instruction to adopt a distinct scientific evaluation focus; standard requests | Focus-diverse minus independent |
| **R-persona** | Same independent review inputs plus supported reviewer expertise | Persona minus independent |

Use these distinct identifiers in new artifacts. Do not relabel legacy `baseline` records as independent or legacy `one_at_a_time` records as sequential. Generation and review conditions are separate axes; there is no required G×R factorial, and AI reviews do not switch to AI-generated targets.

**Prompt objective and format:** adopt NOVO's language about a meaningful scientific contribution, coherent question–approach–evidence relationships, faithful uncertainty and no invented evidence/resources/citations. Substitute NCEMS instructions, scientific scope, format and rubric. Distinguish actual call requirements from study-defined formatting; do not copy NOVO's blanket “numeric scoring unavailable” statement when NCEMS anchors are verified. Keep scientific narrative separate from administrative completion flags, resource assumptions and score metadata. Give the same format/length policy across conditions; never reveal historical human reviews to match their content or exact individual length.

**Shared soft length guidance:** adopt NOVO's within-call human-median ±20% policy, pooling the two NCEMS cohorts as one call. The current sources yield a 2,305-word proposal target (soft range 1,844–2,766) from original main proposal texts, excluding generation memory, and a 349-word total review-narrative target (279–419) across all criterion rationales plus the overall assessment, excluding numeric ratings. Freeze the computed policy with the source snapshot and use it across every model/condition. These are study-defined targets, not historical hard limits; retain substantive outputs outside the ranges. See [the rendered-request review](implemntation/NCEMS_request_review_20261123.md).

**One-pass generation:** each successful proposal request returns a complete proposal and a 150–250-word memory summary. Use the current NOVO source-anchor instruction, with the opening eight words copied exactly from the designated generated scientific body; record the adapted field/section contract. The anchor proves document linkage, not summary fidelity. Keep memory within the frozen 6,000-byte serialized title/card bound. The summary is generation metadata, not the P05 analytical abstract. No preliminary idea, expansion, revision, candidate ranking or novelty-based selection stage is scheduled.

**Sequential context:** slot 1 is a fresh P01 request within that chain, not a reused independent-condition proposal. At slot k, supply all k−1 predecessor summaries when there are at most 20; otherwise uniformly sample 20 without replacement from the whole preceding chain using a frozen per-step seed. Present selected summaries chronologically. For N=23, the cap changes the contexts at slots 22 and 23. Do not force the most recent predecessor into memory or select by similarity/quality. Retain exact IDs, hashes, order and chain position; do not rely on hidden provider session state. This tests history plus differentiation, not either factor in isolation, and is not compute-matched to independent generation.

**Personas:** enable both G-persona and R-persona. Build sanitized publication-supported profiles. By explicit user decision, NCEMS applies no publication-date or cohort-deadline cutoff: missing dates and later publications do not block persona eligibility. Supplied dates may remain as source metadata without an admissibility claim. Use the same profile assignments across models; keep administrative target linkage out of prompts. Applicant/team and reviewer profiles have distinct roles. No target-derived clues, invented expertise, demographic stereotypes, impersonation or fine-tuning claim. Audit coverage before scheduling; missing profiles remain explicit rather than silently disabling the condition or substituting generic characters. If reviewer profiles are synthetic perspectives rather than historical-reviewer matches, label that distinction.

**Sequential review focus:** R-focus-diverse is a separate chain of exactly R_i reviews for each human target, model and replicate. Slot 1 is a fresh P08 review, never copied from R-independent. For slot k, P13 receives the same complete dossier/rubric plus all k−1 preceding complete AI reviews in chronological order, including their rationales and scores. Ask the model to choose and state a distinct scientific evaluation focus that earlier reviews emphasized less, while completing the same scored NCEMS form. Do not preassign a focus catalog, prescribe verdicts or manufacture disagreement; agreement and similar scores are allowed. Save the chosen `evaluation_focus` as metadata outside P10 appraisal embeddings. Never provide historical human reviews or another target/model/replicate history. R-persona remains independent and adds expertise only. Use standard transport for the entire chain, including its seed; a failed predecessor blocks the remaining chain. Freeze `full_prior_reviews_v1` and the new prompt bundle, preserving exact context hashes. This tests prior-review exposure plus focus differentiation jointly; within-panel reviews are dependent, so resample targets/panels or independently generated chain replicates, not review slots.

**Failure policy:** adopt NOVO's current one-attempt future-generation policy, retaining refused, truncated and invalid slots with no automatic model fallback, replacement draws or token escalation. Deterministic local JSON syntax repair is permitted when it preserves returned scientific strings and logs every repair. A terminal failed sequential predecessor blocks successors; preserve the accepted prefix and do not relabel it a complete chain. Unknown provider outcomes require reconciliation before resubmission. Keep repetitive or weak scientific outputs. Measurement acceptance is separate from generation acceptance.

### Cross-condition comparison plan

Compare the same exact model and measurement branch against the shared human reference. Match proposal sizes without replacement and review panels within the same human target. Native complete-set results and available-output sensitivities have different estimands and must be labeled separately. Failure-adjusted matching describes successfully delivered output, not hypothetical complete performance.

Report all three models explicitly. A mixed-model portfolio is secondary: freeze its model-mixture rule, match total proposal/panel size and report composition. With N=23, a balanced three-model draw can rotate which family supplies 7 rather than 8 proposals; define the rotation/seed without observing results. Do not allow differential model failure to change the mixture silently. The full 69-proposal union answers a different size/budget question.

Test condition effects directly on common supported records/targets, and report both improvement over independent prompting and the residual human–AI difference. No stable model ranking is presupposed. Persona and focus conditions add different kinds of context; both sequential conditions combine prior-output exposure with differentiation, operating on proposals and scientific evaluation focus respectively. Repeated human references, subsample draws, extracted items and encoder branches do not increase independent sample size.

## Completed Analyses and Results

**All nine notebooks completed under `ncems_20261124_complete_v3` with both scientific encoders.** The 23 recovered Gemini sequential proposals are included. The tables below are actual new-run results; historical results remain in [v2](implemntation/analysis_plan_v2.md). No old effect, p-value, interval or figure is carried into this run.

### Main pooled results — SPECTER2 (December 9 reporting priority)

The three models are pooled within each condition; match 23 proposals with 1,000 without-replacement draws. Review panels match the actual human panel size within target. Entries are AI/human ratios; values below one indicate lower AI diversity. Review “sequential” corresponds to focus-diverse reviewing.

| Condition | Proposal spread | Proposal Vendi | Review appraisal spread | Effective literature regions, AI (human = 6.373) |
|---|---:|---:|---:|---:|
| Independent | 0.347 | 0.719 | 0.517 | 2.933 |
| Sequential / focus-diverse | 0.735 | 0.883 | 0.602 | 5.901 |
| Persona | 0.708 | 0.867 | 0.515 | 6.111 |

SPECTER2 shows lower proposal spread and effective richness in all three conditions. Sequential and persona generation approach the human literature-region value under archived labels; independent generation is more concentrated. AI review spread is approximately 52–60% of human spread. These are observed-pool descriptive comparisons, not population significance claims or isolated prompt effects; available model proportions differ by condition.

BioLinkBERT robustness gives proposal spread ratios 0.468/0.826/0.724, Vendi 0.855/0.951/0.925, review spread 0.434/0.480/0.428, and archived-label effective regions 2.832/1.906/3.531 against human 4.372. The direction of spread compression persists; the sequential/persona literature ordering differs across encoders.

![Main SPECTER2 proposal results](../../results-NCEMS/figures/production/Fig2.png)

![Main SPECTER2 literature and all-23 core–edge results](../../results-NCEMS/figures/production/Fig3.png)

![Main SPECTER2 review results](../../results-NCEMS/figures/production/Fig4.png)

![Main SPECTER2 component results](../../results-NCEMS/figures/production/Fig5.png)

The all-23 SPECTER2 peripherality–miss correlation is 0.748; density-tertile miss rates are 25.6%/8.9%/60.7%. Density ties make the first two groups sensitive to ordering, so the main claim concerns the continuous association and elevated edge omission, not a monotonic three-group trend. BioLinkBERT robustness gives 0.721 and 17.6%/44.0%/89.8%. These remain geometric counterpart analyses, not literal unique-idea counts. The disjoint C6/H8/T9 comparison is retained as FigS1.

### Facet definitions and reference values

| Facet / endpoint | Operational measure | Interpretation and support |
|---|---|---|
| Spread | Mean within-set/panel pairwise cosine distance | Dispersion in the declared representation; at least two substantive vectors |
| Richness | Vendi q=1 from normalized similarity-kernel eigenvalues | Effective diversity, not a literal idea count; at least two substantive vectors |
| Evenness | Close-neighbor excess relative to a declared same-size reference | Positive indicates more clumping; neighborhood/support rules must be explicit |
| Geometric coverage | Human/AI neighborhood coverage in a common encoder space | Geometry only; newly calibrated reference values, not inherited v2 thresholds |
| Scientific coverage | Component and linked-contribution matching with source evidence | Scientific equivalence/omission language requires calibrated matching |
| Domain coverage | Literature/MeSH breadth and effective region occupancy | Secondary; use compatible frozen literature vectors/maps |
| Dimensionality | Participation ratio/effective rank | Diagnostic retained in reproducibility outputs |
| Displacement | MMD², with optimal transport where supported | Cloud-position difference; separate from diversity |
| Component presence | Present/absent/applicable/unresolved counts | Absence is an endpoint, not a zero vector |
| Review attention | Fraction of eligible reviews/panels appraising a component | Distinguish source non-mention from missing extraction |
| Appraisal diversity | Spread/richness among substantive appraisals of a component/stance | Conditional on attention; match contributing-review counts |

Retain the historical facet mathematics where appropriate, with explicit new support/reference contracts. Test the migration of evenness, coverage, displacement, dimensionality and domain metrics; the newer spread/Vendi helper is not a full replacement. Do not use a historical review self-coverage value or literature-region count as the new run's observed reference.

### Statistical reading conventions

**Primary endpoints:** independent-condition whole-proposal abstract spread, whole-proposal abstract Vendi q=1, and within-target whole-appraisal spread, separately for all three models. The original November protocol designated a **nine-test BioLinkBERT family**, with Holm correction conditional on valid inference. On December 9 the user changed the reporting priority to SPECTER2, with BioLinkBERT as robustness. The current report remains descriptive; this retrospective change does not create confirmatory tests, adjusted claims or additional independent samples. Report effect sizes and support even where inference is unavailable.

Use `log(D_AI / D_H)` for positive spread/richness endpoints, with exponentiated ratios available for display. Reviews compare matched panels within the same target and summarize target effects with equal target weights. Zero/undefined metrics have explicit flags and separately specified difference-based sensitivity; do not add arbitrary epsilons. Evenness, omission differences and displacement retain their own units.

**Single-call inference:** no NOVO across-call/family bootstrap is applicable to the pooled NCEMS call. Preserve the fixed finite human reference and distinguish uncertainty over sampled outputs from generalization to other funding calls. Independent complete proposal sets/chains, where repeated, estimate generation variability; subsamples within one set do not. Reviews retain target pairing and account for repeated reviewer identity where the records permit it. Cohort stratification is a sensitivity, not two-call replication.

Before computing inferential results, freeze and validate a metric-specific inference manifest specifying the estimand, resampling/permutation unit, null, exchangeability assumptions, interval method, repeated-reviewer handling and independent replicate count. Independent/persona proposal label permutations, if used, require a stated exchangeability justification and are not randomized-treatment tests. Do not permute individual sequential slots as independent observations. Without an adequate chain-level design, sequential contrasts remain descriptive with size-matching variation clearly labeled. Do not bootstrap texts with replacement inside Vendi/coverage sets, which would inject artificial duplicates; resampling scalar paired effects is a different operation whose assumptions must also be stated.

The precise single-call inferential implementation remains an engineering/statistical validation task, not an outstanding change to the accepted study scope. Do not emit confirmatory p-values merely because a helper exists. Historical subsample tail proportions must not be described as permutation p-values. If retaining a paired sign-balance effect, name it accurately rather than standard Cliff's delta or rank-biserial correlation.

Define secondary multiplicity families in advance for component heterogeneity, presence, condition contrasts, review attention/stance and calibrated omission, spanning the models/endpoints actually tested. Use BH within named secondary families; report unadjusted and adjusted results. Test direct component/condition contrasts rather than comparing significance labels. The nine-test primary family does not absorb every secondary facet. Null results do not establish equivalence; any equivalence claim needs a prespecified meaningful margin and precision.

### November 24 observed-output analysis settings

The [frozen analysis settings](../../configs/ncems/analysis_20261124_complete_v3.json) retain 32 without-replacement size-matching draws when the native human and AI sizes differ, 64 same-size pooled references for close-neighbor excess, and neighborhood k=3. All reported effects are descriptive under `descriptive_v1`; matching ranges are sensitivity ranges, not confidence intervals. The frozen file retains the original BioLinkBERT designation as execution provenance; the December 9 reporting policy takes precedence for presentation. No confirmatory p-values or Holm-adjusted claims are emitted without a justified inference design. Each sequential condition has one attempted chain per model, so between-chain variability is unavailable.

Scientific encoders use pinned local weights: BioLinkBERT-large revision `1eb6d81c5fc1c42d3a43c71956b0e526558ae053`; SPECTER2 base `3447645e1def9117997203454fa4495937bfbd83` with proximity adapter `2081559630a80fc5851d8f798a05ba81e9468089`. Complete-content encoding uses 448 content-token chunks and 64-token overlap, assigning each token once to pooling. GPU batches of eight were checked against scalar encoding on short, long and literal-SEP inputs (maximum absolute coordinate differences below 5.4×10⁻⁷ for BioLinkBERT and 8.5×10⁻⁸ for SPECTER2). The loaded SPECTER2 adapter was verified to change outputs. No randomly initialized or fixture encoder supplies experimental results.

The fixed PubMed snapshot contains **39,538 unique articles**, including **39,172 with abstracts**, with a declared retrieval window of **2010-01-01 through 2026-05-25** (three records lack publication dates). All articles with title/abstract content are re-encoded separately under both encoders; 366 title-only records are retained. This is a shared retrospective literature reference, not a historical pre-call corpus. The November full-space sensitivity maps fit MiniBatchKMeans to literature vectors alone (12 clusters, n_init=10, batch_size=1,024, seed=20261120). Main literature-region reporting instead uses the archived BERTopic article labels under the December 9 policy, joined to each encoder’s current nearest PMID. Twelve retains the earlier analysis's resolution; the vectors, centroids and assignments are new, and the old UMAP map is not reused. A proposal view receives its nearest article's region and the union of MeSH terms from its ten nearest articles. These are exploratory literature-relative breadth measures, not novelty or verified scientific categories. A literature-only PCA is saved for display; all metrics remain in the original encoder space.

Geometric omission uses one fixed, disjoint split of present human representations: **C=6 calibration, H=8 reference, T=9 targets** when all 23 are present. The cutoff is the 90th percentile of C-to-H nearest cosine distances, independently for each encoder/view. Neither T nor AI vectors determine it. The AI reference A has eight available proposals, sampled with seed 20261120. Views with insufficient human or AI support are unavailable. This small, single-split result is geometric screening only; source-linked scientific recovery and recognition correctness remain unavailable without independent reference evidence. Skipping audits does not turn geometric thresholds into scientific equivalence.

All returned measurements remain accepted, unverified. Technical source-quote/schema diagnostics and soft abstract-length targets are reported without rejecting returned science or fabricating missing components. Review extraction receives P05 components as optional mapping context, while appraisals must come from the review itself. Numeric scores remain separate from semantic embeddings.

The derived review views use `canonical_plural_aliases_v1`: `method`→`methods`, `dataset`→`datasets`, `resource`→`resources`, and `other_scientific_detail`→`other_scientific_details`. Only these unambiguous label variants are merged; raw P10 records, appraisal wording and stances remain unchanged. The versioned analysis records the alias policy and raw-label counts. Direct condition/component/stance contrasts cover the five primary scientific components and whole views. Supplemental literal labels remain in presence and individual-view facet tables, without an unrestricted all-pairs contrast expansion.

### Compact Results Table

All estimates below are descriptive for one pooled NCEMS call. Proposal entries show **AI/human spread / Vendi q=1** and matched proposal count. Review entries show **AI/human whole-appraisal spread**, with the number of supported proposal targets; they exponentiate equal-target mean log effects. A value of 1 means equal geometry under that encoder. These are not counts of ideas, quality scores, confidence intervals or significance tests.

#### Generation yield

| Task | Model | Independent | Sequential / focus-diverse | Persona |
|---|---|---|---|---|
| proposal | GPT-5.6 | 23/23 | 4/23 | 23/23 |
| proposal | Claude Opus 5.5 | 22/23 | 23/23 | 14/23 |
| proposal | Gemini 4 | 23/23 | 23/23 | 23/23 |
| review | GPT-5.6 | 85/85 | 85/85 | 85/85 |
| review | Claude Opus 5.5 | 63/85 | 63/85 | 63/85 |
| review | Gemini 4 | 85/85 | 32/85 | 85/85 |

Failures and unattempted slots stay in the scheduled denominator. The recovered Gemini chain occupies its original 23 logical slots. GPT sequential is only a four-proposal prefix; Claude has incomplete independent/persona cells.

#### Generation primary results

**SPECTER2 (primary).**

| Model | Independent | Sequential | Persona |
|---|---|---|---|
| GPT-5.6 | 0.300 / 0.701 (n=23) | 0.595 / 0.894 (n=4) | 0.685 / 0.857 (n=23) |
| Claude Opus 5.5 | 0.265 / 0.691 (n=22) | 0.782 / 0.906 (n=23) | 0.771 / 0.908 (n=14) |
| Gemini 4 | 0.227 / 0.675 (n=23) | 0.625 / 0.839 (n=23) | 0.636 / 0.839 (n=23) |

**BioLinkBERT (robustness).**

| Model | Independent | Sequential | Persona |
|---|---|---|---|
| GPT-5.6 | 0.367 / 0.830 (n=23) | 0.492 / 0.917 (n=4) | 0.614 / 0.897 (n=23) |
| Claude Opus 5.5 | 0.355 / 0.829 (n=22) | 0.772 / 0.941 (n=23) | 0.783 / 0.948 (n=14) |
| Gemini 4 | 0.322 / 0.819 (n=23) | 0.653 / 0.909 (n=23) | 0.634 / 0.902 (n=23) |

#### Review primary results

**SPECTER2 (primary).**

| Model | Independent | Focus-diverse | Persona |
|---|---|---|---|
| GPT-5.6 | 0.374 (23/23 targets) | 0.521 (23/23 targets) | 0.338 (23/23 targets) |
| Claude Opus 5.5 | 0.369 (16/23 targets) | 0.584 (16/23 targets) | 0.404 (16/23 targets) |
| Gemini 4 | 0.375 (23/23 targets) | 0.468 (8/23 targets) | 0.389 (23/23 targets) |

**BioLinkBERT (robustness).**

| Model | Independent | Focus-diverse | Persona |
|---|---|---|---|
| GPT-5.6 | 0.245 (23/23 targets) | 0.357 (23/23 targets) | 0.244 (23/23 targets) |
| Claude Opus 5.5 | 0.277 (16/23 targets) | 0.436 (16/23 targets) | 0.281 (16/23 targets) |
| Gemini 4 | 0.322 (23/23 targets) | 0.425 (8/23 targets) | 0.310 (23/23 targets) |

Review comparisons match contributing review counts within each target and weight supported targets equally. Different rows may use different targets; direct condition contrasts use common targets and slots. Missing reviews or one-review component panels do not imply zero diversity.

#### Field-specific spread

**SPECTER2 primary: proposals, conditional component spread.**

| Model | Condition | Research question | Hypothesis | Methods | Datasets/materials | Contribution |
|---|---|---|---|---|---|---|
| GPT-5.6 | G-independent | 0.417 (n=23) | 0.543 (n=16) | 0.441 (n=23) | 0.413 (n=23) | 0.479 (n=23) |
| GPT-5.6 | G-sequential-different | 0.928 (n=4) | 0.797 (n=4) | 0.627 (n=4) | 0.482 (n=4) | 0.686 (n=4) |
| GPT-5.6 | G-persona | 0.803 (n=23) | 0.911 (n=16) | 0.727 (n=23) | 0.738 (n=23) | 0.798 (n=23) |
| Claude Opus 5.5 | G-independent | 0.314 (n=22) | 0.508 (n=16) | 0.418 (n=22) | 0.260 (n=22) | 0.370 (n=22) |
| Claude Opus 5.5 | G-sequential-different | 0.878 (n=23) | 0.923 (n=16) | 0.693 (n=23) | 0.724 (n=23) | 0.816 (n=23) |
| Claude Opus 5.5 | G-persona | 0.915 (n=14) | 0.956 (n=14) | 0.802 (n=14) | 0.792 (n=14) | 0.829 (n=14) |
| Gemini 4 | G-independent | 0.330 (n=23) | 0.426 (n=16) | 0.416 (n=23) | 0.314 (n=23) | 0.448 (n=23) |
| Gemini 4 | G-sequential-different | 0.705 (n=23) | 0.935 (n=16) | 0.557 (n=23) | 0.553 (n=23) | 0.733 (n=23) |
| Gemini 4 | G-persona | 0.675 (n=23) | 0.838 (n=16) | 0.750 (n=23) | 0.713 (n=23) | 0.738 (n=23) |

**SPECTER2 primary: reviews, conditional component spread.**

| Model | Condition | Research question | Hypothesis | Methods | Datasets/materials | Contribution |
|---|---|---|---|---|---|---|
| GPT-5.6 | R-independent | 0.744 (t=21) | 0.446 (t=9) | 0.394 (t=23) | 0.496 (t=23) | 0.664 (t=21) |
| GPT-5.6 | R-focus-diverse | 0.764 (t=20) | 0.654 (t=9) | 0.508 (t=23) | 0.600 (t=23) | 0.787 (t=23) |
| GPT-5.6 | R-persona | 0.707 (t=21) | 0.676 (t=9) | 0.371 (t=23) | 0.460 (t=23) | 0.743 (t=22) |
| Claude Opus 5.5 | R-independent | 0.867 (t=15) | 0.582 (t=5) | 0.443 (t=16) | 0.516 (t=16) | 0.736 (t=16) |
| Claude Opus 5.5 | R-focus-diverse | 0.897 (t=15) | 0.854 (t=5) | 0.610 (t=16) | 0.733 (t=16) | 0.887 (t=16) |
| Claude Opus 5.5 | R-persona | 0.790 (t=15) | 0.662 (t=5) | 0.388 (t=16) | 0.502 (t=16) | 0.723 (t=14) |
| Gemini 4 | R-independent | 0.688 (t=21) | 0.528 (t=7) | 0.416 (t=23) | 0.553 (t=23) | 0.688 (t=22) |
| Gemini 4 | R-focus-diverse | 0.824 (t=6) | 0.467 (t=2) | 0.501 (t=8) | 0.588 (t=8) | 0.845 (t=8) |
| Gemini 4 | R-persona | 0.738 (t=20) | 0.704 (t=7) | 0.411 (t=23) | 0.583 (t=23) | 0.745 (t=21) |

**BioLinkBERT robustness: proposals, conditional component spread.**

| Model | Condition | Research question | Hypothesis | Methods | Datasets/materials | Contribution |
|---|---|---|---|---|---|---|
| GPT-5.6 | G-independent | 0.353 (n=23) | 0.477 (n=16) | 0.402 (n=23) | 0.297 (n=23) | 0.423 (n=23) |
| GPT-5.6 | G-sequential-different | 0.661 (n=4) | 0.597 (n=4) | 0.554 (n=4) | 0.397 (n=4) | 0.535 (n=4) |
| GPT-5.6 | G-persona | 0.581 (n=23) | 0.859 (n=16) | 0.602 (n=23) | 0.455 (n=23) | 0.649 (n=23) |
| Claude Opus 5.5 | G-independent | 0.351 (n=22) | 0.529 (n=16) | 0.343 (n=22) | 0.203 (n=22) | 0.429 (n=22) |
| Claude Opus 5.5 | G-sequential-different | 0.721 (n=23) | 0.758 (n=16) | 0.587 (n=23) | 0.522 (n=23) | 0.703 (n=23) |
| Claude Opus 5.5 | G-persona | 0.673 (n=14) | 0.863 (n=14) | 0.645 (n=14) | 0.584 (n=14) | 0.704 (n=14) |
| Gemini 4 | G-independent | 0.352 (n=23) | 0.445 (n=16) | 0.387 (n=23) | 0.231 (n=23) | 0.500 (n=23) |
| Gemini 4 | G-sequential-different | 0.553 (n=23) | 0.821 (n=16) | 0.447 (n=23) | 0.375 (n=23) | 0.621 (n=23) |
| Gemini 4 | G-persona | 0.511 (n=23) | 0.754 (n=16) | 0.612 (n=23) | 0.512 (n=23) | 0.604 (n=23) |

**BioLinkBERT robustness: reviews, conditional component spread.**

| Model | Condition | Research question | Hypothesis | Methods | Datasets/materials | Contribution |
|---|---|---|---|---|---|---|
| GPT-5.6 | R-independent | 0.701 (t=21) | 0.377 (t=9) | 0.340 (t=23) | 0.382 (t=23) | 0.627 (t=21) |
| GPT-5.6 | R-focus-diverse | 0.751 (t=20) | 0.547 (t=9) | 0.390 (t=23) | 0.483 (t=23) | 0.614 (t=23) |
| GPT-5.6 | R-persona | 0.652 (t=21) | 0.522 (t=9) | 0.340 (t=23) | 0.373 (t=23) | 0.610 (t=22) |
| Claude Opus 5.5 | R-independent | 0.768 (t=15) | 0.383 (t=5) | 0.389 (t=16) | 0.400 (t=16) | 0.681 (t=16) |
| Claude Opus 5.5 | R-focus-diverse | 0.918 (t=15) | 0.575 (t=5) | 0.566 (t=16) | 0.572 (t=16) | 0.802 (t=16) |
| Claude Opus 5.5 | R-persona | 0.708 (t=15) | 0.526 (t=5) | 0.388 (t=16) | 0.417 (t=16) | 0.684 (t=14) |
| Gemini 4 | R-independent | 0.727 (t=21) | 0.556 (t=7) | 0.420 (t=23) | 0.497 (t=23) | 0.592 (t=22) |
| Gemini 4 | R-focus-diverse | 0.756 (t=6) | 0.609 (t=2) | 0.498 (t=8) | 0.658 (t=8) | 0.799 (t=8) |
| Gemini 4 | R-persona | 0.727 (t=20) | 0.737 (t=7) | 0.405 (t=23) | 0.503 (t=23) | 0.639 (t=21) |

Presence is reported separately. One review contributes at most one aggregate to each component/stance panel, regardless of claim count. Hypothesis support differs because only 16/23 human proposals contain an extracted hypothesis. Supplemental component labels and stance results remain in the full tables.

#### Exploratory scores and funding

| Model | Condition | Targets | Funded / not | Human AUC | AI AUC | Rank Spearman |
|---|---|---|---|---|---|---|
| GPT-5.6 | R-independent | 14 | 8/6 | 0.771 | 0.438 | 0.557 |
| GPT-5.6 | R-focus-diverse | 14 | 8/6 | 0.771 | 0.542 | 0.654 |
| GPT-5.6 | R-persona | 14 | 8/6 | 0.771 | 0.500 | 0.552 |
| Claude Opus 5.5 | R-independent | 8 | 4/4 | 1.000 | 0.719 | 0.388 |
| Claude Opus 5.5 | R-focus-diverse | 9 | 6/3 | 0.861 | 0.556 | 0.301 |
| Claude Opus 5.5 | R-persona | 8 | 4/4 | 1.000 | 0.656 | 0.217 |
| Gemini 4 | R-independent | 14 | 8/6 | 0.771 | 0.438 | 0.388 |
| Gemini 4 | R-focus-diverse | 2 | 2/0 | Unavailable | Unavailable | Unavailable |
| Gemini 4 | R-persona | 14 | 8/6 | 0.771 | 0.438 | 0.396 |

Human and AI AUCs within each row use identical targets. Rows with different target sets are not model rankings; funding is partly determined by human review and is not independent scientific truth.

#### Model-level spread, richness and full exports

[Compact report and complete tables](../../results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/compact_results.md), [direct common-support contrasts](../../results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/synthesis/contrasts.csv), [encoder robustness](../../results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/synthesis/encoder_robustness.csv), [measurement diagnostics](../../results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/measurement_diagnostics.json), and [notebook execution receipts](../../results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/notebook_execution.json).

![Proposal spread across both encoders and three conditions](../../results-NCEMS/figures/analysis/proposal_encoder_comparison.png)

![Component spread for proposals and reviews](../../results-NCEMS/figures/analysis/compact_component_spread.png)

### Additional generation findings and literature grounding

**Presence and conditional diversity:** for each primary component, report presence/applicability across the full eligible human/AI sets. Conditional diversity uses substantive component representations, matching `n_j = min(n_Hj, n_Aj)` without replacement. Report original presence counts and the matched size. All-absent components are unestimable, not complete compression. Compare component effects on common proposal support as a sensitivity to presence-based selection.

**Relationships and coverage:** retain aim-level question–method–data and intended-contribution links. Similar topical words do not establish scientific equivalence. A linked contribution is recovered only when one candidate preserves its defining relationships; a question in one AI proposal plus a method in another is component availability, not linked recovery. Keep semantic screening and scientific adjudication statuses separate.

**Supplemental calibrated core–edge analysis:** use disjoint human calibration C, reference H and target T subsets within the 23-proposal analytical call. Define peripherality from C; compare the same T against H and an AI subset A of size |H|. Analyze `AI_miss − human_reference_miss` against peripherality. Freeze partition sizes, seeds, rotations, matching thresholds and minimum support before effects. Rotated partitions are dependent reuse of 23 proposals. With this small corpus, report instability or omit unsupported calibrated endpoints; preserve primary diversity even when coverage calibration is infeasible. Unvalidated cosine matching supports geometric omission only.

**Literature grounding:** retain secondary literature-relative breadth/effective-occupancy and MeSH analyses where compatible data exist. Revalidate corpus membership/date policy and re-encode under each analysis encoder. Freeze region construction using literature alone, not the human/AI outcome. By the December 9 user decision, the archived 12-region BERTopic map is the main fixed article-label reference. Join labels by PMID to nearest articles retrieved in each current, compatible encoder space; never mix old and new vectors. The direct full-space KMeans maps are retained as partition sensitivities. Abstract proximity to published work does not establish scientific novelty, quality or absence of prior work. Keep literature retrieval out of P05 and generation.

**Observed proposal findings (November 24):** independent-condition whole-abstract spread is 0.322–0.367 of the matched human value with BioLinkBERT and 0.227–0.300 with SPECTER2. Vendi q=1 ratios are 0.819–0.830 and 0.675–0.701, respectively. These are representation-dependent diversity ratios, not literal fractions of unique ideas. Persona prompting raises whole-abstract spread on common slot support by factors of 1.674/2.437/1.969 (GPT/Claude/Gemini, BioLinkBERT) and 2.283/3.147/2.807 (SPECTER2). Its remaining AI/human gap is visible in the main table. Claude's complete sequential chain also raises spread relative to independent on 22 common slots (2.195× BioLinkBERT; 2.979× SPECTER2). Gemini's recovered 23-proposal sequential chain raises spread by 2.028× (BioLinkBERT) and 2.759× (SPECTER2) on common slots relative to independent generation. Its whole-abstract spread remains 0.653 and 0.625 of human spread, respectively. GPT's four-output sequential prefix still prevents a complete three-model sequential comparison.

All 201 available proposals contain extracted research questions, methods, datasets/materials and contributions. Hypotheses appear in all 178 available AI proposals and 16/23 applicant proposals; hypothesis diversity therefore matches 16 human proposals rather than treating the other seven as zero vectors. Independent dataset/material spread ratios are 0.203–0.297 with BioLinkBERT and 0.260–0.413 with SPECTER2. Research-question ratios are 0.351–0.353 and 0.314–0.417; methods ratios are 0.343–0.402 and 0.416–0.441. Component ordering and effect contrasts must use the saved common-support comparisons, not significance labels.

**Coverage is less robust than spread.** In the fixed nine-target whole-abstract split, BioLinkBERT's human reference misses 0/9 targets while independent AI references miss 4/9 (GPT) or 5/9 (Claude/Gemini). SPECTER2's human reference misses 3/9, versus 2/9 for GPT and 3/9 for Claude/Gemini. Thus this calibration does not establish an encoder-robust excess-omission result. GPT persona misses 0/9 in BioLinkBERT and 1/9 in SPECTER2, despite its spread remaining below human spread; dispersion and reference coverage are distinct endpoints. This is a small, single-split geometric result, not validated scientific loss or recovery.

**Historical November full-space-map sensitivity (superseded for main literature reporting):** The full-space literature maps show less independent-condition breadth: BioLinkBERT assignments occupy two of twelve regions for each AI model versus three for the matched human reference; SPECTER2 assigns Claude/Gemini to one region and GPT to three, versus approximately seven for humans. Neighbour-derived unique MeSH breadth is also lower in these cells. Region evenness is not uniformly lower—for example, BioLinkBERT Claude distributes its outputs more evenly across its two occupied regions. Do not substitute region balance for domain breadth or interpret either as scientific novelty.

### Review fields, scores, claims, and decisions

For each scientific component, distinguish **attention**, **conditional appraisal diversity**, **stance** and **recognition correctness**. P10 measures the first three from what the review actually says. It must not use proposal context to invent a judgment absent from the review. Basic claims/component labels can be extracted without a P05 mapping; optional mapped-item coverage has a separate availability denominator.

R-independent and R-persona receive no forced component checklist. R-focus-diverse changes evaluation priority without prescribing a judgment. Measure within-component appraisal diversity as well as attention breadth, so distributing reviews across different components is not mistaken for diverse judgments of the same component. Keep focus labels, dossier limitations, score metadata and compatibility codes out of scientific embeddings.

All review conditions retain the NCEMS review form, including required criterion scores/justifications and the overall score/assessment. For both human and AI P10 inputs, include every substantive criterion justification and the overall assessment with criterion context, but omit structured rating values and score-bearing headings. Preserve numeric scores separately for score analyses; do not remove scientific quantities occurring in the prose. This separates semantic appraisal measurement from numeric ratings without changing the required review structure.

Review-panel generation follows R_i textual human reviewers. If only a subset addresses a component or stance, match human/AI contributing-review counts within target and record the selection. Compare conditions on common supported targets; retain an attention analysis over the full eligible target set. Missing appraisals remain empty rather than being invented to balance strengths and weaknesses.

Retain score SD, ranking agreement, panel aggregation and funding AUC where the NCEMS rubric supplies verified anchors and direction. Recompute score eligibility from sources; do not copy NOVO's unverified-score restriction to verified NCEMS scales. Conversely, never infer direction by maximizing observed AUC. Score comparisons match available scored human panel sizes, which may differ from R_i. AUC uses the same eligible targets for human/AI comparisons and requires both funding classes; ranking curves use fixed target support where feasible. Preserve reviewer/source versions and resolve any duplicate versions without counting them as additional reviewers.

Funding is an institutional outcome partly produced by human review, not independent scientific truth. Claim matching, attention and diversity do not establish recognition precision/recall, review quality or proposal merit. No external expert-rating collection is added to this active rerun; retain an explicit unavailable status for correctness endpoints without independent reference judgments.

**Observed review findings (November 24):** independent whole-appraisal spread is 0.245–0.322 of the human value under BioLinkBERT and 0.369–0.375 under SPECTER2. Focus-diverse reviews increase whole-appraisal spread on common target/slot support by 1.456×/1.580×/1.275× (GPT/Claude/Gemini) under BioLinkBERT and 1.394×/1.572×/1.448× under SPECTER2. The corresponding target counts are 23/16/8. Persona contrasts are near the independent baseline: 0.995/1.012/0.964 and 0.905/1.093/1.038. These are descriptive effects; no between-panel or between-chain replication is implied.

**Attention does not explain all of the conditional diversity gap.** With equal target weighting, human reviews address methods in 98.9% of eligible review slots and datasets/materials in 96.0%; independent GPT and Gemini reviews address methods in 100%, and datasets in 98.6%/100%. Their appraisal diversity within these components nevertheless remains below the human reference. Human hypothesis attention is 40.9%, versus 71.4% for independent GPT and 47.1% for independent Gemini. Claude's scheduled-slot fractions also include 22 unavailable reviews per condition and must not be interpreted as pure content absence. Presence, availability and conditional diversity are distinct results.

![Component presence and review attention](../../results-NCEMS/figures/analysis/compact_presence_attention.png)

The score analysis does not establish improved scientific recognition. On the common 14 scored GPT targets, human funding AUC is 0.771, versus AI 0.438/0.542/0.500 for independent/focus/persona. Claude rows use smaller and different scored target sets; Gemini focus has only two scored targets, both funded, so its AUC is unavailable. The complete table preserves these denominators.

### Robustness and secondary analyses

1. **Encoder robustness in both datasets:** apply SPECTER2 to NCEMS and NOVO proposal abstracts/components and substantive review views, with pinned model-specific encoding and separate caches/results. Compare directions and effect sizes on common support; do not demand identical raw scales or significance.
2. **Measurement fidelity:** inspect source-linked omissions, secondary aims, unusual methods, qualifiers and relationship preservation across origins and conditions. P05 summary omissions are measurement losses, not evidence that the source proposal lacked the science. Abstract word limits are soft; keep faithful out-of-range text and report lengths.
3. **Acceptance sensitivity:** current NOVO-style `accept_all_returned_v1` retains returned P05/P10 records as accepted, unverified. Keep schema/source/mapping checks and JSON repair logs as warnings; do not manufacture absent text or mappings. Where available, compare the historical stricter validated-v2 subset on explicit denominators without labeling structural validation expert correctness. Rejection-based sensitivity can itself select different scientific content.
4. **Support and failure sensitivity:** report native complete cells, matched available outputs, common-support component/stance contrasts, model composition and failed sequential prefixes separately. No quality/novelty filtering.
5. **Legacy measurement bridge:** when original source hashes align, old generated texts may be measured with the new extraction/encoder pipeline in a separate optional bridge. Keep legacy source/measurement, legacy source/new measurement and new source/new measurement distinct. This does not isolate every simultaneous change in model, prompt and generation workflow.
6. **Scientific/style controls:** lexical descriptors, length and abstract-omission diagnostics can assess representation behavior. Original proposal prose remains source/QA, not a newly reinstated primary diversity endpoint. Alternative kernels/neighborhoods and dimensionality remain declared secondary/diagnostic analyses.
7. **Cohort and score sensitivity:** retain original cohort labels, score missingness and funding class counts; pooled NCEMS remains one analytical call.

### Paper alignment and reconciliation register

| Topic | Supported account for the new plan | Wording to avoid |
|---|---|---|
| Call unit | One pooled NCEMS call, 23 proposals, original cohorts retained | Two independent call replications |
| Models | All three exact selected models in every condition | Gemini-only primary scope copied from NOVO execution |
| Generation | One complete proposal per request in all G conditions | Ideas followed by expansion; old batch baseline |
| Sequential context | Seeded sample of at most 20 predecessor summaries | Only the last idea, complete full-text history, or guaranteed novelty |
| Reviews | Independent, focus-diverse and persona; target-specific R_i | Five per target regardless of humans; sequential disagreement |
| Persona | Supported expertise in prompts | Training/fine-tuning or unsupported historical-person impersonation |
| Primary text | P05 abstract/components and P10 appraisals | Old rephrased branch silently renamed as new extraction |
| Embeddings | Complete-content BioLinkBERT; separate SPECTER2 implementation | Legacy proposal vectors described as mean-pooled full text |
| Richness | Representation-dependent effective diversity | Percentage fewer literal scientific ideas |
| Coverage | Human-calibrated omission with explicit matching status | Every distant point is a missing scientific discovery |
| Statistical support | Single-call estimands and dependence-aware inference | Treating draws, components or sequential slots as extra calls |
| Measurement acceptance | Accepted, unverified; absent content stays missing | Accepted JSON proves scientific correctness |
| Quality/recognition | Not established by diversity or funding alone | More diverse means better, or historical human critiques are complete truth |
| Results status | New-run outputs pending | Reusing historical significance/results as rerun findings |

## Data Visualization Guide

### Color Scheme and Metadata Encoding

Retain stable human/model colors from shared plotting code, with human red where compatible. Show the three model families explicitly. Order proposal conditions independent → sequential-different → persona and review conditions independent → focus-diverse → persona. Use task-specific labels; avoid the ambiguous shared `baseline/one_at_a_time` legend. Encoder/representation metadata must be visible in captions and output paths.

Funding markers apply only to actual proposal-level observations with known outcomes. Do not place funding rings on pairwise distances or subsample draws. A geometric unmatchedness marker is not a quality label.

### Standard Boxplot Grammar

State whether points are proposals, review targets, independent generated sets/chains or descriptive subsample draws. Show median/IQR and a declared whisker rule. Label the source of every interval; a matched-subsample percentile interval is not automatically a population confidence interval. Do not duplicate the same human reference visually as if it were new data for every model or condition.

### Violin, Ridge, and Histogram Views

Use distributions to describe geometry, lexical/length differences, attention and yield. Pairwise distances are dependent and do not enlarge sample size. Keep bins/scales comparable within an encoder/endpoint; annotate denominators and source absence versus extraction missingness. Show accepted and unavailable record counts without inventing metric values for unavailable content.

### UMAP and Embedding-Space Projections

Use frozen, encoder-specific coordinates for display. Compute facets and matching distances in the original embedding space. Separate literature maps from proposal-only geometry; never combine different encoder vectors. UMAP islands or overlap do not establish equivalence, novelty or omission. Display concrete source-linked examples beside coverage analyses when their matching status supports the caption.

### Effect-Size and Significance Panels

Use log ratios with parity 0, or exponentiated ratios with parity 1, for positive spread/richness metrics. Label paired review differences, clumping, coverage and displacement in their own units. Show direct condition/component contrasts and residual human gaps separately. Include support counts, uncertainty method and raw/adjusted p-values where valid; descriptive cells are labeled descriptive, not nonsignificant.

The component display pairs conditional-diversity effects with presence rates. The review display pairs attention with appraisal diversity and stance. Do not compare raw distance magnitudes across components or encoders as if measurement scales were identical.

### Labels, Legends, and Export Standards

Use versioned output paths including run, analysis, encoder and representation. Preserve legacy production figures. Each caption states source population, scheduled/available/matched sizes, model, condition, text field, encoder, uncertainty and validation status. Suppress unsupported panels with an explicit reason rather than silently reusing an old figure.

| Proposed figure family | Content | Build route |
|---|---|---|
| Figure 1 | One-call design, models, six conditions, native panels, P05/P10 flow and eligibility/yield | `05` design builder |
| Figure 2 | Whole-proposal spread/richness and retained facets; direct G-condition contrasts | `02` → `04`/`05` |
| Figure 3 | Component presence, conditional diversity and direct component contrasts | `01a`/`02` → `04`/`05` |
| Figure 4 | Geometric/scientific coverage, calibrated excess omission and linked examples where supported | Coverage tables → `04`/`05` |
| Figure 5 | Review attention, appraisal/stance diversity and R-condition contrasts | `03` → `04`/`05` |
| Supplements | BioLinkBERT robustness, measurement fidelity/yield, literature coverage, scores/funding and Vendi trace | Versioned saved outputs → `05` |

This arrangement replaces the legacy four-figure assumption; final manuscript numbering can be adjusted without changing endpoints. No quality/recognition-accuracy figure is promised without its required evidence.

## Notebooks and analyses

### End-to-end dependency map

```text
Current NCEMS sources + common call/rubric + profiles and review-chain policy
    → freeze source, eligibility, generation and analysis manifests

Call + G condition + model → 00a: complete AI proposals + memory summaries
Human dossiers + rubric + R condition + model → 00b: native-size AI review panels

Human + AI original proposals → 00c/P05: full components + scientific abstracts
Human + AI original reviews  → 00c/P10: appraisals + optional component-item mapping

P05 records + literature → 01a: proposal/component embeddings for both encoders
P10 records + target/score metadata → 01b: review views, panels and both encoders

01a → 02: proposal presence, whole/component facets and contrasts
01b → 03: review attention, appraisal/stance facets, contrasts and scores
02 + 03 + coverage inputs → 04: synthesis, calibrated omission and robustness
Current saved outputs → 05: new-run manuscript/SI figures
```

`00b` reviews human proposals and does not depend on AI proposal generation. Basic P10 appraisals do not depend on accepted P05 mapping. P05 analytical abstracts do not replace the dossiers supplied to reviewers. All notebook descriptions below are **target behavior to implement**, not claims that the current notebook already does this work.

Keep notebooks as interfaces to shared services, with durable jobs/attempts and explicit live execution commands. A notebook's saved output or successful syntax check does not establish a completed run. Use explicit imports to avoid collisions between NCEMS and `NOVO.*` modules; share pure services without inheriting NOVO source/output defaults.

### `00a_gen_proposals.ipynb`

**Purpose:** Generate complete proposals under G-independent, G-sequential-different and G-persona using all three exact model IDs.

**Stages:** Load frozen NCEMS packet, N=23 and persona assignments; validate configuration and complete-context budgets; inspect prompts; execute/resume one-pass schedules; preserve full responses and memory summaries; report slot/chain yields. Remove Pass A/Pass B orchestration and idea/expansion prompt dependencies from the new path. Every condition returns the same full-proposal-plus-memory contract.

**Outputs/checks:** 207 planned proposal slots per replicate, stable IDs, complete scientific text, exact source anchors, history provenance and failed/blocked slots. No duplicate-content exclusion, novelty ranking, applicant-text leakage or fallback models. Final text can be reused only within its frozen provenance. Preserve legacy generation artifacts separately.

### `00b_gen_reviews.ipynb`

**Purpose:** Generate R-independent, R-focus-diverse and R-persona reviews of the 23 human proposals with each target's eligible human panel size.

**Stages:** Read textual R_i and separate score eligibility; validate full dossiers and NCEMS rubric; load distinct expertise assignments and sequential review-chain schedules; execute one review per request; save assessment text separately from score/admin fields. Replace hardcoded five-review assertions, batched-review prompts and prefix-only dossier truncation.

**Outputs/checks:** 765 planned AI review slots per replicate if sum R_i remains 85; exact target/model/condition counts and assignment consistency. Only R-focus-diverse receives its own preceding AI reviews; no historical human reviews or outcome metadata enter any prompt. No component checklist in ordinary/persona reviews, and no unverified numeric scales. Preserve absent/refused outputs with yield diagnostics.

### `00c_rephrase.ipynb`

**Purpose:** Replace the old 15-fact → 13-sentence → five-sentence workflow with the NOVO P05/P10 measurement workflow. Retain the existing filename for migration continuity; update its title to “Extract scientific components and appraisals.”

**Stages:** Resolve explicit source manifests; apply the same Flash model/prompt/settings to human and AI sources; persist full P05 components, abstract sentence/item links, omissions and source evidence; extract P10 appraisals/stance/component labels with optional mappings; retain raw responses, local JSON repairs and all validation warnings. Shared human records are measured once per source/measurement version.

**Acceptance:** Use the current NOVO accept-all-returned policy explicitly in metadata. This changes inclusion, not scientific correctness. Missing text stays missing; availability is recorded separately for components, abstracts, basic appraisals and mappings. Keep structural/source-check warnings and optional sensitivity summaries. Skip external scientific audits; neither preparation nor panel analysis requires `audited=True`. No P06 stage, mandatory P07 rewrite or invented appraisals.

### `01a_prepare_proposal_for_analysis.ipynb`

**Purpose:** Prepare whole-abstract and component representations, presence tables, reference literature and two encoder branches.

**Stages:** Assemble one proposal/component text from the complete P05 inventory; exclude administrative strings from embeddings; create BioLinkBERT and SPECTER2 vectors with their own encoding policies; build UID-aligned distances/neighbors, literature mappings and manifests. Record source/extraction/acceptance/encoder hashes and text coverage. The primary whole view is `scientific_abstract_v1`; complete components retain an explicitly provisional extraction label.

**Checks:** No hidden prefix truncation, no placeholder embeddings, no components reconstructed from abstracts, no mixed-encoder matrices, no arbitrary complete-yield assertions. Invalidate caches when any representation or encoder contract changes. The old `subsample_idx_ai_n23_seed42` is not automatically the new sampling registry.

### `01b_prepare_review_for_analysis.ipynb`

**Purpose:** Prepare whole/component/stance appraisal representations and native matched panels, retaining score metadata separately.

**Stages:** Align human/AI reviews with targets and reviewer identities; assemble substantive views from P10 claims; record attention and empty fields; encode both branches; write target-level textual/component/stance panels and separate scored-panel manifests. Optional item mappings have their own validity/availability fields and do not gate basic appraisal preparation.

**Checks:** Recompute expected counts from R_i; distinguish source non-mention from extraction failure; at most one aggregated vector per review in a component/stance panel; no claim-level pseudo-replication. All source/admin/focus-label exclusions are symmetric across origins.

### `02_facets_proposals.ipynb`

**Purpose:** Estimate whole-proposal and component diversity for the one-call human reference versus each model/condition, with support-aware matching.

**Stages:** Validate manifests; report component presence; compute spread, Vendi and supported retained facets; perform size matching and common-support contrasts; calculate literature/MeSH diagnostics; export explicit model and optional portfolio results, uncertainty and unsupported cells. Report SPECTER2 first and repeat applicable analyses under BioLinkBERT as robustness, recording the December 9 retrospective reporting decision.

**Checks:** Retain the full declared metric inventory; do not assume NOVO's spread/Vendi helper computes every legacy facet. No statistical inference from pairwise-distance row counts or matched-subsample counts. Sequential contrasts retain chain dependence and failure status. Do not equate an abstract omission with source-level absence.

### `03_facets_reviews.ipynb`

**Purpose:** Estimate within-target review attention and whole/component/stance appraisal diversity, plus supported score/outcome analyses.

**Stages:** Build equal-size human/AI comparisons per target; report attention separately; estimate whole/strength/weakness/component facets; compute direct paired condition and stance contrasts on common support; run scores/ranks/AUC on separately matched scored panels; export both encoders and claim-screening diagnostics.

**Checks:** R_i is target-specific; component panels may be smaller and require their own denominators. Compare the same targets across conditions. Recognition precision/recall is unavailable without independent references, even when P10 mappings are accepted. Keep funding analyses exploratory and score calculations branch-invariant where appropriate.

### `04_synthesis.ipynb`

**Purpose:** Integrate the new single-call results, direct contrasts, coverage calibration, measurement diagnostics and encoder robustness.

**Stages:** Read versioned facet/attention/presence/score tables; summarize supported effects; build disjoint human-reference omission comparisons where possible; report whole/component relationships and matched examples; compare encoder results and yield; write the new double-compression summary. Keep each contrast's support and uncertainty method visible.

**Checks:** Do not import NOVO family-bootstrap inference for NCEMS. Synthesis derives coverage/region summaries in addition to display and aggregation. Repeated partitions and model/encoder views do not become extra calls. Historical and new estimates appear together only with explicit source and measurement identities.

### `05_build_production_figures.ipynb`

**Purpose:** Build revised design, proposal/component, coverage and review figures plus robustness and outcome supplements from new saved artifacts.

**Stages:** Select run/analysis/encoder explicitly; validate dependencies and supported panel status; render figures and captions with current condition names and counts; visually inspect exports. A missing new result must not resolve to a legacy path.

**Outputs:** Versioned NCEMS figure directories; separate encoder/representation destinations. Preserve historical `Fig1`–`Fig4` files. Figure builders receive paths and metadata rather than hardcoding 23/69/345/430 or legacy condition names.

### `06_idea_inventory.ipynb`

**Purpose:** Count similarity-defined whole-proposal concepts and complete component profiles; show threshold dependence, recurrence, overlap and observed-corpus accumulation. This is a post-hoc supplement to spread/Vendi, not a replacement for the primary endpoints.

**Stages:** Read the frozen P05 texts, both encoder caches and the pooled main-figure sampling registry; sweep complete-linkage cutoffs; reuse 1,000 matched panels; export memberships and recurrence tables; compare 100 matched-subset partition refits; compute exact rarefaction and a separate all-earlier deduplication diagnostic. Local execution does not call providers.

**Outputs:** Tables, protocol, source/input hashes and executed results in the v3 `idea_inventory_20261201/` directory; seven PNG/PDF/SVG figure families and captions also copied to `figures/idea_inventory_20261201/`. Gemini equivalence judgments are explicitly deferred by user decision on December 1, 2026. The analysis runs without calibration and does not fabricate labels or calibrated cutoffs.

## Updated Overall Story

The rerun tests whether independent one-pass proposals and independent scientific appraisals from three newer model families exhibit compression relative to a fixed 23-proposal NCEMS reference. It then asks whether sequential differentiation, expertise conditioning and distributed review focuses change that pattern, and whether any differences persist across two scientific encoders.

The component analysis distinguishes absent scientific content, reduced diversity among present content and missing linked contributions. Review analysis distinguishes what reviewers attend to from how they appraise the same scientific component. Calibrated omission asks whether AI misses peripheral human content more often than an equally sized human reference does. These questions do not presume a deficit in every component, model or condition.

The observed outputs show lower whole-proposal and whole-appraisal spread under both encoders. Sequential and persona proposal conditions raise spread relative to independent generation, while focus-diverse reviews show a clearer increase than persona reviews. The remaining gaps and component differences are visible in the compact tables; coverage is more encoder-sensitive than spread. If both humans and AI miss sparse ideas at similar rates, an uncalibrated edge pattern does not establish AI-specific loss. If review diversity differs without independent correctness evidence, conclusions concern the variety of appraisals, not demonstrated scientific-review quality or funding accuracy. All conclusions remain scoped to one analytical call, the declared prompts, delivered outputs and measured representations.

## UPDATE LOGS

### November 23, 2026 — New NCEMS rerun protocol

Created this plan with v2's section order and notebook structure. Recorded the accepted three-model/six-condition scope; one pooled NCEMS call; one-pass proposals; compact sampled sequential memory; native-size review panels and focus diversification; NOVO-aligned scientific prompts and P05/P10 measurement; source-linked abstracts/components/appraisals; complete-content BioLinkBERT and new SPECTER2 robustness for both datasets; component presence/diversity/coverage and review attention/appraisal endpoints; single-call inference requirements; and versioned outputs preserving legacy results.

The notebook/service migration is now implemented and verified offline, as recorded in the implementation-status document. At that November 23 checkpoint, live execution and scientific results were pending. The November 24 execution update supersedes that status; available generations, Batch measurements and all nine local analysis notebooks have now completed.

### November 24, 2026 — Gemini sequential recovery completed

The user paused remaining analysis to prioritize the missing Gemini sequential proposals. A separate recovery run, `ncems_20261124_gemini_sequential_recovery_v1`, generated **23 complete proposals in 23 standard API calls**, with no failed or repeated requests inside that recovery run. The seed uses P01; subsequent requests use P03 and the frozen compact-predecessor memory policy. The scientific prompt templates and generation settings match the original scheduled chain. The original API-format rejection is retained in the parent run rather than erased.

[Read the recovered proposals](../../data/NCEMS-data/generated/ncems_20261124_gemini_sequential_recovery_v1/tables/proposals.md), [structured outputs](../../data/NCEMS-data/generated/ncems_20261124_gemini_sequential_recovery_v1/tables/selected_records.json), and [request-chain verification](../../data/NCEMS-data/generated/ncems_20261124_gemini_sequential_recovery_v1/sequential_verification.json). Verification covers format, model/transport, saved-response integrity and exact reconstruction of predecessor context; no scientific-quality audit was performed.

The new source availability is **178/207 AI proposals and 646/765 AI reviews** across the parent and recovery runs. All 731 previously submitted review extractions are complete. The user subsequently resumed analysis. The 23 additional P05 measurements and both encoder preparations are complete under `ncems_20261124_gemini_recovered_v2`, with explicit logical-slot mapping so original failed slots and recovery outputs are not counted twice. The earlier `observed_v1` snapshot is retained as an archive.

### November 24, 2026 — Resumed analysis completed

All nine notebooks completed under `ncems_20261124_complete_v3`. P05 returned **201/201** and P10 **731/731** measurements; all parsed, with **58 P05** and **23 P10** records carrying technical warnings. No external scientific audit was required or performed. P05 abstracts span 177–399 words; 142 are below the soft 300-word target and remain included. P10 contains 9,104 substantive claims, aggregated by review for analysis.

The final version merges only four unambiguous singular/plural component-label aliases in derived review views. Raw `method` occurs in 64 reviews (400 claims), `dataset` in 62 (226 claims), `resource` in 17 (32 claims), and `other_scientific_detail` in 11 (13 claims); these counts overlap across reviews. Raw records and whole-review text are unchanged. Direct contrasts use the declared five primary components plus whole views; supplemental labels retain presence and individual-component results. An indexed lookup was checked for exact contrast/support equivalence on fixtures and a real target. A final regression check also caught and corrected cross-view pooling in review-condition aggregates: each aggregate now groups by both component/stance views and counts unique targets. The initial incorrect aggregates are archived separately and are excluded from final figures and tables. The NCEMS suite ran 83 tests successfully, with four optional checks skipped.

The earlier `observed_v1` and `gemini_recovered_v2` snapshots remain archived. The latter supplied the already-correct recovered proposal comparison; final review results come from the corrected v3 views. All paid extraction was completed before these local corrections; no extra generation or extraction calls were made for alias normalization.

### Relationship to the November 16 v2 status record

[analysis_plan_v2.md](implemntation/analysis_plan_v2.md) remains the historical execution/results reference. Its August/July findings and audits are not rerun findings. This plan supersedes its generation, measurement and analysis instructions for the new experiment while preserving the old record. Original cohort identifiers remain intact despite the new one-call analytical definition.

## Analyses From Original Plan Not Yet Done (Moved Here)

### A) Generation-condition analyses

All six task-specific conditions were scheduled in the new run. The November 24 snapshot retains incomplete cells and failed sequential prefixes explicitly. The remaining generation gap is 29 proposal slots and 119 review slots after the explicitly authorized 23-slot Gemini sequential recovery. No other generation refill is included in this analysis. Independent chain replication and confirmatory single-call inference remain unavailable.

### B) Novelty robustness items

For NCEMS, both encoders, complete-content encoding, component/stance analyses, compatible literature mappings and calibrated geometric omission are now implemented and executed on available outputs. NOVO has its own separate execution record. Scientific matching needs evidence beyond embedding thresholds. A worked text-to-kernel-to-eigenvalues Vendi audit can explain effective richness without asserting literal idea counts.

Literal idea census/repetition spectra require a frozen, source-linked adjudicated codebook and incidence table. Generation-volume curves beyond N=23 require a separately budgeted extension with fixed checkpoints and actual chronological sequential prefixes. Neither is a prerequisite for this accepted equal-size rerun, and neither is silently added to its generation count. Matching human richness does not establish recovery of the same ideas or scientific quality.

### C) External human-review validation

No external scientific audit or new expert-rating/P14 collection is required; skip these audits for now in both studies. Accepted, unverified measurements remain eligible for embedding and ordinary diversity analysis. Independent adjudication of scientific matches, recognized issues, unsupported critiques and proposal quality remains unavailable unless actual reference evidence is supplied. Keep these limitations explicit in coverage and review claims. Funding labels and historical human critiques are not substitutes for independent scientific ground truth.

### D) Planned modeling and expanded archive

The shared measurement contracts permit a later harmonized NCEMS/NOVO comparison, with SPECTER2 implemented in both studies. Preserve their distinct generation scopes and replication structures: NCEMS uses all three models/conditions and one analytical call; NOVO retains its own current execution design and eligible call families. Do not concatenate their rows into one unqualified pooled estimate.

A historical-output/new-measurement bridge is optional and separately versioned. Self-preference over AI-authored proposals, retrieval/revision agents, expanded review panels and independent proposal-quality comparisons remain outside this active design. Current AI reviews target human proposals only.

## Execution Order and Remaining Follow-up

The sequence below is now executed for the available-output v3 analysis. Remaining generation gaps, independent replications and externally unsupported correctness endpoints remain explicit above.

1. **Freeze NCEMS inputs and configuration.** Resolve actual roots, source hashes and eligible IDs; register one analytical call with 23 proposals and retained cohort metadata; verify R_i text/score counts, NCEMS rubric/format and persona assignments and review-chain policy. Create a separate NCEMS config rather than copying NOVO's Gemini-only enabled scope.
2. **Implement one-pass generation and reviews.** Enable the exact three models and all G/R conditions; adapt NOVO scientific language to NCEMS; remove old idea/expansion and five-review assumptions; implement compact sampled memory, full dossiers, durable jobs and explicit failure/repair policy. Inspect bounded format/access checks without tuning to diversity outcomes.
3. **Implement common P05/P10 measurement.** Use Flash medium consistently, preserve full components/abstracts/appraisals and source evidence, separate basic claims from optional mappings, and record accept-all/unverified status plus warnings and representation denominators. Retire the fixed-fact/sentence pipeline for new outputs.
4. **Implement and check both encoders.** Apply token-complete BioLinkBERT and model-specific SPECTER2 with pinned revisions and cache contracts. Add SPECTER2 to NOVO as well. Verify common input selection, long-text coverage, absence handling and compatible literature representations.
5. **Complete analysis contracts and single-call inference.** Port the full retained facet battery, presence/attention, matched support, direct contrasts, score panels and calibrated omission. Freeze metric support, sampling, inference/multiplicity, chain replicate and matching policies before main effects. Leave unsupported inferential endpoints explicit.
6. **Run new generation and measurement under a new identity.** Preserve every scheduled slot/attempt and all human source records; reuse identical human measurements across conditions. Report actual yield, blocked chains, measurement availability and missing persona/score support rather than assuming complete planned counts.
7. **Rebuild preparation and analyses.** Recompute vectors, distances, literature mappings, panels, all applicable metrics and both encoder branches. Validate provenance, UID alignment, dependence treatment, empty-field handling and acceptance-policy sensitivity; do not force agreement with historical NCEMS results.
8. **Build and inspect revised figures and manuscript methods.** Run synthesis before production, preserve legacy outputs, reconcile labels/denominators/inference language, and distinguish scientific measurements from claims requiring external validation.

Implementation acceptance checks must cover: immutable sources and isolated output paths; exact three-model/six-condition scheduling; 23 proposals per G cell and R_i reviews per target/R cell; one-pass prompt contracts; no outcome/target leakage; fixed cross-model persona assignments and isolated review-chain histories; deterministic sampled history and failed-predecessor blocking; content-preserving syntax repair; P05/P10 source/ID checks recorded under the selected acceptance policy; independent representation availability; no placeholder vectors; complete token coverage and correct SPECTER2 adapter/pooling; cache invalidation; equal-size matching and target pairing; correct effect direction and metric support; disjoint coverage partitions; scored-versus-textual panel distinctions; honest uncertainty labels; and no reuse of historical outputs as new results.

The deliverable is a reproducible, versioned NCEMS rerun with explicit support and limitations. It is not a pipeline required to reproduce the historical compression finding.

**Generation scoring policy carried forward (November 23, 2026):** Use the existing NCEMS AI-review prompt rule: average the three Scientific Merit and Innovation subcriteria, use the single Feasibility score, average the two Data Sources and Limitations subcriteria, and use the single Open Science score. Category means and the unweighted mean of the four categories are rounded to one decimal (halves upward). Subcriteria use the archived anchored integer 1–5 scales, higher favorable. This specifies AI generation, not a reconstruction of historical human scoring.

**Authorized metadata recovery (November 24, 2026):** Preserve original responses and scientific text. Mechanically normalize a verbatim opening 8/9-word memory quote to the exact required eight-word span when its only discrepancy is one extra word or trailing punctuation. Register PMIDs actually supplied in persona publication evidence, accepting bare and `PMID:` aliases; unprovided references remain rejected. Log the changed metadata and validator version. These operations do not generate new science or change the no-refill rule.


### Manuscript figure refresh (November 24, 2026)

Notebook `05_build_production_figures.ipynb` now exports draft-style Figures 1–4 and a new three-panel Figure 5 through `src/NCEMS/manuscript_figures.py`. The versioned output is `results-NCEMS/figures/model_comparison/`. The original November export included BioLinkBERT primary figures and SPECTER2 supplements; the December 9 pooled production export supersedes that reporting order. The historical export includes PNG/PDF/SVG exports, a combined PDF, full captions, plotted tables, and projection diagnostics. Legacy confidence intervals, p-values, pooled-model estimates, and “misses the periphery” conclusions are not reused.

Figure 5 separates (A) presence-conditioned proposal-component diversity, (B) reviewer attention conditional on the component being present in the human proposal and the review measurement being resolved/applicable, and (C) conditional diversity of component appraisals. B averages available targets equally and records both observed and scheduled review denominators. Its human attention fractions are RQ 84.4% (23 targets), hypothesis 52.6% (16), methods 98.9% (23), datasets/materials 96.0% (23), and contribution 95.3% (23). These fractions describe substantive component discussion, not correctness or complete recovery of proposal items. The hypothesis value differs from the earlier all-scheduled-target attention table because the new panel excludes proposals without an extracted hypothesis. A and B/C concern different proposal sets: AI-generated proposals versus reviews of human proposals; they do not identify a causal chain.

| Projection diagnostic | BioLinkBERT | SPECTER2 |
|---|---:|---:|
| Literature variance retained by literature PC1–2 | 15.63% | 11.17% |
| NCEMS proposal variance retained by the same axes | 9.06% | 5.34% |
| Full cosine vs projected Euclidean pair-distance rank correlation | 0.587 | 0.477 |

Across the same 201 proposal abstracts, the full-space pair-distance Spearman correlation between encoders is 0.773; mean overlap of the five nearest proposal neighbors is 38.2%. These are descriptive geometry diagnostics, with no pair-independence assumption or significance test. Separate learned geometries, pooling, and literature-only PCA bases explain why the six-panel layouts are not interchangeable. Neither projection retention nor visual separation establishes scientific embedding quality. Both encoders show lower aggregate AI proposal/review spread, while geometric omission is encoder-sensitive. Those projection diagnostics do not establish encoder superiority. The subsequent December 9 user decision makes SPECTER2 primary for reporting and BioLinkBERT robustness; it is explicitly recorded as retrospective.


### Pooled main-figure update (November 24, 2026)

The user selected the v2 presentation: pooled AI leads the main figures; model-specific plots are supplementary. Notebook 05 now executes `src/NCEMS/pooled_figures.py` and exports Figures 1–5 to `results-NCEMS/figures/production/`. This is an additional, explicitly pooled analysis of the same frozen v3 measurements, not an average of the previously reported model-specific effects.

Proposal pools contain 68 independent (GPT/Claude/Gemini = 23/22/23), 50 sequential (4/23/23), and 60 persona (23/14/23) outputs. Uniformly sample 23 without replacement within each draw, 1,000 times; the same sampled source IDs are used for both encoders. For component-conditional diversity, match the human component-present count (16 hypotheses, 23 for each other primary component). Report arithmetic mean proposal metric ratios and their 2.5th–97.5th percentile subsampling ranges. These describe selection of observed outputs, not population confidence intervals, independent chain replications, or equal-model-weight estimates.

Review pools contain 233 independent, 180 focus-diverse, and 233 persona outputs. Pool within target and condition, enumerate every combination at the human review count (component/stance-present count for conditional panels), and compute expected AI-panel spread before forming each target's ratio. Aggregate target log ratios equally. All three whole-review conditions support 23 targets. Attention pools resolved applicable reviews within target and conditions on a component being present in the human proposal, then averages targets equally. Pool model shares vary across targets and conditions because missing outputs remain missing.

| Encoder | Condition (proposal / review) | Pooled proposal spread AI/H | Pooled Vendi AI/H | Pooled review spread AI/H |
|---|---|---:|---:|---:|
| SPECTER2 | Independent | 0.347 | 0.719 | 0.517 |
| SPECTER2 | Sequential / focus-diverse | 0.735 | 0.883 | 0.602 |
| SPECTER2 | Persona | 0.708 | 0.867 | 0.515 |
| BioLinkBERT | Independent | 0.468 | 0.855 | 0.434 |
| BioLinkBERT | Sequential / focus-diverse | 0.826 | 0.951 | 0.480 |
| BioLinkBERT | Persona | 0.724 | 0.925 | 0.428 |

The original pooled Figure 3’s calibrated omission (now FigS1) preserves C=6, H=8, T=9 and each encoder's human-only threshold; its AI reference size remains eight, sampled 1,000 times from each condition pool. Figure 4's AUC panel uses 2,000 joint same-size scored-review-panel draws on the same 14 scored human targets (8 funded/6 not), rather than comparing unmatched target sets. Numerical averaging preserves mathematical score ties; it does not alter the generated scores. No p-values are introduced. Figure 5 retains the distinction between component attention and validated recognition/correctness. Descriptive condition differences incorporate unequal model composition and should not be presented as isolated causal prompt effects.


### Reviewer questions: idea counts and edge scores (November 24, 2026)

The current diversity and geometric-omission analyses do not estimate literal scientific idea counts or a histogram of ideas appearing in exactly 1, 2, 3, … proposals. Vendi is effective richness; unmatched proposals are not unique idea identities. The original pooled Figure 3C (now FigS1C) estimates omission of nine held-out human proposal representations against same-size references, not unique human/AI idea counts among all 23 or all available generated proposals. At that date, an explicit source-linked idea inventory and proposal–idea incidence analysis remained outstanding. The December 1 supplement below now supplies threshold-dependent proposal-concept/profile memberships and recurrence histograms; semantically calibrated scientific idea identities remain unestablished, with Gemini judgments deferred. Main-text language should say lower semantic spread/effective richness rather than assert a literal census of fewer distinct ideas.

A new post-hoc descriptive check, `scripts/ncems/check_edge_scores.py`, joins existing frozen coverage targets to observed human scores and funding. Files are under the v3 result directory's `reviewer_question_checks/`. Only six of the nine held-out targets have numeric human scores. Peripherality–score Spearman correlations are 0.265 (BioLinkBERT) and 0.530 (SPECTER2), with no significance test or population claim. An illustrative top-three-peripherality grouping has two scored targets per encoder: available scores 3.00/3.25 under BioLinkBERT and 3.25/3.667 under SPECTER2, with one versus two funded proposals among the respective three. The transposable-elements proposal is first/second in peripherality, respectively; it was accepted but has no numeric human score. Missing scores are not imputed from funding. These sparse, encoder-dependent observations do not establish consistently highly scored human edges. The grouping is explicitly post-hoc and does not alter the frozen analysis or matching thresholds.

### P05 surface-style sensitivity (November 30, 2026; post-hoc)

The previous source-style classifier survived in `src/proposal_comparison.py`, but was not called by the current NCEMS notebooks. The v2 plan retained lexical controls and original/rephrased sensitivity language. The archived plan's 18-feature baseline-minimal-rephrased analysis reported AUROC 0.521, permutation p=0.4496, and explicitly documented that proposed style-residualized embedding analyses were not rendered. Separate saved eight-feature classifiers in `results-NCEMS/archive/tables/{baseline,one_at_a_time,persona}/proposals/` reported original/rephrased AUROC 0.986/0.653, 1.000/0.731 and 0.999/0.573, respectively. These were different historical conditions/corpora; they do not establish that rewriting always removes source-associated surface variation.

Notebook 05 now executes `src/NCEMS/style_diagnostics.py` after pooled sampling has been archived. Outputs are in `results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/style_diagnostics_20261130/`. This diagnostic uses all 201 exact P05 scientific abstracts entering whole-proposal embeddings, with 23 human-origin and 178 AI-origin proposals. AI models remain pooled. Original text means the joined source sections supplied to P05, with no added title/origin metadata; differences in source format and length are retained in that comparator. No new model requests or embeddings are required.

The source classifier reproduces eight legacy surface features: character/word/sentence counts, average sentence length, type/token ratio, comma rate, digit rate and uppercase rate. Logistic regression uses C=1, balanced class weights (a change from the old helper), five-fold out-of-fold prediction, and ten fixed split seeds (42–51), with scaling fitted on training folds only. Compare original sections and P05 abstracts on identical source IDs and folds. Include length-count-only and remaining-five-feature ablations. The latter is not length-independent because type/token ratio and mean sentence length still depend on length. No inferential permutation p-values are introduced.

| Pooled AI source set | Original-section AUROC | P05 AUROC | P05 balanced accuracy |
|---|---:|---:|---:|
| All three conditions | 0.962 | 0.909 | 0.811 |
| Independent | 0.963 | 0.924 | 0.824 |
| Sequential | 0.973 | 0.915 | 0.816 |
| Persona | 0.963 | 0.917 | 0.826 |

For all pooled AI, the P05 AUROC range across splits is 0.895–0.920; length-count-only AUROC is 0.798, and the remaining five features give 0.836. P05 AI-origin abstracts average 305 versus 284 regex-defined word tokens, 37.3 versus 33.4 words per detected sentence, and type/token ratios 0.716 versus 0.678. Human-origin abstracts contain higher digit and uppercase character rates. These are substantial remaining surface differences, but numbers, acronyms and lexical variety also reflect scientific detail. Since P05 rewrites both groups using a common extractor, this is classification of the original proposal source, not the literal author of the abstract.

For a direct sensitivity check on diversity, predict each normalized embedding from P05 surface features using five-fold cross-fitted Ridge. For held-out sources subtract the prediction, add the training-fold embedding mean, and renormalize. No source labels enter the regression as predictors. Use all eight features and length counts separately, alpha=10, five split seeds (42–46); retain all-eight alpha=1 and 100 at seed 42 as a fixed sensitivity grid. Recompute cosine spread and Vendi on the exact 1,000 archived size-23 proposal panels for each condition and both encoders. The implementation verifies all 12,000 unadjusted panel metric values against the main-figure results.

| Encoder | Condition | Original spread AI/H | Length-adjusted | Eight-feature-adjusted | Original Vendi AI/H | Eight-feature-adjusted Vendi |
|---|---|---:|---:|---:|---:|---:|
| SPECTER2 | Independent | 0.347 | 0.354 | 0.340 | 0.719 | 0.709 |
| SPECTER2 | Sequential | 0.735 | 0.727 | 0.708 | 0.883 | 0.868 |
| SPECTER2 | Persona | 0.708 | 0.698 | 0.664 | 0.867 | 0.844 |
| BioLinkBERT | Independent | 0.468 | 0.461 | 0.415 | 0.855 | 0.838 |
| BioLinkBERT | Sequential | 0.826 | 0.785 | 0.730 | 0.951 | 0.927 |
| BioLinkBERT | Persona | 0.724 | 0.693 | 0.647 | 0.925 | 0.903 |

Adjusted entries average the five alpha=10 split estimates; their within-panel selection ranges and split variation are stored separately. Lower AI spread and Vendi persist under these adjustments. The measured surface differences therefore do not explain away the diversity gap under this diagnostic. This is not proof that all style effects are absent: the adjustment is linear, incomplete, and can also remove genuine scientific variation associated with the measured features. It remains supplementary to the primary semantic metrics.

Classification/adjustment split ranges and proposal subsampling ranges are not population confidence intervals. Folds split proposals within this corpus, including within sequential chains; results do not demonstrate generalization to independent chains, new authors, new calls or unseen models. Figure `style_diagnostics.png` (also PDF/SVG), `findings.md`, per-source features, out-of-fold predictions, fold membership, sensitivity tables, complete panel ratios and input SHA256 hashes are archived together. Notebook 02 points to this supplement; notebook 05 runs it after establishing the shared sampling registry.

### Proposal-concept and component-profile inventory (December 1, 2026; post-hoc)

**Decision and execution status.** The user elected to retain the local threshold-sensitivity analyses and defer Gemini Batch equivalence judgments. No calibration requests were sent. No new proposals, extractions or embeddings were generated. [Notebook 06](../../notebooks-NCEMS/06_idea_inventory.ipynb) executed ten code cells without errors and contains seven embedded figures. Five targeted counting tests, 576 recurrence conservation checks and all-ten-notebook fixture smoke checks passed. The analysis implementation is [idea_inventory.py](../../src/NCEMS/idea_inventory.py).

**Question and measurement unit.** Does the lower effective richness/spread of AI proposals also appear as fewer distinct groups and more recurrence under explicit similarity rules? The primary unit is one complete P05 scientific abstract per proposal. Each secondary unit is the separately embedded, complete extracted research-question, hypothesis, methods, datasets/materials or contribution profile from that proposal. Multiple extracted items within a component are combined into one profile; these analyses do not identify or count individual atomic ideas, and the five component counts must not be summed to obtain whole-proposal richness.

**Data and matching.** Use the same 201 proposals as the pooled main figures: 23 human and 178 AI, with 68 independent, 50 sequential and 60 persona outputs. Models are pooled with their observed unequal composition; missing outputs are not imputed. Reuse the exact 1,000 archived without-replacement AI panels per condition/component and the same source IDs for both encoders. Match 23 proposals for whole abstracts and the four fully present components, and 16 for hypotheses conditional on human component presence. The frozen human sample is not resampled.

**Clustering and sensitivity.** Normalize the existing vectors and compute cosine similarities. For each of the two encoders and six views, fit a complete-linkage hierarchy jointly on all observed component-present human and AI profiles, then cut it at 119 thresholds from 0.70 to 0.995 in increments of 0.0025. Every within-cluster pair must exceed the cutoff; indirect similarity chains alone cannot merge dissimilar endpoints. Count occupied labels from that fixed full-corpus partition in the human set and each matched AI panel. Detailed inventories use four cutoffs fixed before any labels: 0.90, 0.925, 0.95 and 0.975. These are uncalibrated illustrations, not optimized cutoffs or universal semantic-equivalence rules. Refit partitions separately on human-plus-AI subsets for the first 100 archived panels as a sensitivity to the corpus defining the clusters.

**How to read the threshold graphs.** The horizontal axis is the minimum cosine similarity required for grouping; moving right makes the duplicate rule stricter and separates more proposals. The vertical axis counts occupied proposal-concept/profile clusters. Black is the observed human count; colored lines average the 1,000 matched AI panels. Whole-proposal shaded bands are 2.5th–97.5th percentile panel-selection ranges, not population confidence intervals. In the component grid, columns identify views and rows identify encoders; compare sources within a panel. Hypothesis curves top out at 16 rather than 23 because presence is conditioned on. Different cosine scales prevent reading a common cutoff as equal scientific granularity across encoders or component columns.

**Whole-proposal results.** The following compact table shows human counts and matched AI mean counts, each at n=23.

| Encoder | Illustrative cutoff | Human | Independent AI | Sequential AI | Persona AI |
|---|---:|---:|---:|---:|---:|
| SPECTER2 | 0.900 | 11 | 1.00 | 5.80 | 7.01 |
| SPECTER2 | 0.925 | 14 | 2.00 | 11.26 | 10.50 |
| SPECTER2 | 0.950 | 20 | 4.49 | 18.29 | 15.30 |
| SPECTER2 | 0.975 | 23 | 14.23 | 22.59 | 22.42 |
| BioLinkBERT | 0.900 | 2 | 1.35 | 1.45 | 1.98 |
| BioLinkBERT | 0.925 | 3 | 2.35 | 2.45 | 2.98 |
| BioLinkBERT | 0.950 | 10 | 3.34 | 6.81 | 7.53 |
| BioLinkBERT | 0.975 | 22 | 7.95 | 19.88 | 18.14 |

At all four illustrative cutoffs, the matched mean is lower for each AI condition than for humans under both encoders, with the largest deficit under independent generation. The full curves show that this is not a strict ordering at every possible cutoff: BioLinkBERT persona at 0.9325–0.9375 averages 4.56 clusters against four human clusters. Sequential/persona ordering also depends on encoder and cutoff. At the same illustrative 0.95 threshold, BioLinkBERT gives ten human clusters and SPECTER2 twenty; this difference demonstrates why the numerical cutoff alone does not establish a scientific idea identity or identify a superior encoder.

At 0.95, full-pool AI cluster counts are 4/68, 9/50 and 9/60 for BioLinkBERT and 5/68, 31/50 and 23/60 for SPECTER2 (independent, sequential, persona). These unequal-size totals answer a different question from the matched means and must not be substituted for the n=23 comparison.

![Whole-proposal cluster counts across thresholds](../../results-NCEMS/figures/idea_inventory_20261201/01_whole_threshold_sensitivity.png)

**Component results at illustrative cutoff 0.95.** AI entries are matched-panel means. These are counts of complete component profiles, not separate extracted items.

| Encoder | Component | Matched n | Human | Independent AI | Sequential AI | Persona AI |
|---|---|---:|---:|---:|---:|---:|
| SPECTER2 | Research question | 23 | 23 | 9.27 | 21.26 | 20.32 |
| SPECTER2 | Hypothesis | 16 | 16 | 11.78 | 15.81 | 15.26 |
| SPECTER2 | Methods | 23 | 20 | 9.88 | 16.43 | 19.80 |
| SPECTER2 | Datasets/materials | 23 | 23 | 7.21 | 15.05 | 18.61 |
| SPECTER2 | Contribution | 23 | 22 | 11.49 | 21.31 | 20.75 |
| BioLinkBERT | Research question | 23 | 21 | 10.86 | 19.82 | 19.50 |
| BioLinkBERT | Hypothesis | 16 | 16 | 10.39 | 15.71 | 15.32 |
| BioLinkBERT | Methods | 23 | 16 | 6.87 | 10.19 | 14.62 |
| BioLinkBERT | Datasets/materials | 23 | 20 | 4.85 | 9.44 | 13.88 |
| BioLinkBERT | Contribution | 23 | 20 | 10.90 | 18.12 | 17.95 |

At this illustrative cutoff, independent AI has fewer profiles for every component under both encoders. Sequential and persona generation generally approach the human counts more closely. For methods and datasets/materials, persona has higher matched profile counts than sequential under both encoders at 0.95; this is a descriptive condition contrast, not a causal prompt effect or an encoder-independent ranking of component diversity.

![Whole and component profile threshold sensitivity](../../results-NCEMS/figures/idea_inventory_20261201/02_component_threshold_sensitivity.png)

**Recurrence and Matt’s question.** The new inventory explicitly tabulates clusters represented in exactly k proposals. At BioLinkBERT 0.95, the 23 human proposals occupy ten clusters: four occur once, three occur twice, one occurs three times, and two occur five times (4 + 6 + 3 + 10 = 23 proposals). At SPECTER2 0.95, seventeen occur once and three occur twice, giving twenty clusters. These are valid conditional statements about the operational clustering definition, not a definitive census of unique scientific ideas. AI recurrence histograms report matched expected frequencies (fractional heights) and full-pool integer frequencies separately. Shared/source-exclusive memberships concern the observed compared corpus, not novelty relative to the literature. They do not substitute for the earlier geometric-edge score analysis.

![Illustrative SPECTER2 recurrence — primary](../../results-NCEMS/figures/idea_inventory_20261201/03_recurrence_specter2.png)

[BioLinkBERT recurrence — robustness](../../results-NCEMS/figures/idea_inventory_20261201/03_recurrence_biolinkbert.png)

**Accumulation and alternative counting rule.** Exact without-replacement rarefaction reports expected occupied fixed clusters as the sampled pool grows; curves stop at observed pool size. The human endpoint is 23 proposals. Reaching the same cluster count does not imply covering the same human concepts. A separate Si-style diagnostic counts a proposal as nonduplicate only when its similarity to every earlier proposal is at or below the cutoff; earlier duplicates still participate in this comparison. Evaluate 200 randomized orders, retain all orders, and report order ranges. This is an order-dependent yield, not the complete-linkage recurrence count; pooled randomized orders are not actual generation-chain trajectories. [Si, Yang and Hashimoto](https://arxiv.org/html/2409.04109v1#S7.SS1) motivate this all-earlier comparison, but their MiniLM cutoff is not transferred to our encoders.

**Partition sensitivity and limits.** Refitting at 0.95 on 100 matched human–AI subsets changes the absolute counts substantially. BioLinkBERT human/AI mean counts become 8.17/1.19 (independent), 8.36/4.16 (sequential), and 8.75/4.49 (persona); SPECTER2 gives 20.00/2.36, 20.09/15.45, and 20.02/12.25. The mean human advantage remains in these checks, but cluster membership is contingent on the corpus and partition procedure. These results complement spread and Vendi; they do not establish validated idea identities, remove all style effects, or support generalization to new calls or independent chains. No p-values or population confidence intervals are introduced.

**Deferred calibration.** The prepared 1,600 Gemini judgments (1,455 pairs and 145 reversed-order repeats) are retained as an optional future analysis only. The user deferred submission after reviewing the prompt and purpose. No labels, calibrated cutoffs or scientific-equivalence validation are claimed. The present figures and results stand as a completed descriptive threshold-sensitivity analysis; calibration is not a prerequisite for reporting them with these qualifications.

**Artifacts.** [Figure gallery and captions](../../results-NCEMS/figures/idea_inventory_20261201/README.md) contains all seven figures in PNG/PDF/SVG, including both encoders’ recurrence and accumulation plots and the Si-style diagnostic. [Full findings](../../results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/idea_inventory_20261201/findings.md), [selected count table](../../results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/idea_inventory_20261201/selected_counts.csv), [cluster memberships](../../results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/idea_inventory_20261201/cluster_membership.csv), [recurrence table](../../results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/idea_inventory_20261201/recurrence.csv), [execution verification](../../results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/idea_inventory_20261201/execution_verification.json) and the frozen protocol, input hashes and archived main-figure sample registry support reproduction.


### Results and figure consolidation (December 8, 2026)

All current NCEMS figure families are centralized under [`results-NCEMS/figures/`](../../results-NCEMS/figures/README.md): `production/` contains the pooled manuscript figures and combined PDFs; `model_comparison/` contains the model-separated manuscript supplement; `analysis/` contains the compact/component and encoder-comparison figures; `idea_inventory_20261201/` contains the seven threshold/recurrence/accumulation figures; and `style_diagnostics_20261130/` contains the style-control figure. Associated production tables, sampling registries, captions and manifests remain with their figure families. The primary source data and current numerical analysis outputs remain in `results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/`.

Previous-version tables, figures (including the old production set), slide/draft files, the February summary, and the superseded observed-v1 and Gemini-recovered-v2 analyses are under [`results-NCEMS/archive/`](../../results-NCEMS/archive/README.md). `figures/archive/` is a compatibility link to the archived figure tree, including links to the older analysis previews. Historical paths under `results/` and current run figure subpaths are compatibility links, so existing frozen manifests and notebook builders resolve to the relocated files. These links do not duplicate figure data. No numerical results, scientific thresholds or provider states were changed, and Gemini calibration remains deferred. The relocation inventory verifies preservation of all 1,482 original files (28 byte-identical figure/caption duplicates consolidated through links), 706 image/PDF file hashes and 46 compatibility links.

### Production-method audit and restored all-23 Figure 3 (December 8, 2026)

**Scope and implementation.** In response to the user's panel-by-panel comparison, [Notebook 07](../../notebooks-NCEMS/07_legacy_figure_audit.ipynb), [the analysis module](../../src/NCEMS/legacy_figure_audit.py), and [the runner](../../scripts/ncems/reproduce_legacy_fig3.py) add descriptive sensitivities and reproduce the legacy all-23 core–edge method using the current P05 abstracts. Existing held-out coverage and production Figures 1–5 remain available. All new graphics are in `results-NCEMS/figures/production/`; numerical outputs, source hashes, proposal-level assignments and validation are in the current run's `legacy_figure_audit_20261208/` directory. No generation, extraction, embedding or Gemini-judgment calls are made.

**Evenness clarification.** Archived Figure 2B already measures integrated close-neighbor excess relative to same-size draws from the pooled human/AI cloud; this is the old plan's geometric operationalization of evenness, with positive values meaning more clumping. It is not a newly substituted metric. Legacy code uses 20 empirical quantile radii spanning the 1st–50th percentiles and 999 reference draws; current pooled production uses 32 evenly spaced radii between those endpoints and 1,000 draws with a different RNG. Both use 1,000 matched size-23 AI panels. Applying the legacy grid/null to the current inputs gives BioLinkBERT human/AI values −0.0938/+0.0734, −0.0155/+0.0956, and −0.0568/+0.0612, versus current −0.0920/+0.0751, −0.0147/+0.0958, and −0.0569/+0.0608. All signs persist under both encoders. These implementation changes are small and not a reviewer-requested redesign. The archived hardcoded P=.001 is not transferred; the current inference policy remains descriptive.

**Literature provenance and correction.** All 39,538 old/current PMIDs, titles and abstracts match. Old proposal-to-literature retrieval used rephrased abstracts with truncated CLS BioLinkBERT vectors, not full proposals. Full proposal vectors were used for the old proposal-only geometry. Current retrieval uses P05 scientific abstracts and complete-content token-mean BioLinkBERT vectors. Literature itself was re-encoded: old inputs were labeled title/abstract strings with CLS at a 512-token limit; current inputs join title/abstract without labels and use complete-content pooling. Thus the same model name does not mean the same measurement.

The archived BERTopic builder itself uses **MiniBatchKMeans with 12 clusters after five-dimensional UMAP**, not default HDBSCAN. The current maps fit 12-cluster MiniBatchKMeans directly to full-dimensional normalized literature vectors, separately for BioLinkBERT and SPECTER2. Twelve preserves the old resolution, not fixed semantic categories. Compatible re-encoding is required by the implementation plan; changing the partition was a separate implementation choice. There is no validation establishing the new partition as superior.

**Controlled archived-label sensitivity.** Hold current vectors, nearest-article retrieval and the exact 1,000 size-23 production samples fixed. Transfer the archived BERTopic labels by PMID, without mixing old and new vector spaces or refitting BERTopic.

| Encoder / region partition | Human | Independent AI | Sequential AI | Persona AI |
|---|---:|---:|---:|---:|
| SPECTER2 / current full-space map | 2.989 | 1.061 | 1.615 | 2.064 |
| SPECTER2 / archived BERTopic labels | 6.373 | 2.933 | 5.901 | 6.111 |
| BioLinkBERT / current full-space map | 1.434 | 1.752 | 1.535 | 1.941 |
| BioLinkBERT / archived BERTopic labels | 4.372 | 2.832 | 1.906 | 3.531 |

The BioLinkBERT human crossed check gives 4.944 for old retrieval/old labels, 5.038 for old retrieval/new labels, 4.372 for new retrieval/old labels, and 1.434 for new retrieval/new labels. Only 1/23 human proposals retains its nearest PMID. The current map puts 19 humans into one region and two each into two others. Retrieval and partition interact; the absolute count and BioLinkBERT contrast direction are partition-sensitive. Restoring archived labels restores lower mean AI effective-region occupancy, but selecting a partition because it yields the desired ordering would be inappropriate.

![Literature-region label sensitivity](../../results-NCEMS/figures/production/fig3_regions_map_sensitivity.png)

**Why the held-out method exists.** NOVO's core–edge section requires disjoint C/H/T sets and equal-sized human/AI references to distinguish AI-specific omission from finite-sample human omission. NCEMS adopted that design and fixed C=6/H=8/T=9. Matt questions coverage sample-size stability, literal idea counts and edge quality; he does not request exactly nine targets or removal of the all-23 figure. The v2 plan already warns that peripherality and miss rates share human geometry and a yardstick. The held-out design avoids using targets to fit the cutoff and supplies a human baseline, but its six-distance cutoff, eight-item references, nine targets and single split are unstable. Nine is an implementation allocation, not a validated optimum. The all-23 descriptive analysis and calibrated omission answer related but distinct questions.

**Restored all-23 method and results.** Recompute the human q90 leave-one-out nearest-neighbor cutoff separately for each encoder. Use the legacy centroid-distance formula, k=3 mean neighbor distance and threshold-neighbor-count density. For each of the exact 1,000 production size-23 samples, calculate both human-without-AI and AI-without-human matches. Average conditions equally for the scatter and density tertiles. No p-values or universal “10% chance” line are added; matches are geometric, not scientific idea identities.

| Encoder | Centroid–miss Spearman | Core miss | Middle miss | Edge miss |
|---|---:|---:|---:|---:|
| SPECTER2 | 0.748 | 25.6% | 8.9% | 60.7% |
| BioLinkBERT | 0.721 | 17.6% | 44.0% | 89.8% |

| Encoder | Condition | Human without AI match | AI without human match |
|---|---|---:|---:|
| SPECTER2 | Independent | 38.9% | 0.0% |
| SPECTER2 | Sequential | 37.5% | 4.0% |
| SPECTER2 | Persona | 15.0% | 0.0% |
| BioLinkBERT | Independent | 47.0% | 0.0% |
| BioLinkBERT | Sequential | 65.6% | 54.1% |
| BioLinkBERT | Persona | 33.7% | 10.1% |

BioLinkBERT reproduces a monotonic core-to-edge pattern. SPECTER2's continuous association is positive but density tertiles are nonmonotonic and split tied densities: random tie breaks give core 18.2–25.6%, middle 8.9–19.2%, edge 57.3–60.7%. BioLinkBERT has no boundary ties. The new function was checked against the original archived computation using archived distances and sample memberships; the current region calculation also reproduces all 6,000 production draw values. Four targeted tests cover categorical counts, threshold boundaries, directional matches, centroid geometry and sampling validity.

![Restored all-23 BioLinkBERT core–edge figure](../../results-NCEMS/figures/production/fig3_core_edge_biolinkbert.png)

[SPECTER2 figure](../../results-NCEMS/figures/production/fig3_core_edge_specter2.png) · [Full methods, captions and results](../../results-NCEMS/figures/production/legacy_fig3_captions_and_results.md) · [Numerical results and validation](../../results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/legacy_figure_audit_20261208/)

### Reporting update — December 9, 2026

The user explicitly selected SPECTER2 for main NCEMS reporting and BioLinkBERT for robustness, and restored archived BERTopic article labels as the main literature partition for both. The pooled builder now reads `configs/ncems/reporting_20261209.json`, recalculates region occupancy from current nearest PMIDs and the exact existing sample registry, and retains the former full-space region results as sensitivity fields. Main Figure 3 combines region breadth with all-23 core–edge panels; FigS1 preserves held-out coverage. Unsuffixed Fig1–Fig5 and `NCEMS_main_figures.pdf` resolve to SPECTER2; `NCEMS_robustness_biolinkbert.pdf` contains the parallel robustness packet. The previous production folder is preserved under `results-NCEMS/archive/figures/production_before_reporting_20261209/`. The numerical generation/review diversity results, embeddings, sample membership and frozen November execution configuration are unchanged. This decision changes NCEMS reporting only.
