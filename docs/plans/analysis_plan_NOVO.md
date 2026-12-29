# NOVO analysis plan

## 56-call offline analysis specification — November 30, 2026

The current downstream run uses **all 56 bulk calls** and excludes the separate pilot call 5816366. It combines versioned analyses of the first 12 calls with the remaining 44, recomputing uncertainty from the call effects. Inputs and settings are pinned in [the 56-call configuration](../../configs/novo/novo_56calls_20261130_v1.json). The original 12-call and 44-call result directories preserve the earlier runs. P03 generation is paused.

**NCEMS alignment and aggregation.** The run uses the same pinned BioLinkBERT-large and SPECTER2 encoders, complete-content chunking, cosine spread, Vendi q=1 and supplementary facet formulas. Review effects compare panels on the same human proposal, average targets within calls and weight calls equally. Inference resamples 12 shared program families with 10,000 bootstrap draws. An exact family sign-flip sensitivity is reported, including a review sensitivity that groups programs linked by reviewer reuse. Matching uses 32 seeded draws for ordinary facet analyses and 200 for paired proposal interventions and the proposal component omnibus. Separate results retain the native-complete P01 population and observed P03 prefixes.

### Actual 56-call results

All **112 call × encoder analyses** completed, using **6,868 accepted proposal measurements and 19,902 accepted review measurements**. Whole independent proposal and review comparisons use 56 calls where supported. Sequential whole-proposal estimates use **49 calls** with sufficient matched data. The 37 native-complete proposal calls and the 56 review calls enter the three-endpoint BioLinkBERT Holm family. See the detailed result subsections below for effect sizes, intervals, eligible targets and differences in component availability.

Across the 56 calls, independent AI proposals had **29–33% of human semantic spread** and **65–79% of human effective richness** across the two text encoders. Independent AI reviews of the **same human proposal** had **about 26% of human spread** and **83–84% of human effective richness**. All eight comparisons had adjusted *p* < 0.001. When reviews of different proposals are pooled within a call, the spread gap shrinks with BioLinkBERT and approaches parity with SPECTER2. Independent AI proposals still cover fewer human proposal neighborhoods under both encoders.

[Combined figures PDF](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/NOVO_56_calls_figures.pdf) · [Plain-language figure guide](../../results-NOVO/novo_56calls_20261130_v1/figure_guide_20261201.md) · [Synthesis](../../results-NOVO/novo_56calls_20261130_v1/synthesis.json) · [Primary tests](../../results-NOVO/novo_56calls_20261130_v1/tables/primary_tests.csv) · [Integrity verification](../../results-NOVO/novo_56calls_20261130_v1/verification.json)

**User decision — November 25, 2026:** Pause proposal generation and use the **729 accepted P03 proposals from 55 calls** as the current analysis cohort. Preserve all histories and runtime state for later resumption; no generation restarts without an explicit resume instruction. **Review generation targets original human proposals only; reviews of P01/P02/P03 proposals are outside scope.** The data-record table below and [per-call paused-cohort report](NOVO_P03_paused_cohort_20261125.md) contain current counts. [Dated per-call CSV](../../data/NOVO-data/generated/NOVO_call_records_2026-11-25.csv).

**P05 measurement complete for observed P03 outputs — November 30, 2026:** The 36 additional Flash batches returned **278/278** abstracts and component records, now published to the local v3 registries. Together with 451 prior extractions, all **729 accepted P03 proposals** are measured. The 42 held generation slots yielded no recoverable proposals. [Publication verification](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/remaining_cohort_p03_p05_20261130_v1/publication_verification.json).

**User decision — November 23, 2026: skip external scientific audits for now, in both NOVO and NCEMS.** Extraction, embedding and ordinary diversity analysis must not require `audited=True` or external scientific-validation approval. Accepted, unverified measurements remain eligible under the current acceptance policy. Preserve technical integrity checks, genuine missingness and original scientific-validation metadata; do not mark skipped audits as passed. Independent scientific accuracy/quality claims still require actual reference evidence. This decision supersedes earlier mandatory audit gates; the cross-study code changes are specified in [NCEMS implementation plan, Section 8](implementation_plan_NCEMS.md#8-measurement-acceptance-and-removal-of-audit-prerequisites) and are now implemented and covered by regression tests; see [NCEMS implementation status](implementation_status_NCEMS.md). Historical outputs have not been rewritten.

**Authorized persona batch — November 23, 2026:** [P02 → P05 execution and publication review](NOVO_persona_batch_20261123.md). Schedule 2,034 available proposal-team personas (including 79 partial teams), preserving original slots and excluding 78 missing cards. Reviewed v3 cards merge 15 duplicate publication entries; all original records and decisions are retained. Gemini Carbon Batch generates one independent proposal per persona; Gemini Flash Batch performs P05 on accepted generations only. Persona evidence is provisional, with year precision and unresolved author-identity flags preserved. This is an available-persona development cohort, not complete native-size coverage. No persona synthesis, review generation or other measurement stages are included.

**Current provisional acceptance policy — November 22, 2026:** By explicit user instruction, accept every returned P05/P10 output for now. `measurement_acceptance_policy: accept_all_returned_v1` overrides the earlier source/schema/coverage rejection gates. Repair invalid JSON locally, retain original responses and repair logs, and adapt returned containers for analysis without generating scientific text. Validation results are non-gating warnings; records are **accepted, unverified**, not scientifically validated. Include returned components, abstracts, review claims and model-provided mappings even when older checks fail. An actually absent text/mapping remains missing; never manufacture content to fill it.

The current downstream registry is each trial's `tables/measurement_index_v3.json`, with derived records under `measurements/accept_all_v3/`. `load_measurements()` uses v3 by default; `policy='validated_v2'` explicitly selects the historical stricter subset for sensitivity analysis. No API extraction is rerun to change acceptance policy. See [accept-all implementation and status](NOVO_accept_all_measurements.md). This supersedes the earlier “exclude invalid abstracts/mappings” instructions below for the current provisional analysis.

**Implemented measurement recovery — November 22, 2026:** `novo_measurement_validation_v2` supersedes all-or-nothing P05/P10 acceptance. Preserve original API responses and ledgers. Recalculate offsets only for unique exact quotations; never fuzzy-match, paraphrase or choose among repeated passages. P05 components and abstracts have independent validity flags: usable components remain eligible when their abstract fails, while invalid abstracts are excluded from whole-proposal embeddings. P10 basic claims/stance require review evidence, not accepted P05; optional proposal mappings have separate record/claim validity. Item-recognition endpoints require valid mappings, and structural validity does not establish semantic correctness. Apply these rules symmetrically to human and AI records. Record representation-specific denominators and validation/prompt versions.

Current future defaults: `prompts/novo/v10_measurement_parts`, Gemini 3.8 Flash medium thinking in Batch, optional P10 mapping when a valid component record is supplied. The completion run uses basic-only P10 (no full proposal context) for previously unattempted reviews. Do not rerun already-attempted sources per condition. Use `scripts/novo/recover_bulk_measurements.py` and `NOVO.measurement_recovery.load_measurements`; recovery artifacts live under each trial's `measurements/recovery_v2/` and the authoritative downstream index is `tables/measurement_index_v2.json`. Original failed ledger statuses are historical outcomes, not the new representation-availability counts. See [implementation and live status](NOVO_measurement_recovery_v2.md). The recovery/completion run has finished; [final representation-specific counts](NOVO_measurement_recovery_results_20261122.md) distinguish usable components/basic reviews from valid abstracts and mappings.

**Current memory-anchor revision (q3):** Copy the opening eight words of the generated scientific proposal verbatim into the single memory source quote. The exact-substring and 300-character checks remain enforced. This anchor establishes document linkage, not scientific validation of the summary. Prior scheduled slots retain their outcomes: slot 3 succeeded; slots 1, 2 and 4 failed metadata checks. The gate now uses scheduled slots 5 and 6. Accepted earlier output is included once in final exports, and resolved slots are never regenerated. Current execution reads launch_manifest_q3.json.


**Bulk memory-format revision (q2):** The first two scheduled independent proposals completed but failed the source-quote metadata checks. Retain those failed slots without replacement. Remaining generation requests specify exactly one plain-text, exact-substring memory quote of 40–100 characters (within the original <=300-character contract). Summary text remains 150–250 words; full proposals and N_c schedules are unchanged. The revised generation gate checks the next scheduled slots, 3 and 4. Original requests/responses are preserved under runtime_initial_quote_check; current runtime uses the q2 manifest. Human P05 submissions are not repeated.


**Authorized bulk execution — November 20, 2026:** The user approved the study-defined format and Gemini execution for all remaining calls. Active prompts are `prompts/novo/v9_study_format`: archive scientific scope, explicit study-defined formatting/criteria, soft within-call human-median length targets and no numeric AI scores. Native-size sequential generation retains a maximum of 20 predecessor summaries; the analysis cap is null. See [frozen bulk protocol and execution](NOVO_gemini_bulk_run_20261120.md). Earlier missing-historical-format gates are resolved by this explicit design choice, not by claiming recovered historical rubrics.


**Current local preparation — November 20, 2026:** Merge admissible assessment versions from the same reviewer and proposal into one source-linked review. Preserve distinct comments; remove exact repeated sentences/paragraphs across versions. Do not merge different reviewers. Retain all raw versions, source IDs, scores and offsets; conflicting scores become missing in the composite, never averaged. Included `Historic` records remain in the cohort; that label does not establish chronology. Future requests use `prompts/novo/v9_cost_cleanup` (the v9 memory protocol with shorter administrative instructions and compact JSON). Independent generation and P05/P10 use Gemini Batch; sequential generation stays standard. See [local checks and merge specification](NOVO_local_request_checks.md). This supersedes earlier unresolved-version exclusion instructions; historical frozen runs remain unchanged.


**Current approved execution design — November 20, 2026:** [Native-size sequential generation with random memory of at most 20 summaries](NOVO_random_memory20_implementation.md) supersedes the total-generation cap. Gemini Carbon schedules N_c independent and N_c sequential proposals per call. At step k, use all k−1 earlier summaries if k−1≤20; otherwise sample 20 uniformly without replacement from all earlier slots using a frozen per-step seed, then present them in chronological order. Independent generation/reviews and Flash P05/P10 use Batch; sequential generation uses standard transport. New prompt bundle v9; historical runs remain unchanged. Analysis has no default 20-proposal cap.

**Model scope:** Gemini Carbon remains primary; Flash Batch performs P05/P10. OpenAI/Opus are optional robustness-subset models. Earlier cap20 options refer to a superseded generation-count cap; the current cap applies only to sampled memory.

**Option under consideration — November 20, 2026:** [Gemini-primary study with optional ten-call cross-model checks](NOVO_gemini_primary_option.md). Current-price all-Batch scenarios are about $1,180–$1,835 before optional robustness. Sequential Batch needs a new coordinator and potentially many dependent rounds. This is an estimate, not an adopted model/scheduler change; current defaults and frozen runs remain unchanged.

**Latest scope and cost decisions — November 20, 2026:** [Balanced-pool option, Gemini Batch and no expert ratings](NOVO_balanced_pool_and_batch.md). Total N/R across three models is a proposed design with two sequential-history alternatives, not yet the scheduler default. Future Gemini independent proposals and reviews now route to Batch; P05/P10 remain Flash Batch. Expert ratings/P14 and the prospective AI–human quality comparison are removed from active scope; recognition correctness is not established without independent reference judgments. Earlier expert-rating requirements below are superseded. No paid run was launched.

**Dataset budget snapshot — November 20, 2026:** [Current task/model inventory and full-dataset cost scenarios](NOVO_full_dataset_cost_estimate.md), with an [offline estimator](../../scripts/novo/estimate_full_dataset_cost.py). Covers 57 calls, 2,112 proposals and 6,721 reviewer groups; distinguishes retained Astra generation from future GPT-5.6, Flash Batch measurements, optional persona work, failure-driven missingness and longer-history costs. This is a budget estimate, not a protocol change or launch authorization.

**Results layout — November 20, 2026:** Results now mirror generated data at `results-NOVO/5816366/full_nonpersona_v2/`. `analyses/astra_interim/` preserves the existing preliminary full-call report; `analyses/flash_v2/` is the current pending measurement branch; trial audits live in `audits/`. Ten superseded experiment-result folders were deleted. Future call-specific output follows `results-NOVO/{call_id}/{trial_id}/analyses/{measurement_version}/`. [Storage guide](NOVO_output_storage.md).

**Current storage — November 20, 2026:** [Call-first storage and cleanup](NOVO_output_storage.md). The sole retained trial is `data/NOVO-data/generated/5816366/full_nonpersona_v2/`, with readable proposals/reviews and JSON tables at its top level, generation ledger under `runtime/`, and current extraction jobs under `measurements/`. Nineteen obsolete run folders and seven old export branches were deleted. Frozen accepted outputs are unchanged; older storage paths below are historical. Future runs are frozen separately per call.

**Latest failure/pooling decision — November 20, 2026:** [Failure retention and available-model pooling policy](NOVO_failure_and_pooling_policy.md). Retain refused/truncated outputs as failed jobs; no recovery reruns, fallback, replacement draws or token escalation are scheduled. Future defaults use one attempt per job. Primary presentation will compare humans with successful AI outputs pooled across models, separately by call and condition, using size/target matching; retain composition/failure diagnostics and common-mixture condition sensitivity. This changes the estimand to successfully delivered output under the workflow. Existing per-model tables and the earlier per-model multiplicity family are historical; pooled analysis and its revised confirmatory family must be implemented/frozen before confirmation. Opus `bio` refusals are billable, so no cost-free-refusal assumption is made.

**User follow-up decisions — November 20, 2026:** [Read the evidence, explanations and implementation boundaries](NOVO_audit_followup_decisions.md). Retain the chosen call-selection policy. Future substantive proposal comparisons use P05 scientific abstracts/components; original proposals remain source/QA records, not a diversity endpoint. Future review prompt v7 replaces generated null-score explanations with fixed compatibility codes for unverified scales. Expensive expert quality/idea coding uses prespecified nested subsets. Author-context expansion, paired H5 changes, P10 dependency separation, revised brief limits, Gemini generation settings/history, and pooled-review endpoints remain recommendations pending versioned implementation/validation. The current frozen extraction branch remains v6/Flash medium; no historical result is relabeled.

**Scale-readiness audit — November 20, 2026:** Read the [scientific and implementation audit](NOVO_scale_readiness_audit.md) before extending this development run to the full dataset. It identifies selection/comparability risks, a reproduced P10 validation gap, missing hypothesis tests and unresolved measurement validation. Its recommendations are **not yet implemented protocol changes**; frozen runs retain their original definitions. The audit also lists conflicting historical/current statements in this document that must be reconciled before confirmation.

## Overview

**Active cost policy — November 20, 2026:** Future P05 abstracts/components and P10 review extraction use **`gemini-3.8-flash`, medium thinking, Google Batch API**, uniformly for human and AI sources. Use `configs/novo/defaults_v2.yaml` when creating future run configurations; use `configs/novo/full_5816366_flash_batch_measurement_v2.yaml` for this completed-generation call. Proposal/review generation remains a separate decision: preserve this call's 56 Astra proposals and 166 reviews; future OpenAI generation uses `gpt-5.6-sol`, with Gemini Carbon and Opus unchanged. Earlier Astra and Carbon measurements are historical, not pooled into Flash measurements. No further Carbon extraction is scheduled.


**Draft date:** November 18, 2026. **Last revised:** December 1, 2026. **Status:** 56-call observed-output analysis completed. The separate call-5816366 pilot remains archived.

**Implementation update:** the pilot code and offline tests are now present; [implementation status](implementation_status_NOVO.md) separates implemented infrastructure from unresolved scientific validation and live execution. Historical statements below about proposed files describe the protocol's drafting state, not the current code inventory.

**Pilot prompt revision:** the user-approved [scope and narrative-format addendum](pilot_prompt_revision_NOVO.md) governs the v2 proposal/review prompts and matched v3 smoke rerun. It removes missing-credential boilerplate, allows natural internal proposal organization, and separates free-form review assessments from criterion metadata. The prompt examples below retain the historical v1 baseline; use `prompts/novo/v2` with the revised call packet for the new pilot.

**Current execution/export update:** the [storage and downstream guide](NOVO_output_storage.md) explains the archive and new accepted-record exports. The subsequent pilot restored OpenAI generation and added `claude-opus-5-5` reviews as an explicitly separate model condition; Fable historical outputs remain archived, and Opus proposal cells were not dispatched to bypass recorded safety refusals. The [current output index](../../data/NOVO-data/generated/exports/pilot_5816366_current/README.md) records exact coverage and remaining missing cells.

**Full-call execution accepted — 2026-11-20:** Run call 5816366 under G-independent/G-sequential-different and R-independent/R-focus-diverse with GPT, Gemini and Opus exact IDs from `configs/novo/full_5816366_nonpersona_v2.yaml`. Schedule 28 proposals per model/condition (168 total) and the native 83 reviews per model/condition across all 28 human targets (498 total). These are new versioned draws; do not pool the smoke sample. Retain refusals, technical failures and incomplete sequential chains. P05 v4 returns complete component records plus source-linked scientific abstracts in one response (superseding the initial v3 citation-location implementation). Abstract target: 300–450 words, soft only; out-of-range faithful text remains retained and flagged. P06 stays retired and P07 is not scheduled. The full-call primary whole representation is `scientific_abstract_v1`, with original-text sensitivity and all five P05 components; semantic/expert validation is still pending. No PubMed corpus has yet been supplied/frozen for literature-relative conclusions. Configuration freezes bounded retries, 900-second transport timeouts and a maximum eight-hour generation execution window. APIs incur usage charges; no provider invoice or exact monetary cap is inferred from token budgets.

**Earlier November 20 model decision (extraction tier superseded below):** Preserve the completed call's **56 Astra proposals and 166 Astra reviews** with their original `gpt-6.2-astra` identity. Future OpenAI proposal/review generation defaults to `gpt-5.6-sol`, the current standard GPT-5 flagship, alongside `gemini-4-carbon` and `claude-opus-5-5`; see `configs/novo/defaults_v2.yaml`. Its official listed $4/$20 per million input/output tokens are promotional through November 30, 2026 and must be rechecked before future execution ([model documentation](https://developers.openai.com/api/docs/models/gpt-5.6-sol)). This is a future configuration, not an OpenAI rerun or relabeling of existing outputs. P05 and P10 now use **Gemini only**, uniformly across human and AI sources. Astra measurements remain archived and must not be pooled with Gemini measurements. No Astra extraction resumption or credit restoration is assumed.

**Full-call yield and earlier Carbon pilot branch (now archived):** All 666 generation jobs are resolved: **94 accepted proposals and 411 accepted reviews**. Proposal yield by independent/sequential condition: Astra 28/28, Gemini 28/6, Opus 4/0; review yield by independent/focus-diverse condition: Astra 83/83, Gemini 83/83, Opus 39/40. Refusals, technical failures and blocked sequential descendants remain missing; accepted counts do not establish full native-size completion. The now-archived Carbon measurement branch is `full_5816366_gemini_v2`: prepared records in `data/NOVO-data/prepared/`, generated/derived text in `data/NOVO-data/generated/exports/`, analytical artifacts in `results-NOVO/`, each under that branch name. `configs/novo/full_5816366_gemini_measurement_v2.yaml` specifies Gemini low thinking and a 32,768-token output cap. `scripts/novo/finish_5816366_gemini.py` runs bulk extraction and local analysis independently of notebooks; `notebooks-NOVO/08_full_5816366_gemini_results.ipynb` is the saved-results interface when built. The preceding v1 Gemini pilot accepted 3/4 P05 records; one failed JSON/component-ID validation. P05 v5 clarifies that optional component records belong inside `components`, and links/abstracts reference item IDs rather than aim IDs. It preserves the scientific task, source checks and abstract policy; v1 pilot measurements are archived, not pooled. Its four-record v2 pilot passed, but the user chose the cheaper Flash tier before any Carbon bulk run. P06 remains retired and P07 unscheduled.

The possible historical review linkage mismatch for proposal 1188562 is retained and flagged, with inclusion/exclusion sensitivity; no automatic reassignment. Numeric review scores remain null until verified anchors exist. One full call cannot support population-level inference. Expert idea counts, scientific recognition accuracy and quality/edge scores require external judgments and remain explicitly gated.

**Accepted workflow decision — 2026-11-20:** P06, the separate LLM source-grounding audit, is retired. P05 extraction retains deterministic schema, exact-quote, source-offset and relationship-ID checks. This does not silently mark extraction scientifically validated. Historical P06 prompt files and the unexecuted frozen audit schedule are retained for provenance, but current planning, prompt rendering, request validation and runner dispatch reject P06. No further P06 approval is pending.

**Historical smoke measurements:** 39 P05 extractions (28 human + 11 AI proposals), 21 P10 review extractions, original-text and provisional component/appraisal embeddings, and exploratory diversity comparisons have been completed. P07 has not run. The pilot uses `original_scientific`, `extracted_provisional` and `appraisal_provisional`, plus a legacy pooling sensitivity; it does not use the planned `verified_neutral` branch. See [the downstream report](../../results-NOVO/pilot_5816366_downstream_v1/report.md). The subsequently accepted P05-derived scientific abstract is implemented in the current branch described above; P07 remains unscheduled.

**Plan/code synchronization:** When the user accepts a concrete workflow change, update this plan, affected notebooks, scripts, tests and current status/report descriptions together. Record accepted versus proposed changes explicitly. Preserve frozen historical configurations, prompt versions and outputs; new measurements need new versioned identities. Do not leave retired tasks dispatchable or present a contemplated design as implemented.

This study tests whether the NCEMS double-compression findings generalize across funding calls: whether AI produces less diverse scientific proposals and whether AI reviews of the same applicant proposals provide less diverse scientific appraisals. The extension locates compression in research questions, hypotheses, methods, data, contributions, and their scientific connections, and separately tests the quality of reviewer recognition.

**The call is the replication unit.** Within a call, compare each model's proposal set with the equally sized eligible applicant set. For reviews, compare each model's panel with the eligible human panel of the same applicant proposal, then summarize proposal-level effects within the call. Call families and repeated reviewers introduce dependence that must be represented in inference.

This plan follows the broad section sequence of `analysis_plan_v2.md` and adds explicit research questions, hypotheses, schemas, prompt specifications, and implementation gates. It supersedes the illustrative NOVO workloads in the November 12 experimental protocol for this study. It does not replace the historical NCEMS results record.

**Implementation companion:** [NOVO implementation plan](implementation_plan_NOVO.md) defines the package architecture, data contracts, durable job execution, recovery rules, CLI/notebook interfaces, tests and ordered milestones. This analysis plan remains the authority for scientific conditions and endpoints.

**Reading guide:** [Questions and hypotheses](#research-questions-and-hypotheses) · [Current data](#data-used-actual) · [Study conditions](#experiment-conditions) · [Code changes](#concrete-code-changes) · [Prompts](#prompt-specifications) · [Execution order](#next-priority-execution-order).

### Decisions established in the discussion

- Generate each complete proposal in one pass. There is no preliminary idea/plan, expansion, critique/revision, or two-stage comparison in the current study.
- Future proposal and review generation uses `gpt-5.6-sol`, `gemini-4-carbon`, and `claude-opus-5-5`, with each model analyzed separately. Completed call-5816366 Astra outputs and historical Fable/Opus smoke branches retain their original identities.
- Primary Gemini generates **N_c independent proposals and N_c sequential proposals** per call. Only memory is capped at 20 sampled predecessor summaries; the target generation count stays equal to the eligible human count.
- Each model generates **R_ci reviews of applicant proposal i**, where R_ci is the number of eligible distinct human assessors with an admissible assessment of that proposal.
- Primary model is Gemini Carbon. OpenAI/Opus are optional robustness-subset models with a separately frozen scope. Do not include their historical outputs in the Gemini-primary pool.
- Exactly three proposal conditions (G-independent, G-persona, G-sequential-different) and three review conditions (R-independent, R-persona, R-focus-diverse) are specified.
- Independent call-only generation and independent review are the primary NOVO conditions. Persona conditions test expertise conditioning. Sequential differentiated generation (P03) and varied review-focus panels (P13) provide prespecified secondary tests designed to encourage diversity.
- Preserve whole-proposal analyses and add scientific-component analyses. Retain extracted components before any style rewrite.
- Apply the same new measurement pipeline to NCEMS and NOVO, while preserving the original NCEMS outputs as a legacy branch.
- Core–edge analysis must include an equal-size human-reference omission baseline.

### Evidence sources and status vocabulary

| Source | Use in this plan |
|---|---|
| `data/NOVO-data/included-research_projects_investigator/` | Current selected call JSON files and inventory, inspected November 18 |
| `data/NOVO-data/original/reviews_extended.csv` | Source assessment types, statuses, reviewer IDs, and versions |
| `src/rebuild_novo_reviews.py` | Existing lossless grouping of assessments and recommendations |
| `src/select_novo_calls.py` | Existing selection rules and their limitations |
| `docs/plans/analysis_plan_v2.md` | NCEMS workflow, outcomes and unresolved statistical issues |
| `src/rephrase_pipeline.py`, `src/prepare_proposals_for_analysis.py`, `src/prepare_reviews_for_analysis.py` | Current text extraction, pooling and preparation behavior |
| `docs/writing/double compression/new_agency_experimental_protocol.md` | Earlier proposed contribution-level validation and calibrated coverage design |

“Observed” below means checked in current local records or code. “Proposed” means specified here but not implemented. “To freeze” identifies a decision requiring pilot evidence or verified archival metadata before confirmation. Proposed paths and module names are not claims that those files already exist.

## Research questions and hypotheses

### Questions, estimands and tests

Conditions are defined under Experiment Conditions. Each hypothesis is evaluated per exact model version; pooled-model results are secondary.

| ID | Research question and proposed hypothesis | Endpoint and comparison | Status |
|---|---|---|---|
| RQ1 / H1 | Does proposal compression replicate across calls? **H1:** Under independent call-only generation, AI has lower whole-proposal spread and effective richness than applicants. | Within-call log AI/applicant mean-pairwise-distance and Vendi q=1 ratios, summarized equally across calls; predicted aggregate effect <0. | Confirmatory core |
| RQ2 / H2 | Where in scientific content does compression occur? **H2:** Compression differs across questions, hypotheses, methods, datasets and contributions. No component ordering is assumed. | Within-call differences between component-specific log ratios; omnibus component interaction before pairwise contrasts. | Prespecified secondary; two-sided heterogeneity |
| RQ3 / H3 | Does AI disproportionately omit distinctive scientific ideas? **H3:** Excess AI omission over an equal-size human reference increases with independently defined call-local peripherality. | Per-call slope/contrast of AI-minus-human omission against peripherality; whole, component and linked-contribution endpoints. | Key secondary, dependent on matching validation |
| RQ4 / H4 | Do AI reviewers converge more than human reviewers? **H4:** Independent AI panels have lower within-proposal whole-review spread. | Matched R_ci panels; proposal-level differences or log ratios aggregated within call, then across calls. | Confirmatory core |
| RQ5 / H5 | Is review convergence concentrated in particular judgments? **H5:** Weakness appraisals show a larger AI/human spread reduction than strengths. Component-specific differences are tested without an assumed ordering. | Paired weakness-versus-strength effect contrast on a common eligible set; separate component-attention and appraisal-diversity endpoints. | Prespecified secondary |
| RQ6 / H6 | Does expertise conditioning change compression? **H6a:** Persona changes proposal/review semantic diversity; **H6b:** persona improves lexical diversity. Semantic improvement and residual deficit are separate tests. | Persona-minus-independent effects on the same calls, model versions and records; lexical controls and semantic endpoints. | Prespecified secondary; H6a two-sided, H6b directional |
| RQ7 | Recognition correctness cannot be estimated without independent reference judgments. | P10 component attention, claims and stance remain descriptive; no expert rating stage is scheduled. | Accuracy endpoint unavailable under current scope |
| RQ8 | Do compressed judgments predict different funding outcomes or rankings? | Assessment-only within-call AUC, paired human/AI AUC differences, score spread, rank agreement and aggregation curves. | Exploratory; funding is an institutional outcome, not independent scientific truth |
| RQ9 | How robust is measured scientific-content compression to measurement choices, and how does it vary by call? | P05 abstract/component fidelity, source-content preservation, extraction/embedding and length sensitivities; heterogeneity by instrument, field, year, call size, evidence requirements and family. Original proposal prose is source/QA, not an additional diversity endpoint. | Exploratory measurement robustness and generalization; no generation-stage mechanism claim |
| RQ10 / H10 | Does sequential differentiation reduce proposal compression? **H10:** G-sequential-different increases within-call spread/richness relative to G-independent. | Paired call effects at native N_c where complete, otherwise at matched available size, same model/settings/full-proposal-plus-summary format; seeded size matching against humans and independent AI. Report incomplete chains and do not claim quality. | Prespecified secondary; two-sided tests with directional prediction |
| RQ11 / H11 | Do varied evaluation priorities reduce review compression? **H11:** R-focus-diverse increases substantive appraisal diversity relative to R-independent. | Matched R_ci, component/stance spread, validated issue coverage, unsupported-critique rate. | Prespecified secondary; increased diversity alone is not improved reviewing |
| RQ12 | How many coded scientific ideas recur or remain exclusive to each sampled source, and how does their number scale with generation volume? | Adjudicated idea incidence and frequency spectra; accumulation and Vendi curves; finite-budget crossing of human targets and calibrated coverage. | Secondary descriptive/scaling; thresholds and coding validated before confirmation |
| RQ13 | Prospective AI–human proposal quality comparison removed by user decision. | No P14/expert ratings. Archival human score–peripherality association only if scales/support permit. | Out of active prospective scope |

H1 and H4 test the core replication; H2/H3/H5 explain its location. RQ7 is needed before describing reviewers as better or worse at scientific recognition. Lower semantic diversity alone does not establish inferior judgment.

### Results from the 56-call run — research-question summary

| Question | 56-call result or availability |
|---|---|
| RQ1 / H1 | Independent AI proposals had roughly one-third of human spread. The 37-call primary test estimated 34% of human spread and 79% of human effective richness with BioLinkBERT. |
| RQ2 / H2 | The gap varied by component. For example, independent AI methods had 32% of human methods spread and contributions had 58% of human contribution spread with BioLinkBERT. |
| RQ3 / H3 | Independent AI found close neighbors for fewer held-out human proposals under both encoders. The sequential and persona results depended on the encoder. Scientific idea matching remains unmeasured. |
| RQ4 / H4 | Independent AI reviewers assessing the same proposal had about one-quarter of human spread. The gap was smaller when reviews were pooled across proposals within a call. |
| RQ5 / H5 | Independent AI praise retained less of human praise spread than AI criticism retained of human criticism spread. Focus-diverse panels showed the reverse pattern. |
| RQ6 / H6 | Persona proposals were 2.26–2.55 times as spread out as independent AI proposals on matched comparisons. The change in local vocabulary variety was small and statistically inconclusive. |
| RQ7 / RQ8 | Recognition accuracy requires independent judgments about the validity of appraisals. Ranking and funding comparisons require eligible scores. |
| RQ9 | Restricting proposals to similar lengths left the independent and persona spread results nearly unchanged. Sequential spread stayed below human spread on the smaller length-matched sample. |
| RQ10 / H10 | The observed sequential proposals were 1.99–2.22 times as spread out as independent AI proposals in the 49 calls eligible for the paired comparison. |
| RQ11 / H11 | Focus-diverse reviews had 70–79% more whole-review spread than independent AI reviews when comparing the same targets and review slots. |
| RQ12 | None of the observed AI proposal curves reached full human effective richness in its call. Counts of unique or repeated scientific ideas require separately coded ideas. |
| RQ13 | Prospective quality assessment remains outside the active scope. |

### Multiplicity and interpretation

Current confirmatory family: Gemini Carbon × three endpoints (whole-proposal spread, whole-proposal Vendi q=1, whole-review spread) under the independent condition, for **three tests**, controlled by Holm at family-wise alpha 0.05. Optional cross-model robustness and random-memory sequential/focus contrasts have separately declared secondary families. Use two-sided inference with directional hypotheses: a significant effect in the opposite direction contradicts the prediction. Report unadjusted and adjusted p-values and effect intervals.

The primary whole-proposal representation is the P05 source-linked scientific abstract, accompanied by full extracted scientific components. It is not labeled expert verified before validation. The abstract length target is soft, with faithful out-of-range text retained and flagged. Original proposal text remains source evidence/QA; its stylistic diversity is not a substantive comparison endpoint under the November 20 follow-up decision. Earlier original-text results are historical development diagnostics. H1 and H4 may use different eligibility populations; both must be displayed.

For secondary endpoints, define families before confirmation: component contrasts; calibrated omission; persona contrasts; review-field contrasts. Add named secondary families for sequential-generation contrasts and review-focus contrasts across their declared endpoints and all three models; keep residual AI/applicant gaps distinct from intervention improvements. Apply BH FDR within each named family across the models, conditions and components actually tested. Do not create a separate family for every call. Report all planned endpoints, not only significant ones. Exploratory outcomes remain labeled exploratory.

Do not infer a difference from “significant here, nonsignificant there.” Test the paired difference between component/condition effects. A nonsignificant persona improvement does not prove no improvement; claims that recovery is negligible require a prespecified equivalence margin and sufficient precision. Negative findings, invalid assumptions and failed extraction validation remain reportable.

## Pipeline steps at a glance (P00–P14)

The P identifiers name prompt specifications, not a single sequence that every record passes through. The table summarizes the current design using [the default configuration](../../configs/novo/defaults_v2.yaml) and [the current measurement prompts](../../prompts/novo/v10_measurement_parts/). Retired and optional steps remain listed so older references are interpretable. Detailed prompt specifications appear later in this plan.

| Step | High-level purpose | Input | Output | AI model | Current status | Records / data status — paused P03 census: 2026-11-25 (CST); scope specified below |
|---|---|---|---|---|---|---|
| **P00 — Build the call packet** | Establish the scientific scope and requirements shared by generation and reviewing. | Historical call materials with source section IDs; supplied format/rubric information. | Checked call packet with scope, eligibility, format, criteria, score anchors, source evidence and unresolved fields. | No AI model assigned in current defaults; prepared packets require checking before use. | Preparation specification; an unchecked extraction is not an approved packet. | 56/56 call packets prepared; 0 missing. Cohort: 2,084 human proposals and 6,638 merged human reviews. Local preparation; no API extraction. |
| **P01 — Independent proposal generation** | Create a baseline proposal without seeing other proposals. | Checked call packet, admissible background and study-defined format/length guidance. | One complete scientific proposal plus a compact source-linked memory summary. | `gemini-4-carbon` (Batch). | Active: G-independent; also supplies the first proposal in a sequential chain. | 2,049 accepted / 35 failed / 0 pending, of 2,084 slots. All 333 JSON failures repaired; 327 recovered, 6 retain non-JSON issues. No API retries. |
| **P02 — Persona proposal generation** | Test whether supported scientific expertise changes the proposals produced. | P01 inputs plus a sanitized, evidence-grounded applicant expertise profile. | One complete proposal and memory summary under the same output contract as P01. | `gemini-4-carbon` (Batch). | Completed: separate G-persona development cohort across all 57 calls, using available proposal-team personas. | 2,033 accepted / 1 unresolved provider refusal / 0 pending, of 2,034 scheduled slots; 78 of 2,112 human proposal slots excluded for missing personas. Of 22 initial failures, 13 were repaired locally without scientific-text changes and 8 were successfully regenerated with the same personas and slots. |
| **P03 — Sequential differentiated proposal generation** | Encourage substantive differences from earlier proposals within the same chain. | P01 inputs plus all earlier summaries up to 20, or a seeded uniform sample of 20 predecessors, presented chronologically. | One new complete proposal and memory summary per slot, with recorded history IDs and chain position. | `gemini-4-carbon` (standard API; sequential dependencies). | **Paused by user (Nov 25):** G-sequential-different; saved histories and original slot identities retained. | **729 accepted / 2,084 scheduled across 55 of 56 calls**. Twelve complete chains contain 355 proposals; 43 partial chains contain 374. Call 5888264 has zero accepted P03. Thirteen slots remain truncated failures, 29 have uncertain outcomes, and 1,313 downstream slots are unsubmitted. Both latest JSON failures were repaired locally. Two chains can resume at their next slots (157 remaining); other incomplete chains remain held. **Generation paused; no automatic retries.** |
| **P04 — Proposal expansion** | Formerly expand an initial concept into a full proposal. | Historical concept-stage output; no current input. | No current output; P01–P03 generate complete proposals directly. | None. | Retired. | 0 completed / 0 failed / 0 scheduled; retired. |
| **P05 — Proposal components and scientific abstract** | Put human and AI proposals into comparable, source-linked scientific representations. | Immutable proposal sections and the component schema, without origin or funding outcomes. | Complete aims/components and relationships, exact source evidence, missingness/unresolved fields, and a source-linked scientific abstract. | `gemini-3.8-flash`, medium thinking (Batch), uniformly across human and AI sources. | **Completed for all available proposal records in the 56 bulk calls.** Accepted, unverified outputs retain availability flags. | 6,868 accepted P05 records: 2,084 human, 2,049 P01, 2,006 P02 and 729 P03. Usable abstracts: 6,866. Usable component text: 6,867. The 278 November 30 P03 extractions are published. |
| **P06 — Source-grounding API audit** | Formerly use a separate LLM pass to audit extracted content against the proposal. | Historical P05 records and original source sections; no current input. | No current output; P05 retains deterministic schema, quote, offset and relationship checks. | None. | Retired; no API audit is scheduled or required. | 0 completed / 0 failed / 0 scheduled; retired. |
| **P07 — Neutral rephrasing** | Express validated scientific content in a consistent register while preserving distinctions. | P05 component records with required scientific-validation metadata and supporting passages. | Neutral component text linked to source item IDs and, when requested, whole scientific text. | Unassigned in current defaults; an explicit measurement model would be required. | Optional implemented proposal stage, currently unscheduled; P05 already supplies the primary abstract. | 0 completed / 0 failed / 0 scheduled; not run in this bulk cohort. |
| **P08 — Independent review generation** | Produce a baseline scientific assessment without seeing other reviews. | Call/rubric packet, **original human** applicant proposal dossier and common review-format guidance. | Assessment text, dossier limitations and score fields; scores remain null when scales are unverified. | `gemini-4-carbon` (Batch). | Active: R-independent; panel size matches the eligible human reviewers for each proposal. | 6,630 accepted / 8 failed / 0 pending, of 6,638 review slots, all reviewing human proposals. Within the 55 P03-contributing calls: 6,594 accepted of 6,602 slots. |
| **P09 — Expertise-persona review generation** | Test whether supported reviewer expertise changes scientific appraisals. | P08 human-proposal inputs plus a sanitized, evidence-grounded reviewer expertise profile. | The same review schema as P08, from an independent request for each reviewer slot. | `gemini-4-carbon` if enabled (Batch). | Optional: R-persona is defined but not enabled in the current primary run. | 0 accepted / 0 failed / 0 scheduled; persona reviewing not enabled. |
| **P10 — Review-appraisal extraction and optional mapping** | Measure what each human or AI reviewer actually says, including stance and scientific focus. | Immutable human/AI reviews of human proposals; human-proposal components/source sections are optional mapping context. | Atomic source-linked claims with stance, component labels, optional target-item mappings, administrative content and unresolved issues. | `gemini-3.8-flash`, medium thinking (Batch), uniformly across human and AI sources. | Active measurement; basic claim extraction can proceed without P05 mapping context. Claims are not independently verified judgments. | 19,902 accepted / 0 rejected / 0 pending: 6,638 human + 13,264 AI reviews. Scientific appraisal text: 6,567 human + 13,264 AI = 19,831; 71 human records have none. 7 JSON repairs. |
| **P11 — Component-guided review generation** | Formerly require a separate component-by-component review condition. | Historical proposal/component checklist; no current input. | No current output; P10 measures component attention across the retained review conditions. | None. | Retired. | 0 completed / 0 failed / 0 scheduled; retired. |
| **P12 — Scientific matching for coverage screening** | Screen whether one proposal covers another's scientific components and defining relationships. | Target and candidate component records with supporting passages. | Per-component equivalence/overlap/difference judgments, linked-contribution matches, evidence and unresolved cases. | Unassigned in current defaults; an explicit measurement model would be required. | Specified screening stage; scientific coverage claims require calibrated matching and validation. | 0 completed / 0 failed / 0 scheduled; no matching run or outputs in this bulk cohort. |
| **P13 — Varied review-focus panels** | Test whether different scientific evaluation priorities increase substantive appraisal diversity. | P08 human-proposal inputs plus one prespecified, applicable focus per reviewer slot; balanced assignments across the call. | Reviews in the P08 schema, with the same panel size as the human and independent-AI conditions. | `gemini-4-carbon` (Batch). | Active: R-focus-diverse; more diverse appraisals alone do not establish better reviewing. | 6,634 accepted / 4 failed / 0 pending, of 6,638 review slots, all reviewing human proposals. Within the 55 P03-contributing calls: 6,598 accepted of 6,602 slots. |
| **P14 — Blinded human proposal-quality ratings** | Formerly collect independent expert judgments for proposal-quality comparisons. | Masked proposal, call, admissible evidence, verified rubric and rating instructions. | Human criterion ratings, justifications, confidence and conflict/familiarity records, if collected. | None; this is a human rating form. | Removed from active scope; no expert-rating collection is scheduled. | 0 ratings collected / 0 failed / 0 scheduled; removed from scope. |

**Count scope and date:** Proposal-table counts, review-table counts, human/AI review targets and bulk measurement-registry counts were rechecked on **2026-11-25 (CST)** for the **56-call bulk run**, excluding pilot call 5816366. The paused P03 analysis snapshot includes **729 accepted proposals from 55 calls**; the remaining call, 5888264, has no accepted P03 output. P02’s headline remains the separate **57-call persona cohort** (2,033 accepted), including 27 pilot proposals; the 56 bulk calls contain 2,006 persona proposals and the 55 P03-contributing calls contain 1,995. Detailed representation-quality counts retain the earlier recovery audits. Counts refer to unique selected records or scheduled slots, not retry attempts or Batch jobs. Original failed attempts remain preserved alongside selected replacement provenance. P01 counts G-independent; each sequential chain’s first proposal uses the P01 prompt but is counted only under P03.

**Paused P03 analysis cohort (2026-11-25):** The [per-call coverage table and frozen cohort](NOVO_P03_paused_cohort_20261125.md) list all 56 bulk calls, including the 55 contributing P03 records. Across those 55 calls, accepted proposal counts are **2,072 human, 2,037 P01, 1,995 P02 and 729 P03**. **Reviews assess human proposals only:** 6,602 human reviews, 6,594 P08 reviews and 6,598 P13 reviews in these calls. Reviews of generated P01/P02/P03 proposals are outside scope, not missing data. After the November 30 publication, **729/729 accepted P03 proposals have P05**. Generation remains paused while this cohort is used for analysis. Saved prefixes allow later continuation: two repaired chains have 157 immediately resumable downstream slots; chains with unresolved truncated/uncertain predecessors remain held. An explicit resume instruction is required before relaunch.

For generation, “successful” means locally accepted output and “failed” means a terminal failed slot. Blocked/unsubmitted slots and uncertain requests are listed separately. For P05/P10, “accepted” uses the current user-authorized **accept-all, unverified** policy: in the dated 56-call bulk snapshot, all **23,840 returned records** are retained, **109 invalid JSON responses** were repaired locally, and validation warnings no longer exclude records. Acceptance does not establish scientific correctness or supply absent text. Historical validation failures remain in the original ledgers; they are not additional current failures. Disabled/retired steps have zero requests, not evidence of successful completion.

**Persona recovery completed (2026-11-24):** The final cohort contains **2,033 unique proposals with 2,033 linked P05 outputs**. Recovery used **29 new model requests: 8 replacement generations and 21 Flash extractions**. All 21 new extractions contain component text and abstracts; the one output lacking both predates recovery. Original attempts are preserved, replacements retain their original persona/slot assignments, and the usual per-call `tables/proposals.json` and `tables/p05_records.json` include recovered records with provenance. The provider refusal remains excluded. Sources: [recovery status and per-call counts](../../data/NOVO-data/prepared/persona_batch_20261123_v2/generation_repair_20261124_v1/recovery_status.json), [final integrity/linkage verification](../../data/NOVO-data/prepared/persona_batch_20261123_v2/generation_repair_20261124_v1/final_verification.json), and [updated per-call table manifest](../../data/NOVO-data/prepared/persona_batch_20261123_v2/generation_repair_20261124_v1/published_tables.json).

**P01 JSON recovery (2026-11-23):** The historical 362 failures all received completed responses. Local syntax repair fixed all **333 invalid JSON responses**, preserving scientific string values, original responses and repair logs. **327** pass the existing full proposal checks and are now selected/exported; **6** have valid JSON but retain five memory-quote mismatches and one empty extra section. Together with the 29 originally non-JSON failures, **35** remain rejected by generation checks. At that recovery point, the accepted proposal pool was **2,049 independent + 132 sequential = 2,181 AI proposals**; the subsequent P03 recovery below increases the sequential count to 179. Newly recovered proposals appear in the normal per-call `tables/proposals.json` and `generated_proposals.md`. **All 327 completed Flash P05 on November 24**; saved human and existing AI extractions were reused, not rerun. The November 23 JSON repair itself made no API requests and did not restart sequential chains. [Recovery report](NOVO_proposal_json_recovery_20261123.md) and [machine status](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/proposal_json_recovery_20261123_v1/status.json).

**P03 JSON recovery and P05 completion (2026-11-24):** The original P03 yield of 132 reflected 47 JSON-related failures, 7 truncated responses and 1 uncertain connection outcome, with 1,886 dependent slots blocked and 11 still unsubmitted. Of the 47 JSON-related failures, **46 saved responses were repaired locally without changing scientific text**; one contained only a provider `malformed_tool_call` error with no output and was replaced by **one explicitly approved Carbon request using the same saved prompt and predecessor history**. P03 reached **179 accepted proposals** after recovery. The subsequent authorized continuation below resumes eligible descendants. Separately, **327/327 Flash P05 requests** for recovered independent proposals completed; two invalid-escape responses were repaired locally, and all 327 now contain abstracts and component text. The existing v3 measurement registries include these outputs and preserve all prior rows. The bulk accepted AI pool is now **2,049 independent + 179 sequential = 2,228**. **47 newly usable P03 proposals await P05** and were not added to the authorized 327-request batch. Sources: [P03 recovery outcome](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/p03_json_recovery_20261124_v1/final_status.json), [P05 completion and integrity checks](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/recovered_p01_p05_20261124_v1/final_verification.json), and [current 47-proposal P05 gap inventory](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/recovered_p01_p05_20261124_v1/current_p05_pending.json).

**P03 continuation launched (2026-11-24):** At the user’s request, **47 chains with complete accepted prefixes** resumed, covering **1,754 previously unattempted slots**, with four concurrent chains and one request at a time within each chain. Continuation ledgers reuse 132 accepted predecessors across these eligible calls without new API requests; the remaining accepted proposals belong to held or already complete calls. Original job IDs, scientific prompts, predecessor ordering and seeded sampling of at most 20 summaries are preserved. JSON response formatting and deterministic local syntax/format repair precede the original validation checks. Each new slot has one attempt; failures or uncertain outcomes stop that chain. Seven chains with truncated predecessors and one with an uncertain connection outcome remain held; one other chain was already complete. No new P05 work is included in this restart. New accepted outputs are exported to the usual per-call proposal tables when each chain stops or finishes, with current P05 gaps retained. [Frozen restart scope](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/p03_continuation_20261124_v1/launch_manifest.json) · [Current continuation status](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/p03_continuation_20261124_v1/status.json).

**P03 continuation failure inspection (2026-11-24):** Inspected 16 newly stopped chains. Two saved JSON responses were repaired locally without changing scientific text. Five responses exhausted the 32,768-token output allowance (24,645–32,765 reasoning tokens); their 2,785–7,537 input tokens were well below the model input limit. One response labelled “missing memory summary” was actually an unfinished proposal. These six confirmed failures received exactly one replacement request per slot, retaining the original prompt, predecessor history, model and medium-thinking settings: **three succeeded and three truncated again**. Together with the two local repairs, five chains were unblocked; the four-worker coordinator resumed. [Final verification](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/p03_continuation_20261124_v1/failure_inspection_20261124_v1/final_verification.json) records the six requests and confirms no uncertain replays or low-thinking requests. **Eight uncertain connection outcomes remain on hold by explicit user instruction; no replacement requests are authorized for those eight.** Original attempts and replacement provenance remain separate. After repeated output-limit failures, the user chose to **skip further retries**: no low-thinking recovery is authorized, and failed slots and their dependent suffixes remain incomplete. One additional in-flight request (call 5891799, slot 4) returned an uncertain HTTP 504 while the coordinator drained; it is also held, bringing the continuation’s uncertain outcomes to nine. Integrity checks passed for 551 selected outputs across all 47 continuation ledgers, including artifact hashes, memory schemas, accepted dependencies and exported slot uniqueness. This inspection is separate from the eight chains held before continuation. [Inspection summary](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/p03_continuation_20261124_v1/failure_inspection_20261124_v1/inspection_summary.json) · [Integrity checks](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/p03_continuation_20261124_v1/failure_inspection_20261124_v1/integrity_check.json) · [Replacement scope](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/p03_continuation_20261124_v1/failure_inspection_20261124_v1/replacement_manifest.json).

**P03 local JSON recovery (2026-11-25):** Recovered call **5844674, slot 65** (missing section-object closing brace) and call **5870139, slot 35** (stray null metadata entry inside the sections array). Both completed responses now pass the original proposal and memory validation; protected JSON string tokens are unchanged, and original response hashes were verified after publication. Accepted P03 records increased from 727 to **729**. No API requests were made and the coordinator was not restarted. Their 129 and 28 remaining slots are eligible for continuation. [Repair receipts and verification](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/p03_continuation_20261124_v1/json_recovery_20261125_v1/status.json).

For future proposal responses, `ai_models_interface.validate_response` invokes the offline `generation_json.repair_proposal_json` fallback on invalid JSON before considering an API retry. It escapes literal quotation marks/backslashes/control characters inside returned strings and repairs recognized container punctuation. Every correction is logged. An interrupted same-title duplicate prefix is preserved in the audit while its unique complete restarted document is parsed. Unknown/ambiguous syntax and other schema/transport failures remain explicit. This changes JSON handling, not scientific content, prompts, model assignments, or the P05/P10 accept-all policy.

Sources: [latest direct record census, 2026-11-23 11:47 CST](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/audits/20261123/pipeline_steps_current.json), [generation audit](NOVO_batch_extraction_audit_20261122.md), [current measurement counts](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/accept_all_20261122_v3/status.json), [56-call launch manifest](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/launch_manifest_q3.json), and [prepared call packets](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/call_packets.json). This is a dated saved snapshot, not a live counter; refresh it after subsequent runs or acceptance-policy changes.

Model names above describe current assignments, not a relabeling of historical outputs. `gpt-5.6-sol` and `claude-opus-5-5` are optional cross-model robustness choices, not additional primary-run models. P05's scientific abstract is distinct from the short generation-time memory summary used by P03.

## Data Used (Actual)

### Current selected archive

The previously discussed `included-round1` directory is no longer present. The current selected directory is `data/NOVO-data/included-research_projects_investigator/`. This plan treats it as the current working cohort; selection provenance must be frozen before analysis.

| Item | November 18 observation |
|---|---|
| Selected calls | 57 |
| Applicant proposals | 2,112; call sizes 10–194, median 26 |
| Proposal text and brief | Both nonblank for all 2,112 records |
| Median main-text length | Approximately 19,980 characters |
| Assessment reviewer groups | 6,721 proposal × reviewer groups |
| Assessment records/versions | 6,753; 32 groups have multiple versions, affecting four proposals |
| Reviewers per proposal | 2–8 groups, median 3; 45 proposals have >5 |
| Distinct assessor IDs | 132 across the selected archive |
| Recommendation records | 2,072 in the separate recommendation collections |
| Funding outcomes | 337 `True`, 1,775 `False`; verify analytic mapping from source status |
| Observed assessment scores | Values 1–6; numeric meaning/direction must be verified by call rubric |
| Grant years | 2019–2024, with three calls missing the recorded grant year |
| Missing applicant research summaries | 678 |
| Applicant CV and literature reference fields | Empty in all 2,112 records |
| Missing call fields | Purpose 3 calls; scope 4; eligibility 7; call description 52 |

These supersede the previous discussion's 2,169-proposal/9,832-flat-review snapshot. Existing audit JSON files can describe earlier preprocessing states; regenerate a manifest of the current snapshot instead of assuming their old totals remain current.

The selected folder contains mixed instrument labels despite its name: research projects, investigator grants, postdoctoral fellowships, and smaller numbers of innovation, education and conference records; 257 proposal records have a missing instrument type. Define scientific-task eligibility from the call and proposal content, not solely the directory name.

#### Results from the 56-call run — analyzed data

| Source | Accepted records | Measurement |
|---|---:|---|
| Human proposals | 2,084 | 2,084 P05; 2,083 abstracts |
| Independent AI proposals (P01) | 2,049 | 2,049 P05 abstracts and component records |
| Persona AI proposals (P02) | 2,006 | 2,006 P05; 2,005 with abstract and component text |
| Sequential AI proposals (P03) | 729 | 729 P05 abstracts and component records |
| Human reviews | 6,638 | 6,638 P10; 6,567 with appraisal text |
| Independent AI reviews (P08) | 6,630 | 6,630 P10 with appraisal text |
| Focus-diverse AI reviews (P13) | 6,634 | 6,634 P10 with appraisal text |

All 19,902 reviews target original human proposals. Across the 56 calls, P03 has 12 complete chains (355 proposals), 43 partial chains (374 proposals) and one call with no accepted P03. The pauses and held slots remain recorded separately from extraction completion.

### Existing review format

The current schema already separates activities and preserves versions:

```json
{
  "reviews": [
    {
      "reviewer_id": "stable-source-id",
      "reviewer_full_name": "source name",
      "assessments": [
        {
          "review_id": "stable-assessment-id",
          "activity_type": "Assessment",
          "activity_status": "source-status",
          "assessment_score": "source-string",
          "assessor_comment": "source-text"
        }
      ]
    }
  ],
  "recommendation": [
    {
      "reviewer_id": "stable-source-id",
      "recommendations": []
    }
  ]
}
```

Nested assessment records retain additional source metadata. A group is a reviewer, not another independent reviewer for each version. `mean_score` and `within_call_pct` were preserved by rebuilding; they are not certified assessment-only aggregates.

### Eligibility and version policy

1. Build separate `generation_eligible`, `review_text_eligible`, `score_eligible`, `persona_eligible`, `coverage_calibration_eligible` and `recognition_validation_eligible` flags with reasons. A proposal excluded from one endpoint is not automatically excluded everywhere.
2. Apply the frozen same-reviewer/proposal merge policy. With one admissible assessment, use it. With multiple versions, combine distinct comments and remove exact repeated segments across versions, counting the composite once in R_ci. Preserve raw versions, IDs, source-to-composite offsets and all scores. Do not infer chronology from IDs or status labels; the composite may span assessment stages and is not a verified final-round review. Keep an agreed score; conflicting scores are missing for score analysis. Retain included Historic assessments. Never average versions or count them as independent reviewers.
3. Recompute R_ci after version/stage and substantive-assessment eligibility. At least two eligible assessors are required for within-panel diversity; single-score records can still contribute to carefully labeled score analyses.
4. Exclude administrative decisions from scientific-review embeddings. Do not impose a text-length-only rule: a short specific criticism may be substantive. Annotate content suitability using an origin-independent rule fixed before AI comparisons.
5. Audit stage, conflicts of interest, missing context, attachments, and proposal version actually reviewed. Missing CVs and private preliminary evidence limit historical review comparability. Restrict primary review claims to information actually provided to both sides, or label information asymmetry explicitly.
6. Calls need sufficient verified scientific instructions, format and rubric for their intended experiment. Missing structured fields may be recovered from checked historical call material; missing rubric weights must not be invented. `guideline_length_chars` is not assumed to be a proposal word limit.
7. Do not invent missing hypotheses or treat legitimate descriptive projects as extraction failures. Instrument-specific applicability is distinct from absent information.

The current `select_novo_calls.py` excludes calls with identical comments across distinct assessors. That conditions human-panel selection on agreement, a quantity related to the outcome. Preserve its inventory as historical selection, but define confirmation eligibility without excluding genuine identical judgments. Either rebuild a broader eligible population from the parent archive under a content/provenance rule, or explicitly restrict inference to this selected cohort and report selection sensitivity. Changing the cohort requires a new manifest, not silent directory replacement.

Before splitting related annual calls, identify repeated applicants and near-duplicate/resubmitted proposal text across calls. Preserve these records in the archive, prevent resubmission leakage between development and confirmation where feasible, and add applicant/proposal-lineage sensitivity analyses; do not deduplicate genuine within-call scientific similarity out of the outcome.

Call the observational texts **applicant-submitted**, not proven unaided human writing, especially in later years. Current-model generation is retrospective: pre-deadline retrieval restrictions do not recreate historical model knowledge.

## Prepared Data Inventory

### Proposed normalized tables

All identifiers are namespaced by dataset; the call-year is metadata, not the sole identity key. Preserve source IDs and hashes without exposing outcome-linked IDs to generators.

| Artifact | Key columns and role |
|---|---|
| `call_manifest.parquet` | dataset, call_id, call_family_id, year, instrument, scope, deadline, verified format/rubric, score direction, eligibility, source hash, split |
| `proposal_manifest.parquet` | proposal_uid, call_id, source ID/version, language, scientific text references, source section IDs, eligibility and missingness |
| `assessment_versions.parquet` | proposal_uid, reviewer_uid, review_uid, type, status, version evidence, raw comment/score, source hash; every version retained |
| `selected_assessments.jsonl` | Single versions or merged records referenced by review panels; merged_from IDs, exact source/merged offsets, score conflicts; consumed by human_measurement_sources for P10 inputs |
| `assessment_selection.parquet` | One selected assessment or explicit unresolved reason per proposal × assessor for each declared stage policy |
| `review_panel_manifest.parquet` | proposal_uid, stage_policy_id, eligible reviewer IDs, R_ci_text, R_ci_score, matching choices |
| `outcomes.parquet` | Funding, amounts and institutional ranking; analysis-only inputs, unavailable to generation/extraction |
| `persona_cards.jsonl` | Sanitized model-visible expertise with dated publication evidence |
| `persona_assignments.parquet` | Administrative applicant/reviewer linkage, call IDs and schedules; never serialized wholesale into prompts |
| `generation_schedule.parquet` | call_id, exact model/version, condition, replicate/chain_id, slot_id/order, persona_id/focus_id, seed if supported, stage, expected counts |
| `generation_records.jsonl` | Raw responses, parsed complete proposals/reviews, prompt/input/history hashes, parent proposal IDs, request IDs, usage, timing, retries and status |
| `proposal_components.jsonl` | Multiple aims, component items, explicit missingness, source evidence and links |
| `component_verification.jsonl` | Unsupported items, missing aims, scientific alterations and resolution history |
| `review_claims.jsonl` | Source-grounded appraisals with component targets, stance and independent mapping validation |
| `embeddings/` and `embedding_manifest.json` | Whole/component/chunk vectors with encoder revision, pooling, chunking, token coverage and content hashes |
| `call_effects.parquet` | One declared call/model/condition/metric/component effect, uncertainty, sample sizes and validity flags |
| `proposal_panel_effects.parquet` | Review effects per target proposal; preserves call and reviewer clustering |
| `coverage_targets.parquet` | Held-out target, calibration split, peripherality, human/AI omission and matched reference size |
| `recognition_validation.parquet` | Expert reference issues, admissible opportunities, detected/missed/unsupported claims and adjudication |

Additional proposed artifacts, following the same NOVO roots:

| Artifact | Purpose |
|---|---|
| `idea_codebook.json`, `proposal_idea_incidence.parquet` | Expert-validated definitions, source passages, ambiguity and binary proposal/type membership |
| `idea_frequency_spectra.parquet` | D_g, F_g(k), source-exclusive/shared counts and matched-size denominators |
| `vendi_trace/` | Selected texts, representation metadata, vectors, kernels, eigenvalues and arithmetic |
| `generation_volume_curves.parquet` | m, chain/prefix or subsample ID, counts, Vendi, coverage, crossing and budget flags |
| `review_focus_assignments.parquet` | Target/panel, eligible lens catalog, assigned focus, seed/order and rubric version |
| `proposal_quality_ratings.parquet` | Blinded proposal ID, rater, dimension scores, uncertainty, evidence and sample weight |

Prepared codebooks/assignments/ratings go under `data/NOVO-data/prepared/{analysis_version}/`; derived counts, curves and Vendi traces go under `results-NOVO/{call_id}/{trial_id}/analyses/{analysis_version}/tables/` or `audits/` as appropriate. Raw generation histories remain with their run records.

### Storage and reproducibility

Proposed paths:

```text
configs/novo/analysis_v1.yaml
prompts/novo/v1/
src/NOVO/
notebooks-NOVO/
data/NOVO-data/prepared/{analysis_version}/
data/NOVO-data/generated/{run_id}/{call_id}/{condition}/{model_key}/
results-NOVO/{call_id}/{trial_id}/analyses/{analysis_version}/tables/
results-NOVO/{call_id}/{trial_id}/analyses/{analysis_version}/figures/
```

Resolve every configured path from `PROJECT_ROOT`, the repository root containing `notebooks-NOVO/`, `src/NOVO/`, and `results-NOVO/`, regardless of the notebook working directory. Centralize these roots in `configs/novo/analysis_v1.yaml`; validate them before any read/write. The three NOVO directories already exist, while the configuration and implementation files listed here remain proposed.

Use `src/NOVO/` as a package with an `__init__.py`; after adding `PROJECT_ROOT / "src"` to the import path, use explicit `NOVO.*` imports for NOVO modules. Avoid unqualified imports such as `from proposal_generation import ...`, which could load the existing NCEMS module. Place the NOVO prompt loader at `src/NOVO/prompt_templates.py` and load versioned prompt text from `PROJECT_ROOT / "prompts/novo/v1"`.

Prepared records, component/embedding caches and generated text remain under `data/NOVO-data/` as specified above. Save all NOVO analysis tables, figures, audit reports and analysis logs under `results-NOVO/{call_id}/{trial_id}/analyses/{analysis_version}/` (with `tables/`, `figures/`, `audits/`, and `logs/` subdirectories). Generation request logs remain with their generated records. Production builders must receive this output root explicitly. Check path resolution from both the repository root and `notebooks-NOVO/`, and reject writes to NCEMS result directories.

Keep raw selected/source files unchanged. No writes to existing NCEMS result directories. Pin source manifests rather than selecting the latest filename implicitly. A cache key must include input hashes, schema/prompt versions, encoder revision, pooling, chunking, text branch, call and component. Changing pooling or prompts must invalidate the appropriate cache.

### Scientific-component contract

The five primary content components are `research_question`, `hypothesis`, `methods`, `datasets`, and `contribution`. Additional context types are `system_scope`, `validation`, `preliminary_evidence`, `feasibility`, and `resources`. `whole` remains an analysis level; `linked_contribution` is a relationship endpoint, not simply another bag of words.

```json
{
  "schema_version": "novo_components_v1",
  "proposal_uid": "novo:call-id:proposal-id",
  "source_hash": "sha256",
  "aims": [{"aim_id": "a1", "source_section_ids": ["s1"]}],
  "components": {
    "research_question": {
      "status": "present",
      "items": [{
        "item_id": "q1",
        "aim_ids": ["a1"],
        "scientific_text": "Source-faithful statement of the question.",
        "knowledge_status": "proposed_work",
        "evidence": [{"section_id": "s1", "quote": "Exact source passage"}]
      }]
    },
    "hypothesis": {"status": "not_stated", "items": []},
    "methods": {"status": "not_stated", "items": []},
    "datasets": {"status": "not_stated", "items": []},
    "contribution": {"status": "not_stated", "items": []},
    "system_scope": {"status": "not_stated", "items": []},
    "validation": {"status": "not_stated", "items": []},
    "preliminary_evidence": {"status": "not_stated", "items": []},
    "feasibility": {"status": "not_stated", "items": []},
    "resources": {"status": "not_stated", "items": []}
  },
  "links": [],
  "unresolved": []
}
```

The example is a schema illustration, not extracted data. Status vocabulary: `present`, `not_stated`, `explicitly_absent`, `not_applicable`, `unresolved`. `not_applicable` needs an explicit source or a predeclared instrument-level rule; it is not a synonym for missing. Mixed cases retain items and unresolved flags. Item knowledge statuses distinguish background, preliminary result, proposed work, prediction and intended contribution. Links have `source_item_id`, `relation`, `target_item_id`, `aim_id`, and evidence; permitted relations include `tests`, `addresses`, `uses_data`, `validates`, and `supports_intended_contribution`.

Use immutable normalized source sections. Deterministically locate exact evidence quotes and add zero-based Unicode code-point start/end offsets, end exclusive, to the stored record. Do not trust model-generated offsets without checking them. Preserve the normalization-to-raw-source mapping. Null/missing items are never embedded as the phrase “Not specified.”

## Experiment Conditions

### Selected proposal and review generation models

The following model IDs are fixed for both NOVO proposal generation and NOVO review generation:

```python
GENERATION_MODELS = ["gemini-4-carbon"]  # primary; OpenAI/Opus only in a separately frozen robustness subset
```

Use the shared defaults in proposal/review notebooks. Primary Gemini schedules N_c independent proposals, N_c sequential proposals, and R_ci reviews per applicant target per review condition. Each proposal and its compact memory summary are produced in one request. The summary does not replace downstream P05 extraction. No expert-rating workflow or automatic robustness-model dispatch is scheduled.

Freeze supported decoding/reasoning settings during development and record the requested model ID, returned model identifier when available, settings, and generation date for every attempt. Validate access and request compatibility before confirmation; a failed or unavailable model must not silently fall back to another version. Extraction, rephrasing, verification, and embedding model choices remain separate measurement decisions; this selection applies to proposal and review generation.

### Core conditions and diversity interventions

| Task / condition | Input and execution | Interpretation |
|---|---|---|
| G-independent | Verified call packet; fresh request returning one complete proposal | Primary call-only generation at native call size |
| G-persona | Same procedure plus sanitized prior expertise; one profile per applicant slot, reused across models | Expertise-conditioned generation; prompt conditioning, not fine-tuning |
| G-sequential-different | N_c complete-proposal requests; each successor receives a uniform sample of at most 20 earlier source-linked summaries, presented in order | Secondary random-memory differentiation intervention; standard transport; no recency or similarity selection |
| R-independent | Same eligible applicant proposal and rubric; R_ci fresh review requests per model | Primary review comparison |
| R-persona | Same proposal and rubric plus matched reviewer expertise | Scientific-perspective intervention; historical-reviewer reconstruction only if evidence supports it |
| R-focus-diverse | R_ci independent requests with deliberately varied, call-applicable scientific evaluation priorities | Secondary diversity intervention; synthetic evaluation roles, distinct from biographical expertise personas |

Use exact fixed versions for all conditions within a model family; do not repeat the NCEMS baseline-version confound. Generation condition and review condition are separate axes: the AI-review experiment targets **original human applicant proposals only**. Generated P01/P02/P03 proposals are outside the review-generation scope; no G×R factorial of AI-proposal reviews is planned. Prospective RQ13 expert quality ratings are removed from the active study.

The core design uses one full-proposal generation request per slot, with no external drafting, expansion, critique, revision, candidate ranking or novelty-based selection. “One pass” describes the API workflow; it makes no claim about the provider’s internal reasoning. Technical retries follow the declared failure policy and are logged. No two-stage comparison or funding-oriented prompt bridge is scheduled. P03 adds previous complete outputs as context for the next complete proposal, without revising any previous proposal. Literature retrieval/revision agents remain outside the current study. A future NCEMS rerun can use the same one-pass protocol and selected models with the NCEMS call packet; preserve and label its historical results separately. Current NOVO inference concerns this declared generation protocol, not all possible uses of an LLM.

#### Results from the 56-call run — intervention effects (H6a, H10, H11)

Sequential and persona prompts increased proposal variety, and giving reviewers different evaluation priorities increased review variety. Each comparison uses the same calls, with equal-size proposal sets or matched human proposal targets and review slots. **1 means the same spread as independent AI**. For example, **1.699 means about 70% more spread**. Separate AI-versus-human comparisons below show how much of the human benchmark each intervention reaches.

| Intervention versus independent AI | Encoder | Spread multiplier (95% interval) | Calls | Adjusted *p* |
|---|---|---:|---:|---:|
| Sequential proposals | BioLinkBERT | 1.994 (1.849–2.116) | 49 | 0.000109 |
| Persona proposals | BioLinkBERT | 2.261 (2.113–2.448) | 56 | 0.000104 |
| Focus-diverse whole reviews | BioLinkBERT | 1.699 (1.674–1.722) | 56 | 0.000180 |
| Sequential proposals | SPECTER2 | 2.218 (2.005–2.426) | 49 | 0.000109 |
| Persona proposals | SPECTER2 | 2.546 (2.297–2.862) | 56 | 0.000104 |
| Focus-diverse whole reviews | SPECTER2 | 1.794 (1.749–1.860) | 56 | 0.000180 |

Effective richness also increased on these matched comparisons. Relative to independent AI, sequential proposals gained **9–17%**, persona proposals gained **17–33%**, and focus-diverse reviews gained **5–6%** across the two encoders. Each comparison had adjusted *p* < 0.001.

[Paired contrasts](../../results-NOVO/novo_56calls_20261130_v1/tables/condition_component_contrasts.csv) · [Intervention figure](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/04_intervention_effects.png)

### Lower-cost measurement and bulk execution

P05/P10 use `gemini-3.8-flash` with medium thinking, a 32,768-token output allowance, P05 v6 serialization clarification and unchanged P10 prompt. This is a measurement-model change, not a change to the proposal/review generation conditions. The same extractor/prompt/settings apply to human and all AI model/condition cells. Preserve source fidelity, secondary aims, unusual methods and explicit omissions; validate exact quotations, IDs, JSON and source relations. Passing these checks is not expert validation of scientific completeness. Inspect a small human/AI pilot before scaling; do not choose the extractor according to the compression effect it produces.

Google's current [pricing](https://aistudio.google.com/docs/pricing#gemini-3.8-flash) lists Flash standard input/output at $0.75/$3.75 per million tokens, and Batch at **$0.375/$1.875**, including thinking in output, through December 31, 2026. Batch prices become $0.75/$3.75 on January 1, 2027. Recheck before new runs; invoice totals may differ with caching, failures and usage. Gemini 3.1 Pro is $2/$12 for prompts up to 200k tokens and is not a cost reduction from Carbon's current promotional $2/$10. Flash is selected for lower cost subject to pilot checks, not assumed equivalent solely from its tier name. [Model capabilities](https://aistudio.google.com/docs/models/gemini-3.8-flash) include structured output, low/medium/high thinking and a 65,536-token output limit.

The [Batch API](https://aistudio.google.com/docs/batch-api) has a target turnaround of 24 hours and costs half the corresponding standard rate. It presently uses generateContent, so transport is explicitly frozen as `measurement_execution.mode=google_batch`, with JSON response MIME and the same scientific prompts/settings. One independent source record remains one model request; an API batch does not combine records into one prompt or create a scientific batch-generation condition. P10 waits for its target's accepted human P05 components. Independent P05/P10 requests are submitted in bounded groups (the current continuation uses at most 50 requests per batch, with a two-record stage pilot); a sequential proposal chain cannot submit dependent later steps before predecessors finish. Current Batch transport supports both independent generation and measurement in newly frozen configs; historical configs are unchanged. Sequential transport is standard.

`src/NOVO/gemini_batch.py` claims jobs in the existing SQLite store, saves an immutable batch intent and wire payload, records the returned provider batch name, and matches responses by stable attempt keys. Unknown creation outcomes stop for reconciliation; no automatic resubmission. Polling retrieves existing jobs and never generates replacements. Repeated imports are idempotent. Refusals are terminal; technical retries follow each frozen run: historical measurement budgets may allow two attempts; future generation defaults allow one. Missing, duplicate or unexpected response keys stop ingestion rather than matching by output order. Token reservations, original response usage, mode-specific cost and failed attempts remain auditable. Inline batches are bounded below 20MB; use smaller partitions rather than trimming text. There is no synchronous fallback. The ordinary live extraction CLI rejects configs frozen for batch execution.

Interactive notebooks load the future defaults and display explicit commands; they do not dispatch paid calls when executed. Bulk execution is independent of an open notebook. Google continues a submitted batch if the notebook/monitor closes; the local host must run later to poll, validate and analyze it. Use `scripts/novo/run_gemini_batch.py submit --run RUN_ID --max-jobs N --live`, then `poll --run RUN_ID --live`; use `status` for local counts. Freeze a new run using `NOVO measure --config CONFIG --stage extract-components --input RECORDS` (or `extract-review-claims`) before submission. Record/run inputs must be prepared and current config fields resolved. Do not use generic synchronous `resume` or expired-lease reconciliation on pending batch attempts. Inspect `batches/*/created.json` and poll its provider name.

For call 5816366, prepared data are in `data/NOVO-data/prepared/full_5816366_flash_batch_v2/`, accepted generated/derived text in `data/NOVO-data/generated/exports/full_5816366_flash_batch_v2/`, and metrics/figures/audits in `results-NOVO/5816366/full_nonpersona_v2/analyses/flash_v2/`. Run IDs are `novo_5816366_flash_batch_human_components_v2`, `novo_5816366_flash_batch_ai_components_v2`, and `novo_5816366_flash_batch_review_claims_v2`. The initial Flash low-effort pilot returned source-offset/quote errors on both AI records. Its measurements are archived and excluded. P05 v6 explicitly requires contiguous verbatim quotations and omits model-written offsets; deterministic code calculates offsets from unique matches. The new uniform medium-effort, two-human/two-AI batch pilot is submitted; bulk execution remains gated on its inspection. Medium thinking may consume more output tokens than low; the discounted Flash batch rate still applies. `scripts/novo/finish_5816366_gemini.py --p05-pilot-checked` uses a saved pilot gate, submits/polls remaining P05, pilots P10, continues accepted-protocol extraction, then runs local embeddings/analyses. Despite the legacy script name it reads the active Flash branch. P06 remains retired; P07 is unscheduled. No success/completion is inferred from submission.

### Current P03 random compact-memory design (v9; not yet live-validated)

Schedule N_c proposals. Produce each full proposal and its 150–250-word source-linked memory summary in the same request. For step k, use all earlier summaries if k−1≤20; otherwise uniformly sample 20 without replacement from the entire earlier prefix. Use the frozen base seed plus job identity to derive a repeatable per-step seed; retain selected IDs and hashes, and display selected summaries in chronological order. Do not force the latest proposal into memory or select by similarity, novelty or quality. Preserve every full proposal for P05 and analysis. Generation-memory summaries are not downstream measurement substitutes.

This condition tests differentiation from sampled, summarized earlier proposals. It does not guarantee distinctness from every earlier idea: omitted ideas may recur and must be retained. Failed steps still block successors. Full-history and capped-generation historical runs retain their original specifications. See [implementation details](NOVO_random_memory20_implementation.md).

**Observed failure correction:** Gemini sequential slot 7 in `novo_5816366_full_nonpersona_v2` had **12,375 input tokens** on each attempt. Both exhausted **32,768 reasoning-plus-output tokens**; recorded reasoning consumed **30,996** and **32,765** tokens, leaving approximately **1,772** and **3** visible output tokens. This was output/reasoning-budget exhaustion, not an input-context overflow. Compact history alone is not a demonstrated remedy. Lower reasoning effort or a larger supported output allowance are separate, explicitly logged settings to pilot; the former may reduce reasoning quality, the latter increases potential cost. Preserve the six accepted outputs and failed seventh slot. A resumed chain with changed history/settings must be labeled as a hybrid rescue branch, or restart a separately versioned chain for a clean condition comparison; neither has been dispatched. Do not pool such outputs into the unchanged full-history condition.

### Why three review conditions

| Review condition | Manipulation | Question answered |
|---|---|---|
| R-independent / P08 | No expertise profile or assigned evaluation focus | How diverse and accurate are ordinary independent AI appraisals? |
| R-persona / P09 | Distinct, evidence-grounded scientific expertise profiles; each reviewer assesses the whole proposal | Does background expertise change appraisal diversity and recognition? |
| R-focus-diverse / P13 | Distinct call-applicable evaluation priorities, such as novelty, feasibility or measurement validity | Does deliberately distributing attention reduce review compression while preserving valid judgments? |

These parallel proposal generation at the level of baseline, expertise conditioning and deliberate diversification. The third mechanism differs by task: proposal P03 uses cumulative-history differentiation, while review P13 assigns priorities without showing other reviews. Do not describe the third arms as the same intervention or treat the design as a matched mechanism factorial. There is no sequential “disagree with previous reviews” condition.

All three review conditions target the same eligible applicant proposal and supply exactly R_ci separate reviews per model. Hold the rubric, admissible dossier, length policy and supported decoding settings fixed. Keep profile/focus assignments fixed across models; profile availability may restrict R-persona, so condition contrasts use common eligible targets and report missingness. R-persona receives no assigned focus; R-focus-diverse receives no biographical persona. This keeps the interventions interpretable. Preserve H6's review-persona contrast and H11's focus-diversity contrast against R-independent; any persona-versus-focus comparison is separately labeled secondary. Evaluate substantive appraisal diversity and recognition quality in every condition.

### Sample counts and independence

For call c, freeze N_c from scientific-text eligibility before AI generation. Record membership and exclusion counts against the original call inventory: a selected subset is not necessarily the complete historical applicant population. Under each G condition and exact model, schedule N_c final proposal slots. Under each R condition, schedule R_ci reviews for each review-eligible applicant proposal i. A generation replicate is a fresh complete N_c-proposal set or a fresh complete collection of matched review panels; seed/subsample draws are not replicate calls.

For three models and K_G generation conditions, final proposal slots = `3 × K_G × sum_c N_c` per generation replicate. For K_R review conditions, review slots = `3 × K_R × sum_c sum_i R_ci` per review replicate. The design now specifies K_G = K_R = 3. If every current raw record qualified for every condition, that would imply 19,008 proposal slots and 60,489 review slots per replicate, using 2,112 proposals and 6,721 assessor groups. Actual counts must be computed from condition-specific eligibility, including persona availability and sequential context feasibility; these are workload illustrations, not executed counts or a power calculation. Every final proposal slot corresponds to one planned full-proposal generation request. Extraction, verification and technical retries add requests; no idea-generation or expansion requests are budgeted.

Start development on a small, prespecified set of call families. Measure cost and between-run variability there before fixing the number of confirmation replicates. Every replicate preserves the native N_c and R_ci matching. If resources require fewer calls, choose them by predeclared strata, not observed compression, and preserve within-call matching.

P03 requires enough input context for the complete cumulative proposal history plus the call/prompt and reserved output. Preflight all N_c steps. Do not silently truncate history, replace it with titles, summarize it, or reset the chain. If full-history generation is infeasible, exclude that call/model cell from this secondary contrast, report the feasibility selection, and retain its independent/persona results. A summarized-history variant would require its own protocol. No review-batch or all-component-checklist generation condition is scheduled.

Keep scientific duplicates and scientifically weak proposals, including failed differentiation in P03. Fixed technical retries repair transport or parsing failures, not low novelty or unfavorable scores. Retain failed slots and all attempts. If N_c usable texts are not obtained, flag the cell incomplete; report failure/yield and a declared matched-available sensitivity analysis rather than presenting it as the complete primary cell. Meaningful but invalid scientific outputs remain in the record and in validity/yield analyses.

### Persona requirements

For a call-level G-persona comparison, require N_c admissible profiles built from pre-deadline, author-disambiguated sources. Give the same profile multiset to each model. Do not claim a fully applicant-matched persona condition if profiles exist for only a subset. For incomplete calls, keep G-independent eligible and exclude the call from the primary matched-persona contrast, or preregister a separately named partial-profile experiment.

Store model-visible profile JSON separately from assignments. Fields: `persona_id`, `knowledge_cutoff`, domains, systems, methods, data experience, and publications with stable source ID, date, title, abstract and supported expertise. Publication titles are allowed; submitted proposal titles are not. Do not infer private resources, personalities, reviewer decisions or unpublished findings. No fixed requirement of five papers is imposed here; the evidence-selection and maximum-budget rule is frozen during development.

For R-persona, use distinct reviewer-expertise profiles where available and preserve reviewer reuse across proposals through a stable assignment table. Same profiles across models, no target-derived hints. If applicant-team profiles are used instead, label the condition synthetic scientific perspectives; it cannot answer whether AI reproduces the actual reviewers.

#### Results from the 56-call run — persona eligibility and lexical H6b

The bulk cohort has 2,007 persona-eligible slots out of 2,084 human proposals. The 77 other slots lack personas. One eligible slot had a provider refusal. Of the 2,006 measured P02 proposals, one lacks usable component text and an abstract.

Persona prompts broadened the meaning of the proposals, while the local vocabulary mix barely changed. In 50-word windows, the estimated share of distinct words rose by **0.04 percentage points** on average (95% interval −0.41 to +0.33 points, 56 calls, directional adjusted *p* = 0.388). The interval allows a small decrease or increase. [Per-call MATTR differences](../../results-NOVO/novo_56calls_20261130_v1/tables/lexical_persona_call_effects.csv)

## Completed Analyses and Results

The 56-call offline results are recorded in the dated subsections below and in the overview above. **Historical pilot context:** development-call diversity measurements also exist for call 5816366. The [interim full-call report](../../results-NOVO/5816366/full_nonpersona_v2/analyses/astra_interim/report.md) contains saved-output proposal/review facets, component and representation sensitivities, yield/missingness and the historical NCEMS comparison. That historical pilot is outside the combined 56-call study: its generation is terminal and Astra extraction was superseded by the Gemini-only branch after exhausted credit. The linked historical interim report retains its earlier snapshot. Core–edge scientific omission, literal idea counts, recognition accuracy and blinded quality endpoints still require validated external inputs. No NCEMS effect size is copied into a NOVO results cell.

### Implemented foundations and remaining work

| Capability | Current status | Required change |
|---|---|---|
| Assessment/recommendation separation | Implemented in `rebuild_novo_reviews.py`; current JSON uses grouped schema | Select admissible versions and recompute scores; preserve separation |
| Call inventory/selection | Implemented in `select_novo_calls.py` | Parameterize current selected root; remove agreement-based eligibility for confirmation or quantify selection limitation |
| Existing NCEMS extracted facts | Stored for 23 applicant and 207 AI proposals in earlier inspected CSVs and summary JSON | Re-extract against current source hashes into the richer schema; do not treat old summaries as complete evidence |
| Proposal embedding | BioLinkBERT-large, CLS pooling in current notebook/caches; 512-token truncation | Chunk complete text; explicit representation/version contract |
| Review embedding | Mean pooling, also bounded by tokenization | Chunk complete eligible reviews and component claims |
| Facet functions | Existing NCEMS metric library | Reuse metric math after contract tests; replace fixed counts, paths and inference orchestration |
| Core–edge builder | Single-corpus geometry, fixed n23 cache | Call-local calibrated human-reference comparison |
| Score/outcome analysis | NCEMS scoring and sample assumptions | Call-native scoring, selected assessments, within-call outcomes and clustered summaries |

The earlier v2 description of proposal embeddings as mean-pooled is incorrect for the inspected notebook and caches. Record the legacy as CLS; harmonized mean-pooled chunk embeddings constitute a new measurement version, not a reinterpretation of the old stored results.

#### Results from the 56-call run — implemented analysis foundations

The 56-call analysis combines the original 12-call results, the offline 44-call review analysis and the newly embedded proposal data. All **112 call × encoder branches** passed verification. For each encoder, **40,676** present primary proposal vectors and **532** missing primary proposal views were checked. Prepared inputs, analysis file hashes and the encoder-specific vector identities are recorded in the artifact manifests. [Verification](../../results-NOVO/novo_56calls_20261130_v1/verification.json)

### Proposed measurements

For whole proposals and each primary component, compute applicable spread, richness, evenness, geometric coverage and displacement. Dimensionality remains diagnostic. Domain/literature coverage needs an appropriate reference and is secondary; do not reuse the fixed NCEMS 12-region map for every NOVO call or for every component.

Primary component-set unit: **one representation per proposal per component**, built from all verified items for that component. Multiple aims are retained for linked matching but do not multiply a proposal's statistical weight. Component-specific diversity is conditional on having substantive content; also report absence/applicability rates across the full matched cohort.

For component j, match size within each call/model/condition using `n_cj = min(number of applicant representations present, number of AI representations present)`, sampling without replacement as needed. Report both original presence counts and matched n_cj. This measurement subsetting does not change the N_c generation target. Do not silently impute absent hypotheses or treat universal absence as complete semantic compression. Compare component effects on a common-support set as a sensitivity analysis to presence-based selection.

Metric support gates: pairwise spread and Vendi need at least two substantive representations; a k=3 neighborhood needs at least four; geometric nulls and evenness require additional stability checks. Freeze metric-specific minimum support and stability rules in development. Insufficient cells are reported, not filled with zeros.

#### Results from the 56-call run — proposal spread and richness (RQ1/H1)

**Semantic spread** asks how far apart proposals typically are in meaning. **Effective richness** (Vendi) asks how many distinct outputs the set behaves like after accounting for similarity. A score of **33% of human spread** means the typical semantic distance between AI proposals is about one-third of the human benchmark. A score of **79% of human effective richness** means the AI set has about four-fifths of the similarity-adjusted variety on this measure. A count of distinct scientific ideas requires separate coding.

Each value is a **percentage of the matched human result**. The two encoders independently represent the texts for the similarity calculation. We use equal-size sets of available abstracts within calls and give each call equal weight. The persona comparison uses the corresponding human proposal subset, and sequential results reflect the observed chain prefixes. Parentheses give 95% program-family bootstrap intervals. Every comparison in this table had adjusted *p* < 0.001.

| AI proposal condition | BioLinkBERT spread | BioLinkBERT effective richness | SPECTER2 spread | SPECTER2 effective richness | Calls / matched proposals per group |
|---|---:|---:|---:|---:|---:|
| Independent | 33.3% (30.0–36.9%) | 78.9% (77.6–80.1%) | 29.1% (25.2–32.4%) | 64.9% (62.2–67.6%) | 56 / 2,048 |
| Sequential | 65.6% (59.5–72.4%) | 91.3% (89.4–93.3%) | 62.8% (57.3–68.9%) | 84.7% (80.7–88.4%) | 49 / 723 |
| Persona | 75.4% (70.7–80.4%) | 92.3% (91.1–93.6%) | 74.1% (69.2–78.5%) | 86.6% (84.5–88.2%) | 56 / 2,004 |

**How widespread was the gap?** With BioLinkBERT, independent and persona proposal spread was below the human benchmark in **56 of 56 calls** each. Sequential spread was below it in **48 of 49**. The independent review gap also appeared in **56 of 56**. The consistency plot shows all contributing calls together.

**Does the sequential result hold for completed chains?** Yes. In the 12 calls with all P03 slots filled (355 matched proposals per group), spread was **59% of human spread with BioLinkBERT** and **56% with SPECTER2**, compared with **66% and 63%** across all 49 supported calls. The 12-call check uses a different subset and different available output counts, so the gap between the two estimates alone does not establish an effect of completing a chain.

| Encoder | Complete-chain spread (95% interval) | Complete-chain effective richness (95% interval) |
|---|---:|---:|
| BioLinkBERT | 58.9% (51.9–68.5%) | 86.7% (84.7–90.4%) |
| SPECTER2 | 55.7% (49.9–64.0%) | 76.5% (73.4–81.7%) |

[Overall diversity figure](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/01_overall_diversity.png) · [Consistency across calls](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/02_call_consistency.png) · [Sequential support sensitivity](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/11_sequential_support.png) · [All call effects and support](../../results-NOVO/novo_56calls_20261130_v1/tables/call_effects.csv)

#### Results from the 56-call run — components and supplementary properties (RQ2/H2)

The **left panels of the component figure** ask how varied the questions, hypotheses, methods, datasets and contributions are across proposals in the same call. Each component is compared with its own human benchmark. For example, independent AI methods had **32% of human methods spread**, while contributions had **58% of human contribution spread** with BioLinkBERT. The lower percentage for methods signals a larger gap from the corresponding human baseline.

| AI proposal condition | Question | Hypothesis | Methods | Datasets | Contribution | Calls per component |
|---|---:|---:|---:|---:|---:|---:|
| Independent | 39.5% | 38.5% | 31.6% | 46.6% | 57.7% | 56 |
| Sequential | 66.5% | 58.0% | 48.4% | 69.4% | 84.6% | 49 |
| Persona | 72.2% | 68.9% | 63.4% | 80.0% | 80.7% | 56 |

These BioLinkBERT percentages use proposals with substantive text for the relevant component. Calls receive equal weight so large competitions do not dominate, and each figure cell also gives the number of matched proposals per group. For a formal comparison, we used the same proposals across all five components. The overall test found that compression varied by component for all six encoder-by-condition combinations (adjusted *p* ≤ 0.002). Presence is a separate measure. For example, hypotheses appeared in about **80% of human proposals** and **98–100% of AI proposals** in the available samples, even though AI hypothesis texts showed less spread.

[Component heatmap](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/03_component_diversity.png) · [Presence and review attention](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/06_component_presence_attention.png)

#### Results from the 56-call run — proposal evenness and neighborhood coverage

**Evenness asks whether outputs bunch up into pockets of very similar proposals.** All three AI conditions had more clustering than human proposals under both encoders (adjusted *p* ≤ 0.020). For independent proposals in 56 calls, the AI-minus-human excess clustering statistic was **+1.15** with BioLinkBERT (95% interval +0.74 to +2.00, adjusted *p* = 0.015) and **+2.16** with SPECTER2 (+1.32 to +3.88, adjusted *p* = 0.020). These are units of the Ripley excess statistic. The figure reverses the sign so further right consistently means greater evenness.

**Neighborhood coverage asks how often a human proposal has a close neighbor in an equally sized AI set.** The human benchmark checks how often human proposals have a close neighbor among the other human proposals. Each row averages eligible calls. A gap of **−64.0 percentage points** means roughly 64 fewer covered proposals per 100 on that scale, as when coverage drops from 86.8% to 22.8%.

| AI proposal condition | BioLinkBERT, human benchmark → AI reach | SPECTER2, human benchmark → AI reach | What the result means |
|---|---|---|---|
| Independent (56 calls) | 84.5% → 22.9% (**−61.5 points**) | 88.5% → 54.2% (**−34.3 points**) | Both encoders show less AI reach. Both adjusted *p* < 0.001. |
| Sequential (35 calls) | 86.8% → 22.8% (**−64.0 points**) | 89.7% → 87.0% (**−2.8 points**) | BioLinkBERT shows a large shortfall (adjusted *p* < 0.001). SPECTER2 estimates about three fewer covered proposals per 100, with plausible effects from 8.4 fewer to 2.4 more (adjusted *p* = 0.456). |
| Persona (56 calls) | 84.3% → 58.0% (**−26.3 points**) | 88.8% → 97.9% (**+9.1 points**) | AI covers less than the human benchmark with BioLinkBERT and more with SPECTER2. Both adjusted *p* < 0.001. Even the direction depends on how similarity is measured. |

[Proposal evenness and reach figure](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/08_properties_proposals.png) · [Estimates and intervals](../../results-NOVO/novo_56calls_20261130_v1/tables/summary.csv)

### Collaborator feedback: gaps addressed by the revised design

| Feedback | What the prior draft covered | Added requirement |
|---|---|---|
| Literal counts and repeats of ideas | Embedding richness and component matching, not an adjudicated idea census | Idea codebook, source-linked incidence, repetition spectra and source-exclusive counts |
| Explain Vendi concretely | Metric named without a worked trace | Toy calculation below plus an auditable real-proposal text-to-matrix example |
| How many generated proposals recover human breadth? | Equal-size comparisons only | Separate volume experiment with accumulation, effective-richness and target-coverage curves |
| Are AI proposals good? | AI reviewed applicant proposals; no comparable human/AI proposal quality panel | Blinded contemporary expert ratings of both origins on a matched validation subset |
| Are human edges highly scored? | Peripherality and omission, but no independent quality endpoint | Edge–quality association using new ratings, with archival scores as a separate analysis |
| Strongest plausible reviewer prompting | Expertise profiles and an all-component checklist | R-focus-diverse: deliberately varied scientific evaluation priorities at the same R_ci |

This table records the historical requested additions. Their executed or unavailable status for the 56-call run is stated in the result subsections; prospective P14 quality assessment was subsequently removed from scope. Fig. 3's unmatched points are not a literal idea census: a projection cannot establish equivalence or uniqueness. The v2 reconciliation register already cautions against turning spread or a Vendi ratio into a literal percentage fewer ideas, and records no detected historical funding/ranking difference for missed proposals. The new analyses must not presuppose a positive quality result.

### Literal idea counts and repetition spectra

Define the coding unit before seeing source labels: a substantive linked contribution consisting of question/objective, relevant scope/system, approach/evidence, and intended contribution. The same topic alone does not imply the same idea. Freeze an expert-developed equivalence codebook on development calls. For whole-proposal redundancy, separately code equivalence of the central contribution; for multi-aim proposals, retain all distinct linked contributions and their links. Do not mix the two units in one count.

Build a joint, source-blinded codebook within each call over applicant and AI proposals. Experts validate proposed matches and unmatched/rare items using source passages; audit missed matches as well as false matches. Do not create idea types from single-link connected components whose endpoints may be scientifically different. Keep unresolved cases and report conservative/liberal coding sensitivity. No fixed embedding threshold or LLM label is a verified idea count by itself.

Store binary incidence A_ij: proposal i contains idea type j. Count a repeated idea once within a proposal. For source/model/condition g, let f_gj = sum_i A_ij, D_g = number of j with f_gj > 0, and F_g(k) = number of idea types with f_gj = k. Report D_g, F_g(1), F_g(2), F_g(3), ... and shared/exclusive types: applicant-only means f_Hj > 0 and f_Aj = 0 in this sampled comparison, not novel to science. Use the phrase “present in k proposals,” not k independent people, unless authorship independence is established. Multiple ideas per proposal allow D_g to exceed proposal count.

For NCEMS, report actual counts for each model's 23 proposals against the 23 applicants when those sets are complete. A 69-proposal union across three models is a separate, larger mixed-model portfolio; label it and also show matched-size 23-proposal subsamples under a frozen model-mixture rule. Never attribute a union advantage to a single model or compare 69 versus 23 as if sample sizes were equal. NOVO uses each call's N_c. Apply whole and component-level coding consistently, retaining human-adjudicated examples of agreement, difference and ambiguity.

#### Results from the 56-call run — literal idea census (RQ12)

The Vendi result describes how much variety the set contains after accounting for similarity. To answer how many unique ideas were proposed, how many appeared in two or three proposals, and how many belonged exclusively to humans or AI, we would need to label each scientific idea and record which proposals contain it. The 56-call analysis has no such checked proposal-by-idea table. P05 source-linked components give a starting point for that work.

#### Post-hoc proposal-concept and component-profile inventory — December 1, 2026

This analysis applies the NCEMS grouping rule to the saved NOVO proposal embeddings. Each complete P05 abstract represents one proposal. Each question, hypothesis, methods, datasets or contribution view represents the full profile of that component in one proposal. Complete linkage groups profiles only when every pair in the group exceeds the chosen cosine similarity cutoff. We sweep 119 cutoffs from 0.70 to 0.995 and use 0.90, 0.925, 0.95 and 0.975 for the detailed inventories. These groups depend on the encoder, cutoff and set of proposals being clustered. Treat them as groups of similar texts.

The main comparison fits groups within calls, matches proposal counts across conditions and gives each call equal weight. The four-way comparison uses **49 calls and 702 matched whole abstracts per source**, with persona-linked human proposals. Separate two-source checks retain all 56 calls for independent and persona AI and the 12 complete chains for a sequential sensitivity. The pooled analysis fits one grouping across all 56 calls, then counts groups in the **same matched panels**. The separately reported full-pool counts use all observed outputs.

| Encoder and result at the illustrative 0.95 cutoff | Human | Independent | Sequential | Persona |
|---|---:|---:|---:|---:|
| BioLinkBERT, within-call groups per 100 matched proposals | 77.6 | 23.9 | 52.4 | 64.3 |
| SPECTER2, within-call groups per 100 matched proposals | 98.9 | 32.6 | 86.6 | 92.8 |
| BioLinkBERT, groups in pooled matched panels of 702 | 340.2 | 43.0 | 116.5 | 226.7 |
| SPECTER2, groups in pooled matched panels of 702 | 622.8 | 86.9 | 276.6 | 502.0 |

Independent AI occupied fewer groups than humans at 77 of 119 within-call cutoffs with BioLinkBERT and 90 with SPECTER2, and tied at the remaining cutoffs. At 0.95, independent AI had the largest component shortfall for **methods** under both encoders. With BioLinkBERT, about **97% of independent AI proposals** were in a group with at least one other proposal of the same source within a call, compared with **56% of human proposals**. SPECTER2 gives **94% versus 6%**. These recurrence percentages weight proposals equally across the matched calls, while the within-call rows of the table weight calls equally. In the pooled archive, **643 of 715** joint BioLinkBERT groups and **1,071 of 2,637** joint SPECTER2 groups contained proposals from at least two different calls. Different scientific calls can therefore contribute to the same group, and the frequency depends on the encoder.

The accumulation figure compares groups at equal proposal counts and shows the number of eligible calls at each count. Sequential curves preserve observed generation slot order within calls. The analysis is descriptive and ran locally without model requests or new embeddings.

[Executed inventory notebook](../../notebooks-NOVO/08_proposal_concept_inventory.ipynb) · [Findings and figure gallery](../../results-NOVO/novo_56calls_20261130_v1/concept_inventory_20261201/findings.md) · [Pooled group membership](../../results-NOVO/novo_56calls_20261130_v1/concept_inventory_20261201/pooled_membership.csv)

### Worked richness example and auditable calculation

Vendi is a property of a set, not a quality or uniqueness score assigned to one proposal. With unit-normalized embedding rows X, the current helper `src/diversity_facets.py::vendi_scores` uses K = XX^T, normalizes by n, obtains eigenvalues lambda, and computes `VS_1 = exp(-sum(lambda * log(lambda)))`, taking 0 log 0 as zero. This is effective richness under a declared similarity representation, not a thresholded count. See [Friedman & Dieng (2023), The Vendi Score](https://arxiv.org/abs/2210.02410).

**Author-constructed illustration, not observed proposal embeddings:** proposals A and B express the same contribution; C and D express two other mutually distinct contributions. Give them idealized vectors A=B=(1,0,0), C=(0,1,0), D=(0,0,1). The similarity matrix and normalized eigenvalues are:

```text
K = [[1, 1, 0, 0],
     [1, 1, 0, 0],
     [0, 0, 1, 0],
     [0, 0, 0, 1]]
lambda(K/4) = [0.50, 0.25, 0.25, 0]
VS_1 = exp(-(0.50 ln 0.50 + 0.25 ln 0.25 + 0.25 ln 0.25))
     = 2.8284
```

There are four proposals, three literal coded idea types, and 2.83 effective types because one type is repeated. Four identical vectors yield 1; four mutually orthogonal vectors yield 4. Actual similarities are graded, not these idealized zeros and ones. Adding repetitive proposals can reduce effective richness by increasing imbalance; Vendi is not necessarily monotone with sample size.

Produce a real, source-linked audit example for a prespecified small set once extraction is validated: proposal passage → extracted contribution/component → verified neutral text → exact tokenizer/chunks and encoder revision → pooled normalized vector → pairwise similarities → full eigenvalue spectrum → entropy → Vendi. Save the matrices and settings with the figure/table, compare original and neutral text, and include a scientifically close pair and a contrasting pair. Check symmetry, unit diagonal, trace and positive semidefiniteness; permit only numerical-tolerance eigenvalue clipping. Report alternative-encoder/kernel sensitivity. The real example is required for manuscript delivery; the toy arithmetic does not validate embedding semantics.

#### Results from the 56-call run — observed richness and audit-trace status

The observed score uses P05 abstracts for whole proposals and P10 appraisal text for reviews. For example, a review richness ratio of 83% means the independent AI panel behaves like a set with about 83% of the human panel's similarity-adjusted variety. It can still have the same number of reviews. The calculation above uses toy inputs. A manuscript example tracing real passages through to the score remains outstanding. [Overall diversity figure](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/01_overall_diversity.png)

### Generation-volume and human-target curves

Keep first-N_c equal-size results as the primary experiment. On a prespecified subset of development/confirmation call families, extend separate generation streams to a fixed budget beyond N_c. A starting grid for budgeting is N_c, 2N_c and 4N_c, frozen after cost/context preflight and before confirmation effects. This is a labeled secondary volume experiment, not a change to native-size matching or permission to stop upon a favorable crossing. Freeze included conditions and any persona-profile reuse policy before extending persona streams; default volume contrasts are P01 and P03 per model.

At each m report: (a) adjudicated observed idea count D_A(m); (b) Vendi at m; (c) coverage of held-out applicant idea targets under the established calibration scheme; (d) yield and cumulative tokens/cost. Show the applicant D_H(N_c) and Vendi_H(N_c) as separate targets, with human accumulation curves only up to N_c. Matching a number of types does not mean recovering the same human ideas or their quality.

Use repeated without-replacement subsamples/orderings for independent pools and actual chronological prefixes for sequential chains; shuffle-based rarefaction of a P03 final pool is descriptive only and cannot stand in for its deployment trajectory. Report independent-chain variability and call-family uncertainty without treating subsamples as extra calls. Freeze the idea codebook/version before plotting so that cluster merging does not create spurious gains/losses; audit this codebook as new outputs are assigned.

Define the observed crossing m* separately for literal count and Vendi. Report the first measured checkpoint meeting its human target, and whether later checkpoints remain above it; do not force Vendi to be monotone. If the target is not reached, report “not reached by B_c proposals,” not an extrapolated answer or proof of impossibility. Include target uncertainty and between-chain variability. Coverage gets its own prespecified target and may remain incomplete even after richness crosses. Keep mixed-model portfolios secondary and explicitly budgeted.

#### Results from the 56-call run — observed-volume curves (RQ12)

The curves show how effective richness builds up as proposals are added. Sequential curves follow generation order. Human, independent AI and persona curves repeatedly sample from the available outputs. A curve requires at least two abstracts, and a crossing occurs at any measured checkpoint that reaches the full human set's richness in the same call.

The revised average curve uses the **same 49 calls** for all conditions and gives each call equal weight. It starts at two proposals and ends at all available outputs for each condition. The percentages below compare the final observed richness with the full human set in the same call, then average those percentages.

| Encoder | Independent | Sequential | Persona |
|---|---:|---:|---:|
| BioLinkBERT | 79% | 83% | 92% |
| SPECTER2 | 65% | 72% | 86% |

Persona proposals came closest to full human richness on average under both encoders. The x-axis shows progress through available outputs, so conditions can have different numbers of proposals at the same point on the curve. At the observed budgets, **no AI condition reached the full human benchmark in any eligible call**.

| Encoder | AI proposal condition | Calls reaching full-human Vendi / calls with a curve |
|---|---|---|
| BioLinkBERT | Independent | 0 / 56 |
| BioLinkBERT | Sequential | 0 / 49 |
| BioLinkBERT | Persona | 0 / 56 |
| SPECTER2 | Independent | 0 / 56 |
| SPECTER2 | Sequential | 0 / 49 |
| SPECTER2 | Persona | 0 / 56 |

These results use one run or chain per condition per call and describe the proposal volumes observed in this study. [Average volume figure](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/07_volume_average.png) · [Average curve checkpoints](../../results-NOVO/novo_56calls_20261130_v1/tables/average_volume_checkpoints.csv) · [Per-call crossings](../../results-NOVO/novo_56calls_20261130_v1/tables/volume_crossings.csv)

### Proposal quality: removed from active scope

No new expert ratings or P14 workflow will be run. The prospective human–AI quality comparison and quality-filtered idea diversity are removed. Historical human scores may support within-call observational edge/peripherality associations on valid scales; AI proposals have no comparable independently observed quality outcome. P10 does not establish scientific correctness. See [current scope decision](NOVO_balanced_pool_and_batch.md).

#### Results from the 56-call run — quality scope (RQ13)

Prospective P14 remains outside active scope. Diversity effects describe the semantic representations of proposals and appraisals. Proposal quality requires independent ratings under a separately specified design.

### Review attention, diversity and recognition

For every component, distinguish:

1. **Attention:** fraction of reviews/panels with an explicit appraisal of that component; absence is an outcome here.
2. **Appraisal diversity:** semantic spread/richness of substantive appraisals conditional on enough panel members addressing it; match contributing-review counts and disclose them.
3. **Stance:** strengths, weaknesses, neutral descriptions or mixed judgments; preserve severity and uncertainty without inventing numeric scales.
4. **Recognition:** detection of independently validated scientific strengths/weaknesses, false positives and omissions.

Generate reviews before component annotation. Apply the same downstream component extraction and recognition analysis to all three review conditions. No all-component checklist is added to R-independent or R-persona; component-level analysis does not require a component-guided generation condition.

A valid reference for RQ7 requires expert assessment of the proposal independent of the AI/human reviews where feasible, supplemented by blinded adjudication of proposed issues from both sources. This avoids treating historical human critiques as the complete truth. Define an opportunity set, issue equivalence, acceptable partial matches and adjudication rules before confirmation. Audit precision/recall by origin, component and rarity. Include short comments and apparent misses in validation, not only easy semantic matches.

#### Results from the 56-call run — review diversity, attention and stance (RQ4–RQ7, H11)

**When they review the same proposal, independent AI reviewers produce more similar appraisals than human reviewers.** Their whole-review spread was about one-quarter of human spread. Focus-diverse reviews were more varied, retaining **43–47%** of human spread. The comparison matches the number of reviews within each human proposal, then averages proposal comparisons within each call and gives every eligible call equal weight. Results are percentages of the human benchmark, with 95% program-family bootstrap intervals. All eight comparisons had adjusted *p* < 0.001.

| AI review condition | BioLinkBERT spread | BioLinkBERT effective richness | SPECTER2 spread | SPECTER2 effective richness | Calls / human proposal targets |
|---|---:|---:|---:|---:|---:|
| Independent | 25.5% (24.3–26.8%) | 82.8% (80.8–83.9%) | 26.2% (25.4–27.3%) | 84.3% (82.3–85.5%) | 56 / 2,074 |
| Focus-diverse | 43.3% (41.4–45.9%) | 87.1% (85.5–88.1%) | 47.1% (44.6–50.5%) | 89.0% (87.3–90.2%) | 56 / 2,075 |

**Where the review gap is largest.** The right panels of the component figure use P10 appraisals labeled by component. To measure methods spread, for example, we compare the methods appraisals from reviewers of the same proposal. Two reviewers who raise different design concerns contribute more spread than reviewers raising similar concerns. Independent AI methods appraisals had the lowest estimated spread relative to humans under both encoders, **25.4% with BioLinkBERT and 32.0% with SPECTER2**, in **56 calls and 737 proposal targets**. Comparisons on shared reviews and targets support a larger gap for methods than for questions or datasets under both encoders (all adjusted *p* < 0.05). The difference from hypotheses and contributions was supported with BioLinkBERT and less clear with SPECTER2.

**Praise and criticism (H5).** Independent AI praise retained less of the spread in human praise than AI criticism retained of the spread in human criticism. This goes against the study's prediction of stronger compression in criticisms. Focus-diverse panels showed the reverse pattern. On the figure's left, **1** means AI matches human spread for that type of appraisal. On the right, **0** means the two types retain the same share of their corresponding human spread. The table expresses the paired difference on the right as a percentage change. For example, **+18.2%** means independent AI criticisms retained 18.2% more of their human spread benchmark than AI praise retained of its human benchmark, using the same reviews and targets.

| Encoder | AI review condition | Change in share of human spread, criticism relative to praise (95% interval) | Calls / paired targets | Adjusted *p* |
|---|---|---:|---:|---:|
| BioLinkBERT | Independent | +18.2% (+8.8% to +28.5%) | 56 / 1,098 | 0.001920 |
| BioLinkBERT | Focus-diverse | −21.3% (−25.7% to −17.6%) | 56 / 1,099 | 0.001200 |
| SPECTER2 | Independent | +17.2% (+11.1% to +26.6%) | 56 / 1,098 | 0.004800 |
| SPECTER2 | Focus-diverse | −10.3% (−14.3% to −5.4%) | 56 / 1,099 | 0.001200 |

Looking at praise alone, focus-diverse panels had **2.147 times** the spread of independent AI with BioLinkBERT (95% interval 2.078–2.216) and **2.068 times** with SPECTER2 (2.004–2.208), across 56 calls and 1,765 paired targets, both adjusted *p* < 0.001. The intervention table above reports the corresponding whole-review comparison.

**How often reviewers discuss each component.** P10 tagged a methods appraisal in **37.4% of human reviews** and **about 59% of AI reviews** in either condition. AI reviewers mention methods more often and their methods appraisals are more similar to one another. The table reports the share of reviews with each tag, averaged within proposal targets and then equally across calls. A review can address several components.

| Review source | Question | Hypothesis | Methods | Datasets | Contribution |
|---|---|---|---|---|---|
| Human | 20.4% | 12.5% | 37.4% | 10.1% | 35.1% |
| Independent AI | 26.3% | 21.6% | 58.6% | 36.0% | 39.2% |
| Focus-diverse AI | 17.6% | 18.1% | 58.9% | 36.6% | 32.1% |

Appraisal accuracy and whether a concern corresponds to an independently verified scientific issue remain unmeasured. [Component figure](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/03_component_diversity.png) · [Review stance figure](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/05_review_stance.png) · [Attention figure](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/06_component_presence_attention.png) · [Attention tables](../../results-NOVO/novo_56calls_20261130_v1/tables/review_attention_call_means.csv)

#### Results from the 56-call run — review evenness and neighborhood coverage

**Evenness.** Human reviews were less clustered than either AI review condition when reviewing the same proposal, under both encoders (56 calls, all adjusted *p* < 0.001). The independent AI-minus-human extra clustering was **+0.129** with BioLinkBERT (95% interval +0.110 to +0.166) and **+0.111** with SPECTER2 (+0.093 to +0.144), in units of the Ripley excess statistic.

**Neighborhood coverage.** Only **5 calls, 81 proposal targets and 4 program families** had enough reviews per proposal for this comparison. In those panels, AI found close neighbors for a smaller share of human reviews under both encoders.

| AI review condition | BioLinkBERT, human benchmark → AI reach | SPECTER2, human benchmark → AI reach |
|---|---|---|
| Independent | 88.2% → 56.5% (**−31.7 points**) | 92.6% → 54.5% (**−38.1 points**) |
| Focus-diverse | 88.2% → 50.7% (**−37.5 points**) | 92.6% → 52.4% (**−40.2 points**) |

All four bootstrap-adjusted *p*-values were < 0.001. An exact check that flips the sign of each of the four family effects gave *p* = 0.125 for each comparison. The coverage shortfall describes these panels, and the small number of families makes the broader result uncertain. [Review evenness and reach figure](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/08_properties_reviews.png) · [Estimates and intervals](../../results-NOVO/novo_56calls_20261130_v1/tables/summary.csv)

#### Pooled review sensitivity across proposals within calls — December 1, 2026

This comparison asks how diverse the **full pool of reviews in a call** is. Within each of the 56 calls, we matched the number of human and AI reviews per proposal before pooling them, so the two sources cover the same mix of proposals in each comparison. Spread and effective richness are shares of the human measure. Reach compares the share of human reviews with a close neighbor under the human benchmark and the AI pool.

| AI review condition | Matched reviews per group / proposal targets | Spread, BioLinkBERT / SPECTER2 | Effective richness, BioLinkBERT / SPECTER2 | Reach gap, BioLinkBERT / SPECTER2 |
|---|---:|---:|---:|---:|
| Independent | 6,559 / 2,083 | 64% / 101% | 81% / 97% | −65.9 / −40.9 points |
| Focus-diverse | 6,564 / 2,084 | 70% / 104% | 85% / 101% | −70.0 / −44.9 points |

The BioLinkBERT spread and richness differences and all four reach gaps had adjusted *p* < 0.001. SPECTER2 estimated spread and richness near human parity, with no statistically significant difference (adjusted *p* = 0.30–0.88). For example, the human benchmark covered **83.3%** of the review pool with SPECTER2, and independent AI covered **42.4%**, about **41 fewer reviews per 100**. AI reviewers tend to raise more similar points about the same proposal, while reviewing different proposals adds variation to both pools. A pool can spread out over a similar overall range and still leave more of the human review neighborhoods uncovered.

[Pooled review estimates and intervals](../../results-NOVO/novo_56calls_20261130_v1/pooled_review_sensitivity.json) · [Pooled review figure](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/12_pooled_reviews.png)

### Core–edge calibration

Preserve full-size N_c comparisons for primary diversity. The calibrated omission analysis is a different endpoint and requires disjoint human sets within a call:

- C: human calibration proposals define peripherality.
- H: human reference proposals supply a finite-sample comparison pool.
- T: held-out target proposals, absent from C and H.
- A: AI subset of size |H|, drawn from the generated N_c pool.

Compare the same T against A and H. Define peripherality using distances to C, not to H and not to AI. Matching thresholds are learned/validated on development calls, independently of confirmation effects. A linked idea is covered only if a single candidate preserves its defining relationships; question in candidate A plus method in candidate B is component availability, not linked recovery.

For target i, `excess_omission_i = AI_miss_i − human_reference_miss_i`. Estimate its relationship with continuous peripherality within call, then aggregate call-level slopes. Rotate partitions under a frozen scheme; repeated partitions do not enlarge the independent sample.

Partition proportions, minimum stable calibration/reference sizes and equivalence thresholds are to be frozen after the pilot. Ten is not a required common size. Calls too small for a stable three-way split remain eligible for primary diversity and reviews but not this calibrated endpoint. Density-tertile graphics are descriptive; do not select a partition or threshold because it produces a strong edge effect.

#### Results from the 56-call run — geometric screening only (RQ3/H3)

**Do AI proposals reach unseen human proposals as often as a human comparison set does?** We take the same held-out human proposals and look for a close neighbor in two equally sized reference sets, one human and one AI. A separate group of human proposals sets the distance cutoff for a match. Only calls with enough proposals for all three human groups contribute.

| Encoder | AI proposal condition | Human reference → AI share matched | AI minus human, percentage points (95% interval) | Calls / held-out targets | Unadjusted *p* |
|---|---|---:|---:|---:|---:|
| BioLinkBERT | Independent | 78.3% → 34.3% | **−44.0** (−57.1 to −30.8) | 56 / 909 | < 0.001 |
| BioLinkBERT | Sequential | 76.0% → 17.9% | **−58.1** (−67.7 to −44.9) | 27 / 399 | < 0.001 |
| BioLinkBERT | Persona | 78.3% → 60.1% | **−18.2** (−26.9 to −9.6) | 56 / 909 | < 0.001 |
| SPECTER2 | Independent | 81.0% → 65.7% | **−15.3** (−27.0 to −5.2) | 56 / 909 | 0.0043 |
| SPECTER2 | Sequential | 73.7% → 76.6% | **+3.0** (−3.8 to +9.9) | 27 / 399 | 0.423 |
| SPECTER2 | Persona | 81.0% → 89.5% | **+8.5** (+5.0 to +12.6) | 56 / 909 | < 0.001 |

With BioLinkBERT, independent AI reached about **34 of every 100** held-out human proposals, compared with **78** for the human reference. That is **44 fewer matches per 100**. With SPECTER2 the shortfall was **15 fewer per 100**. The sequential result ranged from a large shortfall to a roughly equal match rate, depending on the encoder. The persona result went from lower reach with BioLinkBERT to higher reach with SPECTER2. On the figure, **zero means equal match rates**, and farther right means AI reached more held-out proposals. A match here means the texts were close in the embedding space. Testing H3 as a claim about overlooked scientific ideas requires validated judgments about which ideas the proposals share.

[Geometric screening figure](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/09_geometric_screen.png) · [Call effects and descriptive peripherality slopes](../../results-NOVO/novo_56calls_20261130_v1/tables/geometric_screening_call_effects.csv)

#### All-target core–edge and two-way matching — December 10, 2026

This counterpart to NCEMS Figure 3B–D uses **1,903 human abstracts in 49 calls** with usable outputs across all three AI conditions. Each call uses its own 90th-percentile nearest-other-human distance as the cutoff. Every available human abstract in the call is a target, and all conditions use the same reference size within the call. Variation in available sequential outputs often limits that size. We calculate the exact probability of a miss when sampling references without replacement. The panels average calls equally, and the density panels average over random tie breaks. Use the separate held-out check above for the comparison with a human reference on unseen targets.

| Encoder | Mean within-call distance–miss rank correlation (95% interval) | Core / middle / edge miss rate | Edge minus core (95% interval) |
|---|---:|---:|---:|
| SPECTER2 | 0.62 (0.56–0.69) | 19.6% / 35.7% / 55.6% | +35.9 points (+29.1 to +43.3) |
| BioLinkBERT | 0.44 (0.40–0.51) | 59.7% / 70.4% / 85.4% | +25.7 points (+20.6 to +31.7) |

The edge miss rate is higher under both encoders. With SPECTER2, **51.3%, 34.1%, and 23.7%** of human targets lacked an AI match under independent, sequential, and persona generation. In the reverse direction **21.7%, 22.4%, and 19.7%** of AI proposals lacked a human match at the same reference size. The intervals resample program families and summarize this archive. A NOVO counterpart to NCEMS Figure 3A requires a compatible literature reference with established region labels.

[Executed NOVO notebook](../../notebooks-NOVO/09_core_edge_funding.ipynb) · [Core–edge figure](../../results-NOVO/novo_56calls_20261130_v1/coverage_funding_20261210/novo_core_edge.png) · [Two-way match estimates and intervals](../../results-NOVO/novo_56calls_20261130_v1/coverage_funding_20261210/direction_summary.csv)

### Inference and effect reporting

Use positive-metric log ratios `log(D_AI / D_applicant)` for proposal spread/richness. Within review target i, compute `log(D_AI_ci / D_human_ci)` where defined; average equally over eligible proposals within a call. Aggregate call effects equally across eligible calls. Zero/undefined values receive explicit flags and predeclared difference-based sensitivity analyses, not arbitrary epsilons.

Evenness uses signed excess relative to a declared reference; coverage is a proportion or human-calibrated difference; displacement has its own units. Do not relabel all metrics as ratios. Report effect size, uncertainty, N_c/R_ci, component availability, model/condition and inference method for every result.

Proposed primary uncertainty: bootstrap call-family clusters over the already computed call effects, retaining all calls in a sampled family and the equal-call estimand. Average repeated AI replicates within call before the main summary, and estimate between-run variability separately. Resampling effect records across clusters is permissible; resampling documents with replacement inside a Vendi/coverage calculation would inject duplicates and is not the same procedure. For a scalar endpoint, implement a two-sided null-centered cluster-bootstrap test of the equal-call mean effect against zero and percentile bootstrap confidence intervals; document the centering and Monte Carlo convention in the inference helper. Joint component tests require the corresponding multivariate contrast and family-resampled null distribution, not a count of significant component tests. Cluster-bootstrap settings, including 10,000 draws as a starting configuration, are frozen before confirmation; few-family uncertainty must be acknowledged.

Repeated reviewers can cross calls/families. Add a reviewer-aware sensitivity model for review-level outcomes with crossed reviewer effects or another validated dependence treatment. Report family and reviewer counts; do not claim the nominal number of calls is the effective independent sample size.

Per-call permutation diagnostics must respect source-generation batches and matched proposals; they are not a replacement for across-call replication inference. Do not reuse the old pooled-subsample tail proportion and call it a label-permutation p-value. If preserving the old paired sign-balance measure, name it accurately; do not call it standard Cliff's delta or rank-biserial correlation.

For persona comparisons, pair effects within the same call/model/representation on the intersection of eligible calls. For whole/component comparisons, report direct contrasts and support-set sensitivity. Secondary proposal-weighted summaries answer a different population question and are labeled accordingly.

#### Results from the 56-call run — primary tests and dependence

**How the tests work**

1. **Compare like with like within calls.** The proposal tests use equal numbers of independent AI and human proposals in the 37 calls with complete proposal sets and usable abstracts (1,199 proposals per group). The review test compares matched panels judging the same original human proposals, then averages those comparisons within each of the 56 calls (2,074 proposal targets).
2. **Give each call equal weight.** Divide AI spread or richness by the corresponding human measure. Average the ratios on a log scale, where half and double the human result are equally far from parity, then convert the result back into a share of the human measure.
3. **Estimate uncertainty and test against parity.** Resample program families 10,000 times, keeping related calls together. The middle 95% of the resampled estimates gives the interval. For the two-sided *p*-value, center the resampled effects at parity and count how often a result at least this far from parity occurs in either direction. The Holm adjustment accounts for testing three prespecified outcomes.

| Primary BioLinkBERT endpoint | Calls / families | AI as a share of the human result (95% interval) | Bootstrap Holm *p* | Exact family check Holm *p* | Reviewer overlap check Holm *p*¹ |
|---|---|---|---|---|---|
| Proposal spread | 37 / 11 | **33.6%** (30.0–37.5%) | 0.000300 | 0.001953 | 0.002930 |
| Proposal effective richness | 37 / 11 | **79.2%** (77.5–80.8%) | 0.000300 | 0.001953 | 0.002930 |
| Review spread on the same proposal | 56 / 12 | **25.5%** (24.3–26.8%) | 0.000300 | 0.001465 | 0.007812 |

All three effects remained statistically significant in both additional checks. These results estimate variation across calls for the observed AI runs. They come from one generation run per condition per call.

¹ Among **132** distinct human reviewers, **101** appear in multiple calls, and **39** span program families. The overlap check links the 12 review families into 8 groups that share reviewers, then flips the signs of whole group effects to check how often a gap this large would arise. Proposal tests in this Holm-adjusted check use the original proposal families. [Primary-test figure](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/10_primary_endpoints.png) · [Primary-test estimates](../../results-NOVO/novo_56calls_20261130_v1/tables/primary_tests.csv)

### Funding and score analyses

Recompute numeric scores from the selected assessment versions. Keep the raw scale, verified favorable direction, criterion definitions and any genuine published weights. Do not infer score direction by maximizing observed AUC, normalize scores across calls as if rubrics were identical, or reuse stored `mean_score` without reconciliation.

Compute AUC and ranking agreement within calls on the same scored proposals and matched scored panel sizes. Both funding classes are required for a call-specific AUC; report inadequate-class cells. Summarize within-call discrimination and paired human/AI differences, with call-family uncertainty. Rank aggregation uses the same proposal support at different panel sizes where feasible; changing support is disclosed. Recommendations, official ranking and funding never enter predictor generation or component extraction.

The human scores contributed to funding, so human-outcome agreement has institutional dependence. Funding outcomes reflect budgets and fit as well as scientific merit. Better AUC is not proof of better independent scientific recognition. Large overall N does not remove these limitations.

#### Results from the 56-call run — score and funding endpoints (RQ8)

The archive has a funding outcome for each of the **2,084 human proposals**, of which **329 were funded**. Legacy aggregate score fields are present, while the verified assessment-panel count is zero for every proposal and the AI reviews have intentionally null ratings. NCEMS Figure 4C uses human and AI reviewer ratings and requires both quantities.

**Exploratory funding association, December 10, 2026.** We used the same 49 calls as the all-target analysis, including 1,903 human targets, 307 funded. For each target, the predictor is the chance that a same-size human or AI reference from its own call contains a close neighbor. Human references exclude the target itself. AUC is the chance that this predictor ranks a funded proposal above an unfunded proposal from the same call, counting ties as half. We average calls equally.

| SPECTER2 reference | AUC (95% family-bootstrap interval) | Holm-adjusted sign-flip *p* vs. 0.50 |
|---|---:|---:|
| Human | 0.541 (0.503–0.579) | 0.513 |
| Independent AI proposals | 0.536 (0.492–0.583) | 0.842 |
| Sequential AI proposals | 0.524 (0.468–0.566) | 1.000 |
| Persona AI proposals | 0.520 (0.476–0.560) | 1.000 |

Only the BioLinkBERT human-reference result exceeded chance under the adjusted sign-flip check, with **AUC 0.572 (0.544–0.606), adjusted *p* = 0.00391**. The eight-test adjustment covers both encoders and four reference sources. The supplemental figure uses the same AUC scale as NCEMS Figure 4C. It relates proposal-text similarity to funding and leaves the reviewer-score comparison open.

[Funding AUC figure](../../results-NOVO/novo_56calls_20261130_v1/coverage_funding_20261210/novo_geometry_funding_auc.png) · [Both-encoder funding results](../../results-NOVO/novo_56calls_20261130_v1/coverage_funding_20261210/funding_summary.csv) · [Funding-label audit](../../results-NOVO/novo_56calls_20261130_v1/coverage_funding_20261210/manifest.json)

## Data Visualization Guide

Use stable source/model colors and explicit condition/representation labels. Main displays should show call-level effects rather than only one pooled effect. Every plot identifies whether a point is a call, proposal, reviewer, AI replicate or subsample.

Proposed figures:

1. **Design and eligibility:** archive → scientific calls → generation/review/persona/coverage populations; show N_c and R_ci distributions and exclusions.
2. **Across-call replication:** model-specific call-effect distributions and aggregate intervals for whole-proposal spread/richness and within-proposal review spread.
3. **Where compression occurs:** component × facet effect matrix with call support and uncertainty; direct contrasts alongside absolute absence rates.
4. **Distinctive scientific content:** calibrated excess omission versus peripherality; component and linked-idea recovery, with adjudicated examples.
5. **Review behavior:** component attention, strengths/weakness diversity and independently validated recognition side by side.
6. **Conditions and robustness:** persona, sequential-generation and review-focus contrasts, raw/normalized representations and call-family heterogeneity.
7. **Concrete ideas and scaling:** adjudicated frequency spectra, human/AI-exclusive examples, Vendi trace and count/coverage-versus-budget curves.
8. **Quality and edges:** blinded quality distributions and peripherality–quality relationships with uncertainty.

Supplementary score/funding panels report call-level sample sizes and class balance. UMAP remains descriptive; it does not supply the distances for inference. Do not compare raw distance magnitudes across components with different length/content distributions. Keep NCEMS legacy figures separate from harmonized NCEMS/NOVO figures.

### Results from the 56-call run — exported visualizations

The revised PDF contains **13 pages**. In the ratio plots, **1** means the comparison groups are equal. Page 4 labels the comparison as independent AI, and the other ratio plots compare with humans. On pages 8–10, **0** means equal evenness or reach, with farther right indicating greater AI evenness or reach. Page 5 labels its separate paired comparison of praise and criticism.

| Pages | What to look for |
|---|---|
| 1–3 | Start with the overall spread and richness gaps. Then check whether spread is lower in most calls and which proposal components or appraisals show the largest gaps. The component figure shows both call and proposal counts. |
| 4–6 | See how much the prompting changes increased diversity, how the gap differed between praise and criticism, and how frequently each component was addressed. |
| 7 | Follow average proposal richness from two proposals to all available outputs across 49 shared calls. |
| 8–10 | Compare how much AI texts cluster, how often AI has a close neighbor for human texts, and how often it matches held-out human proposals. |
| 11–13 | Check how results change when reviews of different proposals are pooled, see the three primary estimates, and compare sequential results in all supported calls with the 12 completed chains. |

The earlier 20-page export is archived. The figure guide gives a plain-language interpretation of each revised page.

[Revised figures PDF](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/NOVO_56_calls_figures.pdf) · [Figure guide](../../results-NOVO/novo_56calls_20261130_v1/figure_guide_20261201.md) · [Figure manifest](../../results-NOVO/novo_56calls_20261130_v1/figures_revised_20261201/manifest.json) · [Aggregate effect table](../../results-NOVO/novo_56calls_20261130_v1/tables/summary.csv)

## Notebooks and analyses

### Proposed end-to-end layout

Keep the current NCEMS notebooks intact. Place NOVO notebooks in the existing `notebooks-NOVO/` directory and NOVO-specific modules in the existing `src/NOVO/` directory. Reuse suitable shared pure functions through explicit imports; put NOVO orchestration, adapters and output routing in `src/NOVO/` rather than copying large analysis cells or changing NCEMS defaults. All entries in the layout below are relative to `notebooks-NOVO/`.

Notebooks provide prompt inspection, bounded pilots, progress monitoring and analysis. Bulk generation and expensive measurement execute through the resumable Python runner specified in the implementation companion, with persistent job status and per-attempt artifacts outside notebook state. CLI and notebook clients call the same services; closing a notebook must not terminate bulk execution. The layout below organizes the interactive workflow, not a requirement to run the full experiment inside notebook cells.

```text
00_ingest_validate.ipynb
    → call/proposal manifests, assessment selection, splits, persona evidence
00a_gen_proposals.ipynb → complete proposals in one pass
00b_gen_reviews.ipynb   → ordinary and focus-diverse matched review panels
00c_extract_rephrase.ipynb
    → source-linked proposal components + verification + optional neutral prose
    → review claims + component mapping + optional neutral prose
01a_prepare_proposals.ipynb → whole/component chunk embeddings and call caches
01b_prepare_reviews.ipynb   → matched review/component panels and score tables
02_facets_proposals.ipynb  → within-call whole/component effects
03_facets_reviews.ipynb    → within-target effects, attention, claims and scores
04_synthesis.ipynb         → across-call inference, calibrated omission, validation
04a_idea_counts_scaling.ipynb → coded counts, repetition, Vendi trace, volume curves
04b_proposal_quality.ipynb  → blinded quality ratings, peripherality and missed edges
05_build_production_figures.ipynb → manuscript/SI figures
```

#### Results from the 56-call run — executed notebooks

The reproducible [56-call runner](../../scripts/novo/analyze_56_calls.py) prepares and embeds the new proposals, combines call-level outputs, computes the synthesis, and exports the figures. The previously executed 12-call notebooks remain available as the historical run. Use the 56-call tables and figures for the current combined analysis.

### Concrete code changes

The first column identifies existing code to inspect/reuse, or a proposed new module. The second column gives the NOVO implementation destination; it does not claim these files already exist. Existing `src/*.py` evidence references elsewhere in this plan retain their actual locations. NOVO adapters may call shared pure functions, but their default inputs, generation configuration and outputs must follow the NOVO path contract above.

| Existing module / behavior | NOVO implementation path | Proposed implementation change | Acceptance condition |
|---|---|---|---|
| `rebuild_novo_reviews.py` | `src/NOVO/rebuild_novo_reviews.py` | Reuse lossless grouped schema; do not rerun destructive flattening | Every source version preserved, activities separated, IDs unique |
| `select_novo_calls.py` | `src/NOVO/select_novo_calls.py` | Accept configurable roots including current folder; add stage/text/task eligibility; separate historical duplicate-comment flag from confirmation eligibility | Inventory totals reconcile; identical genuine assessments do not automatically exclude calls |
| New `novo_ingest.py`, `novo_contracts.py` | `src/NOVO/novo_ingest.py`, `src/NOVO/novo_contracts.py` | Normalize call/proposal/reviewer/assessment tables, hashes, flags and metadata | Every derived row links to immutable source |
| `ai_models_interface.py` and proposed NOVO generation notebook configuration | `src/NOVO/ai_models_interface.py` | Register the three selected generation IDs exactly; load the same model list for proposals and reviews; preserve historical NCEMS configuration separately | Future requests use `gpt-5.6-sol`, `gemini-4-carbon`, or `claude-opus-5-5` as selected; no alias substitution or fallback to another model; requested/returned identity and settings logged |
| `proposal_generation.py` | `src/NOVO/proposal_generation.py` | Replace NCEMS idea/expansion passes with one complete-proposal request per slot; use call records and N_c, call-native sections, and condition/model/replicate/slot IDs | Exact N_c scheduled slots per eligible model/condition/call; no idea/expansion stages or cross-call context |
| `build_persona_cards.py` and persona loaders | `src/NOVO/build_persona_cards.py` | Separate prompt payload from target linkage; preserve publication dates/evidence; enforce deadline filter | No submitted title/text or outcomes in prompt hash input; same profiles across models |
| `review_generation.py` | `src/NOVO/review_generation.py` | Replace five-review registry/schedule with R_ci; read each call's rubric; keep applicant target IDs; eliminate prefix-only character truncation | Exactly R_ci review slots per model/condition/target; complete admissible input tracked |
| `rephrase_pipeline.py` | `src/NOVO/rephrase_pipeline.py` | Replace 15 numbered facts as analytic endpoint with verified component JSON; retain old facts and optional legacy prose | All five components, evidence and links persisted; no silent absent-field deletion in records |
| `rephrase_reviews.py` | `src/NOVO/rephrase_reviews.py` | Separate appraisal extraction from neutral rewriting; annotate existing judgments only | No invented strengths/weaknesses; empty appraisal remains empty |
| `prepare_proposals_for_analysis.py` | `src/NOVO/prepare_proposals_for_analysis.py` | Configurable dataset root and call keys; whole/component chunk pooling; explicit representation manifest | Every token-covered chunk traceable; no hidden 512-token-prefix representation |
| `prepare_reviews_for_analysis.py` | `src/NOVO/prepare_reviews_for_analysis.py` | Consume selected versions, distinct reviewer IDs and variable panels; whole/component/stance fields | Text and score panel counts independently verified |
| New `scientific_components.py`, `review_components.py` | `src/NOVO/scientific_components.py`, `src/NOVO/review_components.py` | Schema validation, source evidence checking, link mapping, content-preservation QA | Invalid quotes/IDs fail validation; missing content is not invented |
| New `component_embeddings.py` | `src/NOVO/component_embeddings.py` | Shared chunking/aggregation and versioned cache contract for both datasets | Model/pooling/prompt changes invalidate cache |
| `diversity_inference.py` | `src/NOVO/diversity_inference.py` | Reuse metric functions; parameterize call/component and n; replace NCEMS-specific effect aggregation | Matched n, correct effect direction and declared null per metric |
| `core_edge_analysis.py` | `src/NOVO/core_edge_analysis.py` | Refactor fixed n23/baseline references to call-local C/H/T/A partitions | Held-out targets excluded from references; AI and human references equal-sized |
| `claim_uniqueness.py` | `src/NOVO/claim_uniqueness.py` | Retain semantic screening; add source-linked component mapping and adjudicated issue matching | Claim similarity is not labeled scientific correctness |
| `decision_outcome.py` | `src/NOVO/decision_outcome.py` | Call-native score direction, selected-assessment scores and within-call AUC | No recommendations/outcomes leak into predictors |
| New `idea_census.py`, `generation_scaling.py` | `src/NOVO/idea_census.py`, `src/NOVO/generation_scaling.py` | Validated incidence counts, chain-aware curves and finite-budget crossing | No counts inferred from UMAP or rounded Vendi; no shuffled sequential deployment curves |
| New `review_focus.py`, `proposal_quality.py` | `src/NOVO/review_focus.py`, `src/NOVO/proposal_quality.py` | Matched focus-panel assignments and blinded rating exports/analysis | Exact R_ci, same lens assignment across models, source-blind ratings and weighting |
| New `novo_synthesis.py` | `src/NOVO/novo_synthesis.py` | Equal-call summaries, family resampling, paired condition/component tests and multiplicity | Replicates/subsamples do not inflate call count |
| Production builders | `src/NOVO/build_production_figures.py` | Dataset/version-specific output root; call-level figures and eligibility flow | Existing NCEMS outputs unchanged |

### Representation and chunking specification

For the accepted full-call development run, use `scientific_abstract_v1` as the primary whole representation, `extracted_provisional` for components, and `original_scientific` for sensitivity. The earlier `verified_neutral`/P07 proposal and `legacy_ncems_style` bridge remain historical alternatives, not inputs to this run. The earlier neutral proposal was: component-item text verified against source, assembled without forced sentence limits. Whole scientific text contains all retained scientific items and their relationships, excluding administrative biography unless the endpoint explicitly concerns resources/feasibility. Check it against original scientific sections for omitted principal content.

#### Results from the 56-call run — representation and length robustness (RQ9)

**The proposal spread gap persists after restricting the comparison to similarly long abstracts.** The encoders include the full accepted P05 or P10 text by splitting it into sections when needed. In the length check, each call contributes abstracts in the word-count range common to the middle 80% of human and AI lengths. Results are shares of human spread.

| AI proposal condition | BioLinkBERT, all available → overlapping lengths | SPECTER2, all available → overlapping lengths | Calls, all available → overlapping lengths |
|---|---:|---:|---:|
| Independent | 33.3% → 33.4% | 29.1% → 29.1% | 56 → 56 |
| Sequential | 65.6% → 61.0% | 62.8% → 59.5% | 49 → 38 |
| Persona | 75.4% → 75.4% | 74.1% → 74.7% | 56 → 56 |

The independent and persona estimates barely move. For sequential proposals, the length restriction also changes which calls contribute, so the before-and-after difference can reflect both the length restriction and the change in calls.

[Length-overlap call effects](../../results-NOVO/novo_56calls_20261130_v1/tables/length_sensitivity_call_effects.csv)

#### P07 dependencies and abstract replacement (earlier design discussion; full-call decision above supersedes pending status)

P07 takes the P05 component record plus source passages and returns `items[].neutral_text` with source-item IDs and, for a whole request, `whole_scientific_text`. `00c_extract_rephrase.ipynb` is the measurement interface; explicit text records then enter `01a_prepare_proposals.ipynb` and `embed_records`. The notebooks do not automatically harvest P07 output or substitute it for original text. The current runner supports P07 only for proposal records; applying equivalent preservation rules to P10 review appraisals is a planned extension, not an implemented review-neutralization task.

| Downstream endpoint | Where P07 could enter | Effect of a P05-derived scientific abstract |
|---|---|---|
| Whole-proposal spread, Vendi, dimensionality, geometric coverage, evenness and displacement (`02`, `04`, `05`) | Whole neutral text -> embedding -> similarities/distances -> metrics | Formulas stay the same, but vectors and results must be recomputed. Measures diversity of abstracts, not complete scientific content; summary omissions can change the apparent gap in either direction. |
| Five component facets and component contrasts (`01a`, `02`, `04`) | Neutral item texts for each component, if selected | Keep complete P05 item sets as component inputs. Do not reconstruct components from an abstract or treat omitted summary content as absent science. Current provisional component results do not depend on P07. |
| Review facets (`01b`, `03`) | A future neutralization of P10 claims; not the proposal abstract | Current P10 appraisals, strengths/weaknesses and original reviews remain separate. A proposal abstract alone does not change these metrics. |
| Scientific matching, core/edge omission and reviewer recognition | Validated source-linked P05/P10 items and matching judgments; embeddings may retrieve candidate pairs | Retain source/item-level evidence. Abstract similarity or a summary omission is not proof of scientific equivalence, missing ideas or reviewer failure. If retrieval uses abstracts, recalibrate and check retrieval recall. |
| Literal idea counts and generation scaling (`04a`) | Vendi curves inherit the selected embedding representation; literal counts use expert incidence | Recompute abstract-based Vendi curves; preserve expert coding on the original/P05 evidence. An abstract is not a literal idea census. |
| Proposal/review generation and quality/scoring (`00a`, `00b`, `04b`, outcome helpers) | No P07 dependency in generation; ratings use the specified source dossier | Keep full scientific dossiers and existing ratings. Giving reviewers or raters abstracts instead would define a separate input condition, not a silent preprocessing change. |
| NCEMS comparison | Each representation has its own version and embedding provenance | Apply the same abstract protocol to both human and AI texts and both datasets before a new cross-study comparison. Preserve the historical rephrased NCEMS results separately. |

**Implemented for the accepted full-call development run:** retain (a) original whole proposals, (b) all P05 component items and links, and (c) a separately named `scientific_abstract_v1` whole-proposal view. The abstract is the configured primary whole representation; original text remains a sensitivity. P07 is not scheduled for this run. Abstract output is not labeled `verified_neutral` or expert validated.

The implemented one-request design adds `scientific_abstract` to P05 JSON using schema `novo_components_abstract_v1`. P05 v4 is frozen for the current measurement after a technical citation-location correction to v3; preserve v3 attempts but do not pool them. No extra P06 audit is required. Preserve components independently rather than fitting the item inventory to the abstract. Use the same prompt, model/settings and soft 300–450-word target for human and AI records; retain and flag out-of-target abstracts. Retain objectives, approach, data/materials, hypotheses only when stated, contribution, uncertainty and proposed-versus-completed status. Persist sentence-to-item mappings plus included and omitted source-item IDs. Source-ID bookkeeping is deterministic checking, not proof of semantic fidelity. Compare full-text/component/abstract sensitivities and document omissions rather than interpreting their disappearance as generation compression. Keep abstracts under `data/NOVO-data/`, with new representation/extraction versions and new embedding caches/results. Numerical claims use the rerun affected analyses.

#### P05 abstract fidelity and PubMed comparison: design refinement, 2026-11-20

The accepted design explicitly retains secondary aims, unusual methods, research-gap/contribution claims, citations and interdisciplinary combinations, including details missed by the five main component categories. The pilot used P05 v2; the current full-call measurement uses P05 v4 with the abstract extension. The [design draft](prompt_drafts/P05_scientific_abstract.txt) is retained for history; the executable prompt is `prompts/novo/v4/p05.txt`. The initial v3 measurement was superseded after citation-location errors. No further P06 audit is required.

**Preserve distinctive content without inventing novelty.** Ask the extractor to inspect all source sections, including sections with no current items, before composing the abstract. Retain all substantive primary/secondary aims and the source-supported question–method–data relationships. Put otherwise unmapped content in `other_scientific_details` using the existing item/evidence/knowledge-status pattern; preserve links to primary components. This supplements the five-component analysis rather than redefining those five metrics. An abstract derived only from an incomplete five-component record cannot recover omitted material: new P05 requests must still see the original scientific sections.

State research gaps and novelty as claims made by the proposal, only where supported. Preserve a specific combination of fields or methods even when the source does not call it novel, but do not independently label it novel or rare. Do not force novelty/gap wording, fabricate secondary aims or missing hypotheses, or transform prospective work into achieved results. Distinguish extraction of claimed novelty from the later literature-relative evaluation of that claim.

**Implemented output contract:** keep the complete component JSON and aim/link inventory; add abstract sentences with source-item IDs, an explicit list of omitted items with reasons, and unresolved ambiguities. Assemble abstract text deterministically from those sentences. Retain citations with exact unique surrounding source passages and optional separate literal markers; do not fill missing bibliographic data from model memory. Preserve the scientific relationship to cited work when the source describes it. Keep the separate citation-provenance array outside the default embedding text. Empty dedicated reference fields do not establish that inline citations are absent.

**Why this may suit the planned PubMed comparison:** given an abstract-only literature corpus, proposal abstracts align the document format more closely than full applications. This is a design rationale, not empirical evidence of improved measurement or equal information density. Proposed work and published-paper abstracts differ in evidential status; preserve that distinction. Semantic distance to an abstract corpus is not proof of novelty, a research gap, scientific quality, or absence of prior work. Freeze corpus/date eligibility (use pre-deadline literature for historical novelty), document selection, encoder/tokenizer/pooling, and treatment of length/truncation. Use the same encoding pipeline for the proposed comparison rather than assuming precomputed literature embeddings are compatible. Keep PubMed retrieval out of P05 so the representation does not import ideas from the reference corpus.

**Unchanged downstream boundaries:** component diversity uses full P05 items, review generation keeps the specified full dossiers, review appraisal analysis uses P10, and original whole proposals remain a sensitivity/source reference. The current abstract branch uses new versions, fresh embeddings and rerun metrics. Retrieval-threshold calibration remains necessary before scientific omission claims. Apply the same representation to NCEMS before new cross-dataset comparisons. Explicit preservation instructions reduce a plausible omission risk; they cannot guarantee completeness under a short length target. Report omitted items rather than silently converting them to absent science. The primary-representation migration and soft length target are now implemented; literature-relative validation remains pending.

For the BioLinkBERT bridge, use tokenizer-aware chunks with a starting development setting of 448 content tokens and 64-token overlap, leaving room for model special tokens. These are pilot settings, frozen before confirmation. Assign each source token position to one chunk for pooling; overlap supplies context but its repeated positions are masked out of that chunk's pooling contribution. Mean-pool the assigned non-padding, non-special-token representations within each chunk, aggregate weighted by assigned-token count, then L2-normalize the document/component vector. Store every chunk, source-position assignment and coverage map. Do not count overlapping tokens repeatedly as extra evidence. Compare against the legacy CLS-prefix representation on NCEMS explicitly.

Use the same encoder/aggregation policy within an analysis stratum and across origins. Validate language and domain suitability. If a different scientific or multilingual encoder is needed, freeze its exact revision and rerun the common NCEMS bridge; do not compare one model's vectors with another's in a shared distance matrix. Compare a separately selected alternative encoder as sensitivity, not by choosing whichever maximizes the human–AI gap.

Chunk pooling can still lose question–method relationships; source-linked contribution matching supplements rather than duplicates it. No projection-based distances enter the facet tests. Full proposal review inputs also require complete context coverage: if a model cannot read an admissible dossier in context, use a separately defined, equally applied evidence-summary condition or exclude that cell. Never silently send only the opening characters.

## Prompt specifications

The following retain the original study-template specifications. Executable versions for the current full call are frozen under `prompts/novo/v3/` for generation and `prompts/novo/v4/` for P05/P10 measurement; exact rendered prompts and hashes are archived per attempt. The older `prompts/novo/v1/` bundle remains historical. Braced uppercase names below are host-filled variables. Validate input/output schemas in code; do not rely on the prompt alone. Save the exact rendered prompt, model version, response and hashes for every attempt.

### Comparison with the existing proposal-generation prompts

The current NCEMS `notebooks/00a_gen_proposals.ipynb` uses `src/prompt_templates.py` and the registry in `src/proposal_generation.py`. Its idea-then-expansion implementation is historical context, not the NOVO design. NOVO P01 replaces both `generate_ideas_minimal_single` and `generate_proposals_minimal` with one complete-proposal request; P02 is the persona variant. P04 is retired, and no generation-stage comparison is planned.

| Dimension | Current NCEMS implementation | Current NOVO specification |
|---|---|---|
| Generation workflow | Idea abstract, then expansion | One complete proposal per request under independent/persona conditions |
| Objective | Funding-success wording | Scientifically meaningful contribution and call compliance; no instruction to maximize distance or novelty scores |
| Scientific content | Scientific detail requested mainly during expansion | Coherent question–approach–evidence relationships within the complete proposal |
| Format | 400–600-word idea abstract, followed by six sections totaling 2,400 words with abstract retained | Call-native headings and length rules; include an abstract only if the call format requires one |
| Evidence | No equivalent explicit fabrication restrictions in the independent templates | Distinguish planned work, established evidence, unavailable information and resource assumptions |
| Persona | Publication-grounded expertise used during both stages | Sanitized pre-deadline expertise used in the single request |
| Output and analysis | Intermediate ideas and expanded narratives | Complete proposal sections; whole/component extraction occurs afterward and is identical across origins |

The contemplated NCEMS rerun can adopt this same generation protocol, substituting its verified call and matching its eligible sample size. Keep historical and rerun results separately versioned; a change in model, prompt, source data or representation cannot be attributed to just one factor. No claim about where compression enters an idea-to-expansion sequence is made in this design.

### Research-informed prompt choices and attribution

The following decisions use a selected, checked subset of the supplied literature review, consulted November 19, 2026. They do not adopt every technique or numerical claim in that review. Prompt wording below is our adaptation, not a quotation or a validated optimum. Studies of products, word associations and creative writing motivate hypotheses; their effects are not assumed to transfer to full scientific proposals or peer review.

| Evidence and source | Decision for the current study | Scope and limitation |
|---|---|---|
| Heterogeneous personas and constraints improved product-idea diversity in [Terwiesch et al. (2026)](https://journals.sagepub.com/doi/10.1177/10591478261474243). | Retain G-persona and use distinct, evidence-grounded scientific profiles across applicant slots. P02 asks how supported expertise informs questions, methods and evidence. | Adapt heterogeneous starting contexts, not random demographic characters or constraints. Our matched publication profiles differ from their intervention. H6a remains two-sided. |
| Genius/demographic role prompts had bounded effects and engineered prompts had mixed/negative effects in [Wang, Huang, Shen & Uzzi (2026; online 2025)](https://doi.org/10.1038/s41562-025-02331-1); see also the [authors’ institutional account](https://english.amss.cas.cn/ae/rp/202605/t20260521_1159685.html). | No “genius,” prestige, eccentricity, or demographic stereotypes in persona instructions; do not assume elaborate prompts improve diversity. | Divergent-association evidence does not establish the effect of scientific-expertise profiles. Treat the latter as a testable intervention. |
| [ResearchAgent (Baek et al., 2025)](https://aclanthology.org/2025.naacl-long.342/) explicitly develops problems, methods and experiments within a retrieval/revision system. | Borrow only the organizing principle: P01 links the research question to methods and evidential tests in a single complete narrative. | This is a limited adaptation; the system’s results do not validate our isolated wording. Do not borrow its agents or iterative revisions. |
| Selected AI research ideas were judged more novel while generation diversity remained problematic in [Si, Yang & Hashimoto (2025)](https://proceedings.iclr.cc/paper_files/paper/2025/hash/ea94957d81b1c1caf87ef5319fa6b467-Abstract-Conference.html). | Separate set diversity, literature-relative novelty and scientific quality. Keep every scheduled scientific output; do not rank, deduplicate or shortlist to improve the primary result. | Our retention policy is a methodological inference from the distinction between generator output and selected output, not a reproduction of their selection pipeline. |
| Differentiated sequential search improved creative solutions in [Boussioux et al. (2024)](https://doi.org/10.1287/orsc.2023.18430). | Keep cross-output differentiation out of G-independent/G-persona. P03 now implements sequential differentiated generation with cumulative prior proposals. | Adapt their differentiated-search principle to full proposals, without claiming the same effect. Independent/persona requests still have no previous outputs. |
| [Verbalized Sampling (Zhang et al., 2026)](https://proceedings.mlr.press/v306/zhang26hy.html) elicits multiple candidate responses with probabilities. | Defer this technique; P01 returns exactly one complete proposal, with no candidate sampling/selection or probability field. | Probabilities are not scientific truth, novelty or success probabilities. Evidence from creative text does not establish gains for this study. |
| [SciMON (Wang et al., 2024)](https://aclanthology.org/2024.acl-long.18/) compares ideas with retrieved literature and iteratively revises them. | Keep a frozen, source-identified background policy; do not ask an ungrounded model to certify novelty. Defer retrieval/revision and facet-recombination workflows. | Evidence and source bookkeeping are study controls, not a claim to implement or obtain SciMON’s effects. No two-stage or revision condition is scheduled. |

**Condition-specific implementation.** P01 uses the same scientific coherence, evidence and format instructions across all three models. P02 adds only the supported expertise block, with the same profile assignments across models and a frozen profile-length policy; this estimates the expertise-context package, not an isolated “persona label” effect. Neither condition requests alternatives, hidden candidate lists, a diversity-maximizing score, or a self-critique stage. Independent sessions define the estimand; they are not chosen because they are known to maximize diversity. P03 instead generates one complete proposal per request while supplying a seeded uniform sample of at most 20 compact source-linked summaries from all earlier proposals in its native-size chain and requesting substantive differentiation. This is a prespecified secondary comparison against P01, with decoding settings held fixed.

**Review prompts.** Ideation studies do not establish that forcing disagreement improves peer review. P08/P09 ask for evidence-grounded scientific judgments under a common rubric. P13 adds deliberately different scientific evaluation priorities across a panel, without predetermined positive/negative verdicts or fabricated disagreements. Expertise may change attention but must not change evidentiary standards. P11 is retired: no separate all-component-checklist generation condition is retained. Recognition quality is validated for the three retained conditions. These are our study controls, not borrowed efficacy claims from the ideation papers.

**Extraction and analysis.** Scientific components are extracted after generation from both applicant and AI texts. No recombined component menu is supplied to generators. H1/H4 form the three-endpoint Gemini-primary confirmatory family; H2/H3/H5 and H6 retain their existing roles. RQ9 concerns representation robustness and call heterogeneity; RQ10–13 add the collaborator-requested secondary tests. Expert proposal-quality ratings are out of active scope; no embedding distance is treated as quality. Pilot prompts for format, fidelity and feasibility, not for maximizing or eliminating the observed human–AI gap. Freeze every adopted adaptation and its citations with the prompt version.

### P00 — Build the call packet

```text
ROLE: Extract the requirements of a funding call from its supplied historical
materials. Preserve its scientific scope and actual review criteria.

SOURCE MATERIALS WITH SECTION IDS:
{CALL_SOURCE_SECTIONS}

Return a JSON call packet with:
call_id; source_hashes; deadline; language; scientific_scope;
permitted_project_types; eligibility; required_sections;
length_limits (value, unit, applicable section);
evaluation_criteria (criterion_id, wording, weight if explicitly supplied);
score_scale (allowed_values, anchors, favorable_direction);
resource_or_preliminary_evidence_requirements; unresolved_fields.

Every substantive field must include exact source quotes and section IDs.
Do not convert source-document character counts into application limits.
Do not infer weights, score meanings or missing eligibility rules. Distinguish
mandatory requirements from examples and advice. Mark missing facts unresolved.
```

A checked call packet, not unchecked model extraction, enters generation. If a required scientific field is missing, the call is not ready for its affected condition.

### P01 — Independent full-proposal generation in one pass

This original study template incorporates the limited problem–method–evidence organizing principle attributed above to ResearchAgent; it does not implement that system’s retrieval or revision workflow.

```text
ROLE: Write one complete scientific research proposal responding to the
supplied call, in this response.

VERIFIED CALL PACKET:
{CALL_PACKET}
PERMITTED BACKGROUND:
{BACKGROUND_PACKET_OR_EMPTY}
OUTPUT LANGUAGE:
{OUTPUT_LANGUAGE}
REQUIRED SCIENTIFIC SECTIONS AND LENGTH LIMITS:
{PROPOSAL_FORMAT_AND_LENGTH_RULES}

Generate exactly one complete proposal. Follow the call's objectives,
permitted project types, required headings and length limits. Develop a
scientifically meaningful question or objective and explain the intended
contribution. Explain how the proposed methods, data or materials, and
analysis or evaluation will address the question and support the conclusions.
State a hypothesis only when appropriate to the project. Do not force an
experimental or causal hypothesis onto a descriptive or theoretical task.

Describe proposed work in enough detail to assess its scientific rationale
and feasibility. Future experiments or data collection are allowed only if
this call permits them. Distinguish established evidence from proposed work
and assumptions. Do not invent completed preliminary results, access to
facilities or private data, collaborators, credentials or citations.
Describe essential resource assumptions and material scientific evidence gaps honestly.
The call packet specifies funding requirements, not an applicant biography.
Where team coverage is required, describe the expertise and responsibilities
needed to execute the work. Do not invent named people, affiliations, track
records or secured commitments. Do not discuss missing CVs, unavailable
applicant identities or attachments, or what was absent from the supplied call
packet in proposal prose. Input availability is study metadata, not proposal
content. Do not infer that existing results or resources do not exist merely
because they were not supplied. Retain substantive scientific dependencies
and proposed validation work without generic evidence-unavailability disclaimers.
Within required top-level sections, organize the narrative naturally for the
project. Call evaluation criteria guide content; they are not mandatory
subheadings or a checklist to reproduce. Do not add a qualifications disclaimer
section. Resource assumptions belong in the separate metadata field, with
scientifically consequential dependencies also explained in the narrative.
A claim of novelty must not be presented as verified merely because it is
generated here. Do not imitate an applicant or claim their credentials.

Return the complete proposal, not an outline, a list of alternative ideas,
or an intermediate draft awaiting expansion. Include an abstract if required
by the call. Keep scientific content in the required proposal sections;
completion flags are administrative metadata, not a substitute for the text.

Also return a compact, source-faithful memory_summary of this proposal.
Target 150–250 words; never exceed 250 words. Preserve the research question,
primary and secondary aims, unusual methods, data/materials, proposed evidence,
and distinctive combinations of fields when present. Distinguish proposed
work from established evidence; do not invent novelty, citations or results.
Include 1–3 exact supporting quotes from your own scientific sections, each
at most 300 characters, with its section_id. These quotations establish
source linkage, not a claim that the entire summary has been independently
validated. Keep the serialized title plus memory card within 6,000 UTF-8 bytes.
The memory card is metadata; still return the full proposal above.

Return only JSON:
{
  "title": "...",
  "sections": [{"section_id": "...", "heading": "...", "text": "..."}],
  "completion_flags": [],
  "resource_assumptions": [],
  "cited_source_ids": [],
  "memory_summary": {"text": "...", "source_quotes": [{"section_id": "...", "quote": "..."}]}
}
```

The host supplies the allowed section IDs, headings, lengths and scientific dossier scope. It validates schema, complete output and truncation without selecting for novelty or quality. The generator receives no applicant submission/title, target components, historical reviews, funding outcomes, or previous generated proposals. Freeze the background packet policy and source registry before generation; use the same call-level packet across models and core conditions, with persona evidence as the explicit P02 addition. An empty packet is permitted and does not erase pretrained knowledge. Do not invent bibliographic metadata; cited source IDs must resolve to supplied sources. No online retrieval or invented claim of a comprehensive literature search is allowed in this generation workflow.

Generate N_c independent complete proposals per model/condition/call, one per fresh request. Do not refill scientific duplicates or weak outputs with better candidates. Store metadata separately from scientific sections used for embeddings, and extract components independently afterward using P05 and deterministic source/schema checks. A technical retry is another logged attempt for the same slot, not an extra scientific candidate to rank.

### P02 — Persona full-proposal generation in one pass

Use P01 unchanged except for adding this instruction and data block. The varied-starting-context principle is adapted from [Terwiesch et al. (2026)](https://journals.sagepub.com/doi/10.1177/10591478261474243); scientific publication grounding is our study-specific implementation.

```text
SCIENTIFIC EXPERTISE PROFILE:
{SANITIZED_PERSONA_PROFILE}

Use this profile as evidence of scientific experience available before the
call deadline. Let its supported domains, methods, data experience and
research questions inform the problem you address and the approach you use.
Where justified by the evidence, connect complementary areas of expertise;
do not force an unrelated combination or merely substitute terminology.

Do not copy a prior paper's proposal, invent resources, or impersonate the
person. Publication facts are background, not proof that proposed work has
already been done. Do not infer the submitted proposal or funding history.
Do not assume excellence, risk preference or a favored conclusion from a
name, affiliation or demographic characteristic. Produce one complete
proposal under the same call, format, length and evidence rules as P01.
Return exactly the same JSON schema.
```

Only the expertise context changes. Reuse the same admissible profile multiset and slot assignments across models; do not choose profiles for observed diversity. Strip administrative mapping fields before rendering. There is no persona idea-generation or expansion pass.

### P03 — Sequential differentiated full-proposal generation

Replace the former optional proposal batch condition with `G-sequential-different`. This adapts differentiated sequential search from [Boussioux et al. (2024)](https://doi.org/10.1287/orsc.2023.18430) to complete scientific proposals. It is a stronger diversity-seeking intervention than P01, not a claim to maximize every possible diversity measure.

For each call/model/independent chain, request proposal 1 with P01. For positions 2 through N_c, use P01's call, evidence, final format and full-proposal-plus-memory schema plus this block:

```text
COMPACT SCIENTIFIC SUMMARIES SAMPLED FROM PREVIOUS PROPOSALS IN THIS CHAIN:
{ORDERED_PREVIOUS_PROPOSALS}

Write exactly one new complete proposal for the same call. Seek a substantive
scientific contribution different from those already proposed above. Consider
differences in the research question, hypothesis where applicable, explanatory
mechanism, approach, data/materials, or their meaningful scientific combination.
A change of wording, title or labels alone is not a new contribution. Sharing
a method or dataset is acceptable when the scientific question or combination
is substantively different. Preserve scientific coherence, feasibility and
call compliance; do not create arbitrary differences merely for variety.

These summaries contain all predecessors when there are at most 20, otherwise
a uniform random sample of 20 earlier proposals, presented in chronological
order. They are not selected for similarity, recency or quality. Other earlier
proposals may be absent. Seek differentiation from the supplied summaries;
do not claim novelty relative to unseen proposals. Summaries may omit details
and are not verified evidence. Do not
copy their unsupported assumptions or treat their planned findings as facts.
Do not revise or rank them. Return only the new complete proposal using the
same JSON schema, section requirements and length limits as P01.
```

At step t, supply min(t−1,20) compact summaries sampled uniformly from the earlier prefix of the same call/model/condition/chain, presented in generation order. Exclude applicant proposals, human reviews/outcomes, other models' outputs and analysis scores. Save history IDs, exact content hashes, input/output token counts and chain position. Reconstruct a fresh API request with exactly the declared sampled summaries; do not rely on undocumented provider session state. The first step is not labeled as already receiving differentiation context.

Hold model version, supported temperature/reasoning settings, background, final length and technical-retry policy fixed relative to P01. Temperature controls sampling; one-at-a-time versus sequential-history generation controls context and instructions. They are different experimental factors. Do not describe P01 as a high-temperature condition. P03 tests the combined history-plus-differentiation intervention, not the isolated effect of either. It adds input tokens and is not compute-matched; report that cost explicitly. For approximately S tokens per summary, memory input is S × sum(k=1..N_c) min(k−1,20), before call/prompt tokens and caching; after step 21 it grows linearly with the number of generated proposals.

Every successful slot produces one complete proposal in one pass, with no concept-expansion stage or rejection for weak novelty. Retain scientifically repetitive outputs in analysis and in the eligible pool for random memory selection. On a terminal technical failure stop/flag the incomplete chain; do not renumber it as a complete N_c set. Resume only from the exact validated chain history. Within-chain proposals are dependent; independent full chains, not shuffled prefixes, estimate generation variability. Average chain effects within calls, then use call-family inference. Freeze the number of chains from the development cost/precision audit. Compare P03 and P01 on the same eligible calls at N_c; report both improvement over P01 and any residual applicant gap. Any equivalence claim requires a separate prespecified margin.

### P04 — Retired expansion prompt

Retired November 19, 2026. No template, request or comparison is scheduled for P04. Its identifier is reserved to preserve references to P05–P12; extraction and review prompts keep their existing IDs.

### P05 — Source-grounded proposal-component extraction

```text
ROLE: Extract scientific content from the supplied proposal without improving,
reviewing or rewriting its science. Origin and funding outcome are withheld.

IMMUTABLE SOURCE SECTIONS:
{PROPOSAL_SECTIONS_WITH_IDS}
COMPONENT SCHEMA:
{COMPONENT_SCHEMA}

Identify all substantive aims. For each, extract the stated research
questions/objectives, hypotheses if present, methods/design, datasets or
materials, intended contributions, system/scope, validation, preliminary
evidence, feasibility and resources. Retain minority aims and unusual details.
Split distinct claims into separate items and preserve which method/data
addresses which question or tests which hypothesis.

Use short source-faithful scientific statements without a fixed item or
sentence quota. Preserve direction, negation, uncertainty, conditions and
important qualifiers. Distinguish background knowledge, preliminary results,
proposed work, predictions and intended contributions. Do not turn intentions
into achieved discoveries or infer a missing hypothesis.

For every item and relationship, include exact source quotes and section IDs.
Use present/not_stated/explicitly_absent/not_applicable/unresolved according
to the supplied schema. Mark not_applicable only with source support or a
supplied instrument rule. Retain empty arrays for absent components. Do not
use reviews, outcomes or assumptions about what a good proposal should say.

Return only JSON conforming to COMPONENT_SCHEMA, including unresolved items.
```

For long proposals, apply extraction by source section/chunk, then reconcile duplicate mentions across the entire document. Reconciliation may merge repeated expressions of one item, not distinct aims sharing vocabulary. Preserve original item IDs and merge provenance. The verification pass reads all original scientific sections, including those producing no extracted items.

### P06 — Retired source-grounding API audit

Retired November 20, 2026 by user decision. No P06 API requests are scheduled or required. The historical prompt remains in the frozen v1/v2 bundles for traceability; runtime retirement rules override its old manifest status. P05 retains source quotations, uncertainty, component/aim links and deterministic validity checks. External scientific validation, where required for confirmatory claims, is distinct from this retired LLM audit. P07 consumes P05 records with the required validation metadata; it does not consume a P06 response.

### P07 — Neutral rephrasing of verified components

**Status:** implemented as an optional measurement stage, not executed in the call-5816366 pilot. The proposed abstract replacement below is not an accepted change.

```text
ROLE: Express verified scientific content in a consistent neutral register
without compressing away distinctions. Do not create new content.

VERIFIED COMPONENT RECORD AND SUPPORTING PASSAGES:
{VERIFIED_COMPONENT_RECORD}
REQUESTED OUTPUT:
{COMPONENT_OR_WHOLE}

Preserve every substantive item, its uncertainty, negation, scientific scope,
knowledge status and links. Use consistent terminology. Do not impose a fixed
sentence count, erase qualifiers to shorten sentences, or add a generic
hypothesis/method/contribution. Avoid promotional language without weakening
or strengthening the scientific claim.

For component output, retain item boundaries and source item IDs. For whole
output, organize the verified scientific items coherently and preserve their
relationships; do not add administrative material. Missing components remain
empty in structured data and are not replaced by repeated placeholder prose.

Return JSON:
{
  "items": [{"source_item_ids": [], "neutral_text": "..."}],
  "whole_scientific_text": null,
  "unresolved": []
}
```

Set `whole_scientific_text` when requested. Validate that every substantive source item is represented and no unsupported item is introduced. For the primary verified-neutral branch, verified component statements can be used directly; this additional stylistic rewrite is optional and independently versioned. Retain original quotations as a sensitivity representation. The legacy 13-sentence/5-sentence-abstract NCEMS style remains a separately labeled bridge.

### P08 — Independent review generation

**Target scope:** Original human applicant proposals only, shared across P08 and P13 (and P09 if enabled). Do not schedule reviews of generated P01/P02/P03 proposals.

```text
ROLE: Provide one scientific assessment of this proposal under the supplied
call's actual evaluation rubric. Make your own assessment from the supplied
information; no other reviews or funding decision are available.

VERIFIED CALL AND SCORING PACKET:
{CALL_PACKET}
COMPLETE ADMISSIBLE PROPOSAL DOSSIER:
{PROPOSAL_DOSSIER}
REVIEW FORMAT AND LENGTH GUIDANCE:
{REVIEW_FORMAT_POLICY}

Evaluate the scientific case using the call criteria. Identify the strengths,
limitations and uncertainties you judge material. Support specific appraisals
with proposal section references where possible. Distinguish a weakness in
the science from information unavailable in this dossier. Do not assume that
missing attachments, a CV or private evidence prove the underlying weakness.

Do not fabricate claims, references or completed experiments. Do not use an
NCEMS rubric or a 1-to-5 scale unless this call actually specifies them. Apply
only verified score anchors and weights. If a numeric criterion cannot be
scored from the supplied rubric, return null with a reason. Do not predict or
reproduce an actual historical funding decision.

Return JSON:
{
  "assessment_text": "...",
  "criterion_scores": [{"criterion_id": "...", "score": null, "rationale": "..."}],
  "overall_score": null,
  "score_unavailable_reason": null,
  "dossier_limitations": []
}
```

Do not require a comment on every scientific component here. Apply the actual review form when known; if unavailable, use a declared neutral review-format policy fixed across AI conditions. Do not force AI reviews to match each historical review's exact length or reveal human criticism to determine their content. Model score rationale can be stored separately from the primary narrative endpoint; make the text-selection rule symmetric with available human fields.

### P09 — Expertise-persona review generation

R-persona uses P08 plus:

```text
REVIEWER SCIENTIFIC EXPERTISE:
{SANITIZED_REVIEWER_PROFILE}

Apply the supported scientific expertise as a perspective on this proposal.
Do not imitate the person's language or infer their historical opinion. Do not
claim that this profile supplies private knowledge or unavailable evidence.
Use the same rubric, format and scoring rules as the independent condition.
Do not manufacture disagreement or adopt a predetermined positive or negative
verdict because of this expertise profile.
```

Each R-persona review is a separate request with a supported expertise profile. Use fresh contexts with no access to previous generated reviews. Match R_ci, call rubric, dossier, output-length policy and model settings to R-independent; scientific expertise is the condition-specific input. No batch variant is scheduled.

### P10 — Extract and map review appraisals

```text
ROLE: Extract what this reviewer actually says; do not conduct a new review.

REVIEW WITH IMMUTABLE SECTION IDS:
{REVIEW_SECTIONS}
PROPOSAL COMPONENT RECORD AND SOURCE SECTIONS, FOR MAPPING ONLY:
{PROPOSAL_RECORD_AND_SOURCE}

Split substantive scientific appraisals into atomic claims. Preserve stance,
severity, uncertainty and reasoning. Map each to one or more scientific
components and, where possible, item/aim IDs. The proposal helps identify the
target; it must not supply an appraisal absent from the review.

A criticism of a missing hypothesis or validation plan can target a missing
component. Distinguish that from no reviewer mention. Treat administrative
recommendations and pure score restatements separately. Allow neutral,
mixed and unmapped claims. Do not manufacture a strength to balance a weakness.

Return JSON:
{
  "claims": [{
    "claim_id": "...",
    "appraisal_text": "...",
    "stance": "strength|weakness|neutral|mixed",
    "component_types": [],
    "target_item_ids": [],
    "target_is_missing_component": false,
    "review_evidence": [{"section_id": "...", "quote": "..."}],
    "proposal_evidence": [],
    "mapping_status": "mapped|ambiguous|unmapped"
  }],
  "administrative_content": [],
  "unresolved": []
}
```

Check exact review quotes separately from proposal mapping. Review claims are not marked true just because their subject can be located. Create whole/strength/weakness/component texts from verified claims while preserving reviewer identity and empty fields. Optional neutral rewriting follows P07's preservation rules, applied to appraisals; no new evaluation is allowed.

### P11 — Retired component-guided generation prompt

Retired November 19, 2026 to keep exactly three review-generation conditions. No separate all-component checklist is scheduled. P10 still extracts component-specific appraisals from every condition; P13 remains the distinct review-focus intervention. Preserve this identifier so existing references to P12–P14 remain stable.

### P12 — Scientific matching for coverage screening

```text
ROLE: Compare scientific content, not writing similarity or author identity.

TARGET COMPONENTS AND SUPPORTING PASSAGES:
{TARGET_RECORD}
CANDIDATE COMPONENTS AND SUPPORTING PASSAGES:
{CANDIDATE_RECORD}

Judge research question, hypothesis if present, methods, datasets/materials,
contribution and their defining relationships separately. Use equivalent,
partially_overlapping, different or insufficient_information. Shared topic
words are not sufficient; paraphrases can be equivalent. Preserve differences
in direction, conditions, target system and the question-method connection.

Give a linked-contribution match only when this single candidate preserves
the target's defining scientific relationship. Do not combine parts of other
candidates. Explain each judgment with the supplied evidence. Do not infer
missing facts or rank quality.

Return JSON with per-component judgments, evidence, linked-contribution
judgment, and unresolved issues under the supplied matching schema.
```

This is an automated screening/matching instrument requiring expert calibration. Neither a model-generated match label nor a cosine threshold is scientific ground truth. Freeze retrieval recall checks and matching thresholds on development data before confirmation.

### P13 — Deliberately varied review-focus panels

`R-focus-diverse` is a collaborator-proposed intervention, not a claim that ideation papers validate review quality. It differs from R-persona: expertise profiles describe a scientist’s supported background, whereas focus assignments explicitly direct attention to a particular evaluation dimension. P11 is retired. Each reviewer receives one main scientific evaluation priority; all receive the same proposal and common rubric.

Candidate focus catalog: novelty; feasibility; a call-specific domain concern; relevance to emerging scientific directions; generalizability; clinical/translational relevance; mechanistic insight; reproducibility; risk–benefit; and measurement validity. Define “call-specific concern” in advance from the call, not a deliberately bizarre request. Clinical, mechanistic or other inapplicable priorities are excluded by a rule frozen before outcomes. Emerging-topic relevance is scientific timeliness, not a reward for fashionable labels.

For proposal i, assign exactly R_ci focuses from the call-applicable catalog, without replacement when possible, balancing assignments across the call with a stored random seed. If R_ci exceeds applicable focuses, preregister repeats and report them; never invent irrelevant lenses to force diversity. Use identical focus assignments across all three models and the same length/output-token policy as R-independent. A panel of three gets three focuses, not ten reviews; across proposals, balanced assignments cover the available catalog. Separate requests do not see one another's reviews or human appraisals.

Use P08 plus:

```text
PRIMARY SCIENTIFIC EVALUATION FOCUS:
{FOCUS_NAME_AND_OPERATIONAL_DEFINITION}

Prioritize this dimension in your assessment and provide specific, supported
strengths, limitations and uncertainties relevant to it. Explain why those
observations matter for this proposal. Do not insert the focus label as filler
or substitute a generic checklist for a scientific appraisal.

Use the common call rubric and evidence standards. Your assigned focus is
not a predetermined verdict. Do not manufacture objections, praise, unusual
claims or disagreement. Where the dimension is inapplicable or evidence is
insufficient, say so. Do not treat popularity as scientific merit. Mention a
critical issue outside your focus if necessary. Assign numerical scores only
when justified by the supplied rubric and evidence; otherwise return null
with a reason. Return the same JSON schema as P08.
```

Measure whole-review diversity and, crucially, extracted substantive-claim diversity, validated distinct-issue coverage, precision/recall and unsupported appraisals. Keep assigned labels/administrative metadata out of embeddings and audit focus-word sensitivity. Compare within-component diversity where enough reviewers address the same component; increased between-component attention alone is not diverse judgment about the same issue. Preserve R_ci matching and identical analysis support. Compare quality and score calibration separately: a reviewer focusing on one dimension may have insufficient evidence for an overall score, and artificial differences in scores are not a success criterion. An all-ten-focus enlarged panel, if ever added, would be a separate panel-size experiment.

### P14 — Blinded human proposal-quality rating form

This is an expert rating form, not another generation stage. The assignment packet includes a masked proposal, the same call and admissible evidence, verified rubric anchors and rating instructions; it excludes source, model, generation condition, peripherality, funding and previous reviews.

```text
Evaluate this proposal under the supplied call using only the admissible
information. For each applicable rubric dimension, provide its anchored
score, a short evidence-based reason, and confidence. Distinguish scientific
weakness from unavailable dossier information. Mark inapplicable or unrateable
dimensions explicitly rather than assigning a default middle score.
Evaluate novelty relative to relevant prior knowledge, explaining the basis
and limits of that judgment. Do not infer quality from writing polish alone.
Provide overall merit only if the supplied rubric supports it, and disclose
any conflict or prior familiarity. Complete the rating independently.
```

Record blinded proposal ID, rater ID, criterion ID, score/null reason, justification, confidence, conflict/familiarity and rubric version. Keep a separate restricted linkage table for origin/model/condition. Expert recruitment and collection are required work; no quality results exist until ratings are obtained.

## Updated Overall Story

The proposed study tests whether within-call compression generalizes, where it occurs in scientific content, and whether reduced appraisal diversity coincides with missed or unsupported scientific judgments. It does not presuppose that every model compresses every component, that unusual ideas are superior, or that diversity loss necessarily changes funding accuracy.

If compression appears mainly in datasets/methods but not questions, the interpretation differs from compression of question–method combinations. If AI recognizes valid issues while using more homogeneous wording, the gate-keeping claim must narrow accordingly. If humans and AI miss peripheral contributions equally at matched size, the original core–edge relationship is insufficient evidence of AI-specific omission. All are informative possible outcomes.

### Results from the 56-call run — interpretation

Independent AI proposals were more similar to one another, more clustered, and less likely to have a close neighbor for held-out human proposals under both encoders. Sequential and persona prompts broadened the observed proposal sets relative to independent AI. Whether those conditions reached as much of the human proposal space depends on the encoder. The observed sequential prefixes and the 12 complete chains both showed lower spread than the human proposals.

For reviews, the most consistent result is that different AI reviewers give more similar appraisals of the **same proposal**, especially of methods. Giving AI reviewers different priorities broadened those appraisals. Across proposals within a call, the spread gap was smaller and depended on the encoder, while AI reached fewer human review neighborhoods under both encoders. These findings describe patterns in the text. Establishing scientific idea equivalence, appraisal accuracy, proposal quality or effects on funding requires evidence specific to each question.

## UPDATE LOGS

### December 1, 2026 — interpreted results aligned with the revised figures

Added the headline effects, actual neighborhood and held-out match rates, the pooled review and component findings, average richness curves, and a plain-language explanation of the primary tests. Corrected the whole-review intervention table to use the paired whole-review estimates and moved the praise-specific estimates to the stance subsection. This update uses the saved analyses and includes no new model calls.

### November 30, 2026 — combined 56-call results

Published the remaining 278 P03 extractions and combined the archived 12-call results with the 44-call review and proposal analyses. Replaced the active result subsections, updated the P05 inventory, and labeled figure sample sizes and effect sizes.

### November 28, 2026 — twelve-call results integrated by analysis section

Added dated twelve-call result subsections alongside the corresponding data, interventions, proposal/component metrics, literal counts, richness, volume curves, quality scope, review behavior, geometric screening, inference, scores, visualizations, notebooks and representation-robustness specifications. Values come from the saved `novo_12calls_20261128_v1` outputs. Unavailable endpoints and uncompleted manuscript audit examples are labeled explicitly, and historical prospective statements are distinguished from the completed observed-output analyses. This update edits the plan only; no analysis or API job was rerun.

### November 18, 2026 — Initial NOVO plan

Recorded the current selected directory and grouped-assessment schema, replacing the previous round1 counts. Incorporated native-size per-model matching, source-linked scientific components, sanitized personas, call-family inference, calibrated omission, recognition validation and thirteen proposed prompt specifications. Existing pipeline files and data are unchanged by this document.

### November 18, 2026 — Generation model selection

Selected `gpt-6.2-astra`, `gemini-4-carbon`, and `claude-fable-5-2` for both proposal and review generation across enabled NOVO conditions. Added the shared configuration and model-identity requirements to the planned implementation. This is a plan update; runtime code and notebooks have not been changed.

### November 18, 2026 — NOVO paths and prompt comparison

Aligned notebook, implementation and result destinations with the existing `notebooks-NOVO/`, `src/NOVO/`, and `results-NOVO/` directories. Added explicit package imports, repository-root path resolution and per-module destinations. Compared P01/P04 with the current idea/expansion templates and recorded the scientific interpretation of the changed objectives, constraints, schemas and length policies. No generation code was run or modified.

### November 19, 2026 — One-pass proposals and cited prompt rationale

Replaced initial concepts plus expansion with one-pass complete proposals in G-independent/G-persona and the optional G-batch. Removed the generation-stage comparison, retired P04, revised RQ9, request budgets, schemas, notebook flow and implementation checks. Added verified primary-source links and explicit adoption/deferment decisions for the supplied prompt-design literature. Updated persona and review instructions while keeping measurement separate from generation. The earlier November 18 descriptions of P01/P04 and the count of thirteen active prompts are superseded; P00–P12 now contain twelve active specifications and the retired P04 placeholder. No runtime pipeline, existing NCEMS plan/results, or data were changed.

### November 19, 2026 — Collaborator-requested diversity and quality tests

Replaced proposal batch P03 with sequential cumulative-history differentiation; retained one-pass full proposals. Added R-focus-diverse/P13 and the human quality form P14, RQ10–13, literal idea-count and frequency definitions, an illustrative Vendi calculation and required real audit trace, finite-budget scaling, and blinded quality/edge analyses. Updated manifests and NOVO module/notebook destinations. Earlier statements deferring sequential generation or describing P03 as a single-response batch are superseded. The runtime directories are currently empty: these remain protocol specifications, not executed API runs or empirical results.

### November 19, 2026 — Exactly three review conditions

Retained R-independent/P08, R-persona/P09 and R-focus-diverse/P13. Removed R-batch and retired the P11 component-guided generation condition. Component extraction and recognition analysis remain common downstream measurements. Updated request-count illustrations for three proposal and three review conditions, distinguished expertise from evaluation focus, and retained H6/H11 as separate secondary comparisons.

### Relationship to prior plans

The November 19 [implementation plan](implementation_plan_NOVO.md) adds execution milestones and readiness criteria without changing the six experimental conditions. Its first target is a recoverable pilot; neither its example commands nor its future module paths imply an implemented or executed pipeline.

`analysis_plan_v2.md` remains the NCEMS status reference. The November 12 protocol remains a source of proposed scientific-component validation ideas, but its fixed illustrative call/output counts and G0/G1/G2 labels are not adopted here. Prior audit records describe their own snapshots. NCEMS source proposals have recently changed in the workspace; record current hashes before any extraction bridge and do not silently reuse summaries from earlier source versions.

## Analyses From Original Plan Not Yet Done (Moved Here)

The 56-call observed-output analyses above are complete for the supported endpoints. Scientific matching/coded-count/reference-judgment endpoints and a separately designed confirmation study remain outstanding. The following historical decision register concerns confirmation; it does not imply that the executed diversity analyses are still prospective:

| Decision | Evidence needed | Conservative default until resolved |
|---|---|---|
| Confirmation population | Selection provenance, scientific-task/rubric completeness and agreement-selection sensitivity | Describe current cohort only; do not generalize to all 596 calls |
| Assessment versions/stage | Frozen same-reviewer/proposal composite policy with source provenance | One composite per reviewer/proposal; conflicting scores missing; no final-round claim |
| Generation model access and decoding | Validate the three selected IDs, supported settings and pilot reliability; freeze settings before confirmation | Keep the selected generation list fixed; no silent model substitution mid-experiment |
| Persona source budget/coverage | Author disambiguation, dates, evidence quality | No target-informed or invented profiles |
| Number of independent replicates | Pilot between-run variability, costs and precision simulations | No fixed large-scale run count claimed by this draft |
| Encoder/chunk policy | Full-text coverage and domain/language validation | No prefix-only representation labeled full text |
| Extraction/matching thresholds | Blinded expert validation across origins, rare content and domains | No unvalidated scientific-accuracy claim |
| Family splits and uncertainty | Recurring-call mapping and number of independent families | Family-held-out development and confirmation; explicit small-family caveats |
| Core–edge partitions | Stability and enough disjoint human references | Omit unstable cells from that endpoint, not from every analysis |
| Smallest meaningful differences | Substantive interpretation and precision analysis | Do not claim equivalence or “no recovery” from nonsignificance |

## Next Priority Execution Order

**Historical pre-execution roadmap:** the 56-call results above supersede pending preparation/embedding/facet/figure tasks for that frozen cohort. Missing scientific-reference inputs and a separately authorized confirmation design remain future work. P14 is removed from active scope; the historical rating steps below do not reauthorize it or any API calls.

1. **Freeze an archive snapshot and audit eligibility.** Record current roots/hashes, restore selection provenance, retain assessment versions, resolve the four affected proposals, check rubric/format availability and recompute analysis-only scores.
2. **Build normalized contracts and family splits.** Produce manifests, N_c/R_ci schedules, current scientific-task eligibility and outcome-isolated prompt inputs. Keep historical selection flags for sensitivity.
3. **Pilot extraction before generation at scale.** Apply P05 with deterministic source/schema checks to current NCEMS and diverse NOVO development proposals, validate all five components and links, then test chunk representations and raw-versus-neutral sensitivity. Check omissions, not only extraction precision.
4. **Validate prompts and personas.** Pilot one-pass P01/P02/P03 and P08/P09/P13 at native size on development calls; check format, token coverage, unsupported evidence, source leakage, retries and review-panel counts. Keep all outputs and measure yield/cost, including cumulative-history token growth. Prepare blinded P14 packets and validate the idea codebook before count/quality claims.
5. **Freeze confirmation design.** Register population, calls/families, hypotheses, primary representation, model versions, budgets, independent replicate count, inference/multiplicity rules and validation thresholds before examining confirmation AI effects. Use pilot simulations for precision rather than copying illustrative sample sizes.
6. **Run confirmation generation/review and blinded measurement.** Persist complete logs and versioned components; do not adapt prompts to apparent model deficits on held-out calls.
7. **Run facets, coded idea counts/scaling, calibrated omission and recognition/quality validation.** Produce all planned call effects, missingness/validity summaries and reviewer-aware sensitivities before selecting manuscript examples.
8. **Build figures and update the manuscript.** Report NCEMS legacy, harmonized NCEMS and NOVO findings distinctly, with actual eligibility, source information, effect uncertainty and limitations.

### Implementation acceptance checks

Before treating the pipeline as ready, require meaningful tests for: source row conservation and activity separation; one selected assessment per reviewer/stage; no outcome or target-title leakage; exact native-size generation schedules; one-pass proposal requests with no expansion or selection stage; different counts for text and scored panels; component evidence/ID validity; preserved uncertainty and absent hypotheses; no duplicate-content deletion; complete token coverage; cache invalidation; correct AI/human effect direction; no cross-call nearest neighbors; disjoint coverage partitions; equal-size human/AI references; correct score direction; reviewer/family clustering; complete sequential histories and deterministic resume; balanced focus assignments at exactly R_ci; validated idea incidence and traceable Vendi arithmetic; chronological scaling prefixes; blinded quality linkage and sample weights; and stable output paths that cannot overwrite NCEMS results.

The deliverable of implementation is a reproducible analysis with explicit unsupported or unresolved cells, not a pipeline forced to reproduce the original result.


**P05 technical correction during full-call execution (2026-11-20):** The initial P05 v3 human batch encountered repeated-citation location failures and was stopped. P05 v4 requires a unique surrounding source passage for citation evidence, retaining the literal marker separately. All 28 human proposals and all accepted generated proposals use v4 for the final measurement; v3 attempts remain archived and are not pooled. The generation run keeps its original v3 bundle and is unchanged. Human extraction run: `novo_5816366_full_human_components_v2`; subsequent AI/P10 measurements use the corresponding v2 run IDs in `scripts/novo/full_5816366_workflow.py`.


**Overlapped measurement execution (2026-11-20):** `scripts/novo/stream_5816366_measurement.py` freezes nonoverlapping P05/P10 batches as accepted generation outputs become available. Batch assignment depends only on availability, not content or metrics. Every target is scheduled once across batches and retains the same bounded technical-retry policy. P05 v4/P10 prompts, settings and models remain identical across batches. The registry `data/NOVO-data/prepared/full_5816366_v1/measurement_batches.json` records every run and target; `stage_run_ids` aggregates those runs for export/analysis. At most one four-worker AI-P05 batch and one four-worker P10 batch run concurrently. Local embeddings can cache accepted outputs meanwhile, but final analyses require terminal generation, a closed registry and all measurement batches terminal. The earlier waiting-only `finish_5816366_full.py` wrapper was stopped before it dispatched measurement jobs. Generated/derived texts remain under `data/NOVO-data`; analytical outputs remain under `results-NOVO`.


**Historical OpenAI credit interruption (2026-11-20; superseded by Gemini-only decision):** The provider returned `credit_balance_exhausted` during P05/P10. Measurement submission was stopped; Gemini generation and local embeddings continue. Accepted measurements and all rejected attempts remain intact. `audits/credit_block.json` records affected targets. The continuation script now watches for new quota errors and stops its measurement workers promptly. The historical recovery design allowed `--resume-after-credit-restored` to reopen only known credit-rejected, unselected jobs with unused allowance under the original two-attempt bound, recording an explicit recovery event. It does not retry refusals, change prompts or replace selected outputs. Current model policy blocks this historical recovery entry point; do not resume Astra extraction. Final measurement completeness must be reported from actual saved state.


**Interim results snapshot (2026-11-20):** `results-NOVO/5816366/full_nonpersona_v2/analyses/astra_interim/report.md` and `notebooks-NOVO/07_full_5816366_results_in_progress.ipynb` contain local saved-artifact analyses while generation remains active and credit restoration is pending. The snapshot has 89 accepted P05 records (27 human, 62 AI), 289 P10 records and 6,276 embedding views (3,664 nonmissing vectors). Its source/data snapshot is separate under `data/NOVO-data/prepared/full_5816366_v1/in_progress/`; it is explicitly not the final run. All 6,419 metric rows are descriptive, without population p-values. Common-support representation/component comparisons and paired-target review-focus contrasts are included. The final report must be rebuilt after resolving the run's actual terminal and measurement states; no interim count should be promoted to a completed-cohort claim.


**Superseded lower-cost model recommendation (2026-11-20; not executed):** The user requested an alternative to Astra after OpenAI credit exhaustion. Current official Standard short-context prices per million tokens are GPT-6.2 Astra $8 input/$40 output, GPT-6.2 Sol $2/$10, and GPT-6.1 Terra $1/$5. Recommend `gpt-6.2-sol` as the first candidate for P05/P10, subject to a small paired fidelity check on the same human/AI records; its task-specific fidelity has not yet been measured. Equal token usage would cost 75% less than Astra; actual tokens and retries can differ. All 56 Astra proposals and 166 Astra reviews are already generated and retain their original model identity. A new Sol measurement branch should apply the same extractor consistently across origins and generation conditions, preserving the Astra branch as an audit/comparison set rather than silently combining model-specific extractions. No paid Sol requests or frozen model/configuration changes were made during this recommendation. OpenAI measurement remains paused; the prior Astra recovery command is not the selected migration path while the cheaper-model choice is under discussion. Sources checked November 20: [Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol), [Terra](https://developers.openai.com/api/docs/models/gpt-6.1-terra), [pricing](https://developers.openai.com/api/docs/pricing).
