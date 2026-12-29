# NOVO implementation plan

**Executed November 28, 2026:** the twelve-complete-P03-call local branch is implemented as [`scripts/novo/analyze_12_calls.py`](../../scripts/novo/analyze_12_calls.py), [`NOVO.cohort_analysis`](../../src/NOVO/cohort_analysis.py), [`NOVO.cohort_figures`](../../src/NOVO/cohort_figures.py), and the bound downstream notebooks. Use [`run_12_calls_offline.sh`](../../scripts/novo/run_12_calls_offline.sh) to reproduce the frozen results without provider calls. The [dated analysis specification](analysis_plan_NOVO.md#twelve-call-offline-analysis-specification--november-28-2026) records NCEMS alignment, seven-family clustering, native-complete versus matched-available populations, persona eligibility, multiplicity and unavailable scientific inputs. This supersedes the generic placeholder notebook setup below for this cohort.

**User decision — November 23, 2026: no mandatory scientific-audit gate.** Skip external scientific audits for both NOVO and NCEMS for now. Remove the active `audited=True` panel prerequisite and required external scientific-validation flags in embedding/preparation callers; preserve basic technical integrity checks and accepted/unverified status without fabricating approval. Follow [the cross-study implementation requirements and tests](implementation_plan_NCEMS.md#8-measurement-acceptance-and-removal-of-audit-prerequisites). This supersedes earlier mandatory scientific-audit requirements below; the shared embedding, panel and figure changes are now implemented and regression-tested. See [NCEMS implementation status](implementation_status_NCEMS.md); actual encoder-weight computation and regenerated NCEMS results remain pending.

**Authorized persona batch — November 23, 2026:** [P02 → P05 execution and publication review](NOVO_persona_batch_20261123.md). Schedule 2,034 available proposal-team personas (including 79 partial teams), preserving original slots and excluding 78 missing cards. Reviewed v3 cards merge 15 duplicate publication entries; all original records and decisions are retained. Gemini Carbon Batch generates one independent proposal per persona; Gemini Flash Batch performs P05 on accepted generations only. Persona evidence is provisional, with year precision and unresolved author-identity flags preserved. This is an available-persona development cohort, not complete native-size coverage. No persona synthesis, review generation or other measurement stages are included.


**Implemented update — November 23, 2026: proposal JSON recovery.** Before declaring a proposal JSON failure or retrying a paid request, use the offline `src/NOVO/generation_json.py` fallback through the shared generation validator (Batch and standard API). Preserve all original responses, scientific string values and correction logs; retain unknown/schema failures separately. `scripts/novo/repair_proposal_json.py --apply` repairs the 333 archived independent-generation JSON failures, backs up affected SQLite ledgers, selects 327 schema-valid saved attempts, keeps six repaired outputs with remaining schema/memory issues, and refreshes normal per-call proposal exports. This creates no provider requests or attempts and does not restart sequential chains. All recovered inputs needing P05 are saved separately from already extracted sources; do not rerun human extraction. Current counts and storage details are in [the recovery report](NOVO_proposal_json_recovery_20261123.md).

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

**Results layout — November 20, 2026:** Use `results-NOVO/{call_id}/{trial_id}/analyses/{measurement_version}/` for reports/tables/figures and the parent trial's `audits/` for shared checks. The retained call's paths are wired through `full_5816366_workflow.O`; continuation/report/cost scripts inherit it. Notebook builders and production-figure output were updated. Retain preliminary Astra results separately from pending Flash results. The ten removed experiment-result directories must not be recreated by an active workflow. [Storage guide](NOVO_output_storage.md).

**Current storage — November 20, 2026:** [Call-first storage and cleanup](NOVO_output_storage.md). The sole retained trial is `data/NOVO-data/generated/5816366/full_nonpersona_v2/`, with readable proposals/reviews and JSON tables at its top level, generation ledger under `runtime/`, and current extraction jobs under `measurements/`. Nineteen obsolete run folders and seven old export branches were deleted. Frozen accepted outputs are unchanged; older storage paths below are historical. Future runs are frozen separately per call.

**Latest failure/pooling decision — November 20, 2026:** Follow [the failure-retention and pooling specification](NOVO_failure_and_pooling_policy.md). The existing runner plus future `max_attempts_per_job=1` records a failed generation attempt and moves on; sequential successors remain blocked. Do not implement the earlier recovery/fallback suggestions without a new instruction. Available-model pooled, size-matched analysis is now the reporting target; it remains an explicit implementation item, not a relabeling of per-model results. Existing frozen measurement runs are unchanged.

**User follow-up decisions — November 20, 2026:** [Follow-up specification](NOVO_audit_followup_decisions.md) supersedes the audit's requested selection change: keep the selected cohort. Future generation defaults use review prompt v7's fixed unverified-score codes; generic proposal analysis filters to P05 abstracts/components. Expert quality/idea work uses the new offline nested-sample helper and its notebook interfaces. Core runtime files and frozen v6 measurement runs are unchanged. Fully omitting null-score objects, expanding author dossiers, H5/P10 changes, revising brief limits, Gemini recovery and pooled review endpoints require separately versioned implementation; do not silently apply them to existing runs.

**Scale-readiness audit — November 20, 2026:** The [scientific and implementation audit](NOVO_scale_readiness_audit.md) records concrete correctness fixes, validation requirements and a staged release sequence before multi-call scaling. Treat these as an audited implementation backlog, not completed changes or permission to alter frozen runs. Reconcile the current specification with the historical snapshots when implementing the accepted remedies.

**Active cost policy — November 20, 2026:** Future P05 abstracts/components and P10 review extraction use **`gemini-3.8-flash`, medium thinking, Google Batch API**, uniformly for human and AI sources. Use `configs/novo/defaults_v2.yaml` when creating future run configurations; use `configs/novo/full_5816366_flash_batch_measurement_v2.yaml` for this completed-generation call. Proposal/review generation remains a separate decision: preserve this call's 56 Astra proposals and 166 reviews; future OpenAI generation uses `gpt-5.6-sol`, with Gemini Carbon and Opus unchanged. Earlier Astra and Carbon measurements are historical, not pooled into Flash measurements. No further Carbon extraction is scheduled.


**Workflow update, 2026-11-20:** P06 is retired in plan, prompt rendering, stage registry, request validation and runner dispatch. Historical frozen artifacts remain read-only provenance. P07 is unscheduled; P05-derived source-linked scientific abstracts are implemented, alongside complete component extraction. See the analysis plan’s representation dependency table. Accepted changes must update plan, active code/notebooks and status together.

**Created:** November 19, 2026. **Status:** implementation specification; no generation or analysis was executed to create this document.

**Historical implementation snapshot (November 19, 2026):** the pilot package, durable CLI, prompts, notebook interfaces and offline analysis helpers now exist. See [implementation status](implementation_status_NOVO.md) for tested capabilities, remaining scientific inputs and unfinished extensions, and [the executable CLI guide](../../src/NOVO/README.md) for current command syntax. At that initial snapshot no live results existed; subsequent development generation, P05/P10 extraction and exploratory embeddings/results are documented in the current implementation status.

**Scientific authority:** [NOVO analysis plan](analysis_plan_NOVO.md). This specification translates its current decisions into code, interfaces, execution requirements and acceptance criteria. Historical NCEMS behavior/results remain documented in [analysis_plan_v2.md](analysis_plan_v2.md). The current user-approved design takes precedence over older plans and prompt variants.

The initial implementation target is a recoverable, auditable pilot pipeline. Full-scale execution follows validated data, runtime, prompts and measurement. This document does not freeze unresolved scientific thresholds or authorize the agent to invent expert ratings. Complete independently implementable work while recording specific unresolved inputs.

## 1. Contract for the implementing agent

Read the analysis plan, this document, applicable repository instructions and the current Git diff before editing. Inspect the existing modules listed below; preserve unrelated user changes. Do not assume the source archive or dependency environment is unchanged since this inspection. Implement the milestones in Section 13 and record their evidence in a short implementation status file.

### Fixed experimental requirements

| Requirement | Enforced behavior |
|---|---|
| Replication | Funding call is the replication unit; related call families and repeated reviewers affect uncertainty |
| Generation models | Gemini Carbon primary; Flash for P05/P10. OpenAI/Opus only in an optional frozen robustness subset. Historical identities preserved. |
| Proposal conditions | Exactly `G-independent`, `G-persona`, `G-sequential-different` |
| Review conditions | Exactly `R-independent`, `R-persona`, `R-focus-diverse` |
| Proposal count | N_c for both G-independent and G-sequential-different; at most 20 earlier summaries per sequential request. Preserve native_size and scheduled_set_size separately. |
| Review count | Each eligible target/model/condition/replicate schedules R_ci reviews, matched to eligible distinct human assessors |
| Proposal workflow | One complete proposal per generation request; no concept-expansion, revision, ranking, novelty rejection or selection stage |
| Sequential workflow | v9 P03 receives a seeded uniform sample of at most 20 earlier compact source-linked summaries, then sorts them chronologically; no recency window. Standard provider execution. |
| Main review targets | Applicant proposals shared with human reviews. No prospective expert-rating/AI-proposal quality workflow. |
| Measurement | Preserve original scientific text and extract/verify source-linked components after generation, using the same measurement policy across origins |
| Missingness | Keep applicability, absence, unresolved extraction, technical failure and scientific weakness distinct |
| Duplicates | Retain repetitive scientific outputs; deduplicate only duplicate delivery/storage of the same logical job |
| Primary inference | Gemini independent proposal spread, proposal Vendi q=1 and review spread: three tests, Holm correction. Capped interventions are secondary. |
| Scope | No new conditions, model upgrades, common sample size, changed primary representation or altered hypotheses without a documented protocol change |

Retired prompt IDs P04 and P11 are not executable. P00–P03, P05, P08–P10, P12–P13 remain operational specifications; P06 is retired and P07 is unscheduled; P14 is a human rating form. Preserve these identifiers. This is not a 3×3 proposal/review factorial: review generation primarily uses applicant targets, independently of proposal-generation conditions.

The November 18 inventory reported 57 calls, 2,112 applicant proposals and 6,721 assessor groups. With three models and three conditions on all records, the illustrative workload is 19,008 proposals plus 60,489 reviews per replicate. Recompute exact counts from current manifests and condition eligibility. These figures exclude extraction, verification, retries, repeated chains and volume extensions and must never be hard-coded as completion criteria.

### Current repository observations

- `src/NOVO/`, `notebooks-NOVO/` and `results-NOVO/` exist and were empty when this document was prepared.
- Existing `src/proposal_generation.py` implements NCEMS idea/expansion passes. Proposal and review generation retain accumulated rows and write CSV checkpoints; some resume discovery uses latest matching filenames. Reuse inspected pure functions, not those orchestration defaults.
- Existing `src/ai_models_interface.py` registers older IDs and aliases explicit versions to different models. It also imports providers beyond this study. Implement a NOVO adapter boundary with exact IDs and lazy provider imports.
- `src/requirements.txt` uses broad lower bounds and lists `google-generativeai`, whereas the inspected interface imports `google.genai`. Resolve the installed SDK/package mapping during environment setup; do not assume the current requirements file reproduces the runtime.
- Existing tests include review rebuilding, rephrase resume and diversity facets. They are useful regression references, not evidence that NOVO behavior is implemented.

## 2. Runtime architecture and filesystem ownership

Notebooks are interactive clients for inspection, pilot calls, monitoring and analysis. Bulk generation and expensive extraction/embedding work run through a resumable command-line runner sharing the same Python services. Notebook state, cell outputs and a live browser are not the persistence layer.

Start with one coordinator process, bounded concurrent API tasks and a local SQLite job database. The coordinator owns state transitions and database writes. Each run has one active coordinator, enforced by a lock; concurrent workers are managed by that coordinator. This is a single-machine design. Multiple machines or coordinators sharing a database require a separate reviewed storage design; do not put the live SQLite database on a shared network filesystem.

All configured paths resolve from an explicitly validated repository root, not the current notebook directory. Use explicit `NOVO.*` imports after installing the package or adding the repository's `src/` directory to the Python path. Do not modify NCEMS import resolution globally.

```text
configs/novo/
    analysis_v1.yaml                  # editable study specification
    pilot_v1.yaml                     # explicitly bounded development run
prompts/novo/v1/
    prompt_manifest.json              # IDs, versions, schemas, citations, hashes
    p00_call_packet.txt ...           # active templates; no P04/P11 executor
src/NOVO/
    __init__.py, __main__.py, cli.py
    config.py, paths.py, provenance.py
    novo_contracts.py, novo_ingest.py, call_packets.py
    job_store.py, scheduler.py, runner.py, artifacts.py
    ai_models_interface.py, provider_adapters/
    prompt_templates.py, proposal_generation.py, review_generation.py
    build_persona_cards.py, review_focus.py
    scientific_components.py, review_components.py, rephrase_pipeline.py
    component_embeddings.py, prepare_proposals_for_analysis.py
    prepare_reviews_for_analysis.py, diversity_inference.py, novo_synthesis.py
    core_edge_analysis.py, claim_uniqueness.py, decision_outcome.py
    idea_census.py, generation_scaling.py, proposal_quality.py
    build_production_figures.py
notebooks-NOVO/                       # thin interfaces listed in analysis plan
    00_ingest_validate.ipynb ... 05_build_production_figures.ipynb
tests/novo/                          # synthetic fixtures and targeted tests
data/NOVO-data/
    included-research_projects_investigator/  # existing source: read only
    prepared/{analysis_version}/             # immutable/versioned manifests
    generated/{run_id}/
        run_manifest.json, config.lock.json, runtime.sqlite
        {call_id}/{condition}/{model_key}/{replicate_id}/
            {job_id}/attempts/{attempt_id}/   # prompts, responses, metadata
            {job_id}/selected.json           # selected technical result reference
results-NOVO/{call_id}/{trial_id}/analyses/{analysis_version}/
    tables/, figures/, audits/, logs/
    audits/implementation_status.md
    audits/pilot_report.json
```

Safe encoded identifiers/hash keys form path components; preserve original source IDs in records. Reject traversal and writes outside configured output roots. Do not overwrite source files, NCEMS results, or completed run artifacts. Separate restricted source/identity linkage from blinded expert packets. Never store API secrets in manifests, notebook outputs, prompts or error logs.

SQLite is the mutable source of runtime job status; per-attempt files preserve exact requests/responses. JSONL/Parquet in the analysis plan are deterministic exports from those records, not competing live ledgers. Large matrices and embeddings live in versioned files, with paths and hashes in manifests. Avoid holding the entire generated corpus in memory or printing full responses into notebook cells.

## 3. Module responsibilities and interfaces

The analysis plan's existing-module table identifies reuse candidates. The names here define responsibility boundaries; small modules can share utilities without duplicating scientific logic. Optional wrappers such as `rebuild_novo_reviews.py`, `select_novo_calls.py` and `rephrase_reviews.py` under `src/NOVO/` should delegate to inspected functions when appropriate; they need not be copies of legacy scripts.

| Module group | Required interface/behavior | Dependencies |
|---|---|---|
| `config`, `paths`, `provenance` | Load/validate configuration; root resolution; canonical JSON hashing; immutable run freeze; source/code/environment manifest | No providers |
| `novo_contracts` | Typed records and validators for input, prompts, jobs, responses and analysis outputs | No network side effects |
| `novo_ingest`, `call_packets` | `ingest(snapshot, policy) -> manifest_bundle`; source-section normalization; version selection; checked P00 packet export | Source snapshot and eligibility policy |
| `build_persona_cards`, `review_focus` | Separate sanitized payloads from assignments; validate dated evidence; deterministic profile/focus schedules | Manifests, evidence, frozen assignment policy |
| `prompt_templates` | `render(prompt_id, payload) -> rendered_prompt + hashes`; check variables/schema; expose provenance/citations | Versioned templates; allowlisted input record |
| `ai_models_interface`, adapters | `generate(request) -> response_envelope`; capability validation; no hidden fallback/retry loops | Explicit selected provider only |
| `job_store`, `scheduler` | Immutable logical schedule, dependency readiness, leases, attempts, status/events, selected result | SQLite and validated frozen config |
| `runner`, `artifacts` | Bounded execution, per-attempt persistence, retry classification, recovery, progress and budget stop | Adapters and store |
| `proposal_generation`, `review_generation` | Build scientific task payloads and validate structured outputs; no direct notebook dependency | Scheduler, templates, sanitized inputs |
| `scientific_components`, `review_components`, `rephrase_pipeline` | P05/P07/P10/P12 tasks; quote verification and source mapping; unresolved-state handling | Same runner for LLM tasks; expert validation separately |
| `component_embeddings`, prepare modules | Token coverage, overlap-aware pooling, vector/cache manifests; build analysis panels | Pinned encoder/tokenizer and verified text |
| `diversity_inference`, `novo_synthesis` | Per-call/within-target effects, family bootstrap, contrasts and multiplicity; explicit statistical output schema | Prepared immutable panels; reused metric functions |
| `core_edge_analysis`, `claim_uniqueness`, `idea_census` | Disjoint calibration partitions, candidate matching, expert codebooks, incidence/counts | Validated scientific matching and labels |
| `generation_scaling` | Predeclared budget extensions and chronological P03 prefixes; crossing/coverage/cost tables | Original schedule plus separately frozen extension |
| `proposal_quality`, `decision_outcome` | Blinded P14 packet/import workflow, weighted/rater-aware quality analysis; archival-score analysis separately | External ratings, verified score rubrics/outcomes |
| `build_production_figures` | Read result tables with provenance, output call-level displays and audit traces | No hidden generation or recomputation of inconsistent metrics |
| `cli`, notebook clients | Invoke services; display status, summaries and examples | Same configurations and storage interfaces |

Do not import provider SDKs to read a manifest or run metric tests. Pure offline commands must work without credentials. Pin the actual Python/package environment for NOVO after checking current official SDK documentation; keep separate dependency files/environment as needed to avoid breaking NCEMS. Record versions and provider capability-check date. Do not infer API compatibility from a model name alone.

## 4. Configuration and reproducible identity

The following illustrates required configuration groups; `null` values are intentionally unresolved and must block the dependent live/confirmation stage, not receive guessed defaults. It is not a ready-to-run experiment configuration.

```yaml
schema_version: novo_run_v1
study: NOVO
phase: development
analysis_version: null
run_id: null
source_root: data/NOVO-data/included-research_projects_investigator
prepared_root: data/NOVO-data/prepared
output_root: data/NOVO-data/generated
results_root: results-NOVO
prompt_root: prompts/novo/v1
models: [gpt-5.6-sol, gemini-4-carbon, claude-opus-5-5]
proposal_conditions: [G-independent, G-persona, G-sequential-different]
review_conditions: [R-independent, R-persona, R-focus-diverse]
source_manifest: null
eligibility_policy: null
call_split_manifest: null
call_packet_manifest: null
persona_assignments: null
review_focus_assignments: null
replicate_count: null
provider_settings: {}             # per model, checked supported fields only
measurement_models: {}            # separate from generation model selection
runtime:
  provider_concurrency: {}        # freeze from preflight/pilot limits
  max_attempts_per_job: null
  retry_policy: null
  per_attempt_timeout_seconds: null
  budget_policy: null
analysis:
  primary_representation: verified_neutral
  encoder_revision: null
  matching_policy: null
  bootstrap_policy: null
  secondary_test_families: null
```

Freeze configuration, condition registry, prompts, templates' research citations, parser/schema versions, source and assignment hashes, model settings, environment version and code revision into the run manifest. Record dirty-code diffs/hashes if a clean revision is unavailable. Runtime secrets are referenced only by environment variable names. Confirmation requires its validated policy files; a development run may execute an explicitly bounded subset of tasks without claiming a full condition result.

A logical job key contains dataset, run/study identity, call, task, condition, exact model, replicate/chain, target and slot. It must be deterministic for the frozen schedule and unique in the database. A separate `input_hash` covers the exact rendered request and artifacts; P03's final input hash is resolved only once its preceding selected outputs are committed. Assignments and dependency identities are frozen at planning time.

Never resume by choosing the newest filename. `resume` requires a run ID or manifest. Any scientific-input/prompt/model/assignment change creates a new run/version. Worker count and log verbosity can change as audited operational settings only where they do not alter requests or randomization. Recomputing measurements creates a new analysis version without regenerating texts.

## 5. Minimum data contracts and eligibility

Use UTF-8 JSON/JSONL for inspectable nested records and Parquet for analysis tables. Every persisted schema has a version. All timestamps use UTC with timezone; randomization seeds and assignment algorithms are stored. Null never means zero. IDs include dataset namespaces so NCEMS and NOVO can be measured together without collisions.

| Record | Required fields beyond schema/version |
|---|---|
| Source snapshot | File-relative path, byte hash, record counts, parser version, snapshot time, selection provenance |
| Call | call_uid, call_family_uid, grant year/deadline and provenance, instrument/language, split, source hashes, packet reference, flags/reasons |
| Proposal | proposal_uid, call_uid, origin, source ID/version, section references/hashes, scientific eligibility, main/review/score/persona eligibility and reasons |
| Assessment version | assessment_uid, proposal_uid, reviewer_uid, stage/activity/status, original text/score, version evidence, source hash |
| Assessment selection | policy ID, proposal/reviewer key, selected assessment_uid or unresolved reason; recommendation records never selected as scientific assessments |
| Review panel | proposal_uid, selected assessor/assessment IDs, R_ci_text, R_ci_score, stage policy, membership hashes |
| Persona | persona_uid, dated evidence/source IDs, cutoff, supported domains/methods/data experience, sanitized payload hash, admissibility status |
| Assignment | call/target/slot, persona_uid or focus_uid, assignment seed/version; identities restricted to a separate linkage table |
| Generation request | job/run ID, prompt ID/version/hash, provider/exact model, settings, schema, input artifact hashes, dependency/history IDs, input/output token limits |
| Attempt | attempt_uid, job_uid, number, submitted/received timestamps, provider request ID if available, status/error class, raw request/response paths/hashes, actual returned model, usage, finish reason |
| Selected proposal | proposal_uid/job_uid/attempt_uid, title, ordered section_id/heading/text, completion flags, resource assumptions, cited source IDs, technical/scientific validity flags |
| Selected review | review_uid/job_uid/attempt_uid, target proposal_uid, reviewer slot/profile/focus, assessment text, criterion/overall scores, null reasons, dossier limitations |
| Components/claims | Source/section IDs, quotes/validated offsets, component/appraisal items, aims/links, presence/applicability, verification status/history |
| Metric/effect | dataset, call/family, target/panel if relevant, model, condition, replicate, representation/component/stance, metric/parameter, n counts, estimate, validity/exclusion reason, source hash |
| Rating/adjudication | Blinded item/rater IDs, criterion or codebook version, judgment, confidence/evidence, date, inclusion probability, separate identity linkage |

### Ingest requirements

1. Inventory the current selected directory and source review archive; reconcile counts against the analysis-plan snapshot and report differences without overwriting it.
2. Preserve all raw assessment versions and recommendation activity separately. Under merge_review_versions=true, compose admissible assessment versions per proposal/assessor into one selected_assessments record. Deduplicate only exact repeated segments across that reviewer’s versions. Store all source IDs/scores and exact offsets; conflicting scores become missing. Build downstream review sources with human_measurement_sources and review_panels.selected_assessment_ids, never by exporting every raw version. See NOVO_local_request_checks.md.
3. Recompute N_c from scientific-text eligibility and R_ci from distinct eligible assessor selections. Score panels and textual panels can differ; do not use one count for both.
4. Carry endpoint-specific flags. Lack of a persona does not erase eligibility for independent generation. At least two comparable texts are needed for within-panel spread; higher-support metrics enforce their own gates.
5. Keep historical duplicate-comment exclusion as a provenance flag. Confirmation eligibility must not discard genuine reviewer agreement to amplify diversity. A broader cohort requires a new snapshot and explicit selection policy.
6. Build call families, repeated applicant/proposal lineages and reviewer reuse. Split development/confirmation by related families and control resubmission leakage; flag unresolved linkage.
7. P00 extraction produces candidate call packets. Check scientific scope, permitted work, format/length, actual rubric, score direction/anchors and source quotes. Missing values do not become invented instructions.
8. Keep outcomes and submitted target content out of proposal-generation payloads. Review generators receive the complete admissible applicant dossier but no historical reviews or funding decisions. Extraction omits origin/outcome labels.

No fixed sample count of ten, twenty or twenty-three applies to NOVO. A test fixture may intentionally use tiny counts; test sizes are not study design choices.

## 6. Scheduling all six conditions

Export a human-readable dry-run schedule before execution. Reconcile planned jobs by call × condition × model × replicate, with exclusion reasons. Schedule rows are immutable; status lives separately.

### Proposal generation

- **G-independent/P01:** N_c fresh requests, identical call/background/format policy, no prior generated proposals or applicant text.
- **G-persona/P02:** N_c fresh requests with admissible pre-deadline scientific profiles. Reuse assignments across models. A complete matched-persona call needs N_c profiles under the analysis plan's coverage rule; no recycling to hide missing profiles.
- **G-sequential-different/P03:** N_c ordered jobs per chain. Step 1 uses P01. Each successor receives all prior summaries up to 20, otherwise a uniform random sample of 20 from all earlier slots. Seed, selected IDs and content hashes are stored. Sampling is without replacement within each request; a summary can reappear in later requests. Full proposals remain stored. No rolling window, similarity selection, chain reset or cross-call memory.

Preflight prompt, at most 20 compact memory cards and reserved output against each model's usable limits, using the declared maximum proposal budgets and actual token accounting as the chain grows. If feasibility cannot be established for the entire native-size chain, report that cell ineligible; never truncate or reset context. A malformed/terminally failed step blocks dependent jobs. A technically complete repetitive or scientifically poor proposal is retained and becomes history. Complete chains are statistical draws; individual members are not independent replicates.

The planned workload excludes expansion stages. Longer inputs in P03 are part of the intervention's cost. Measure cumulative billed/uncached input, cache usage when returned, output/reasoning tokens when exposed, and wall time. Equal proposal counts do not imply equal computation.

### Review generation

- **R-independent/P08:** R_ci fresh independent reviews of each eligible applicant target.
- **R-persona/P09:** R_ci fresh reviews with distinct admissible reviewer-expertise assignments, held fixed across models. Historical reviewer matching requires documented evidence. Synthetic scientific profiles, if used under the plan, must be explicitly labeled; they cannot silently replace missing real reviewer profiles.
- **R-focus-diverse/P13:** R_ci fresh reviews with varied call-applicable evaluation priorities, balanced across the call under a stored assignment seed. Without replacement when enough focuses exist; predeclared repeats otherwise. A panel of three has three reviews, not all ten focuses.

All review conditions use the same dossier, verified rubric, output-length policy and supported model settings. R-persona has no assigned evaluation focus; R-focus-diverse has no biographical persona. Reviewers see no previous reviews. Distribute scientific attention without predetermined positive/negative verdicts. Exclude inapplicable priorities by a frozen rule. Empty/unjustified scores receive reasons, not default midpoints.

The scientific review prompt IDs are P08/P09/P13 only. P10 is downstream appraisal extraction. P14 exports a human rating form; it is not another AI review condition.

### Prompt extraction and validation

Extract the approved templates verbatim from the analysis plan into versioned prompt files, then validate placeholders and output schemas. Keep commentary/citations in the manifest separate from model-visible text unless specifically part of an approved prompt. Each request stores its exact rendered prompt. Do not accidentally send explanatory paragraphs, funding outcomes or administrative profile mappings.

Schema checks cover section IDs/order, required fields, permitted score values, absent-field semantics and completion/finish reasons. Validate call-native headings/length against the frozen policy. Keep substantive inadequacy distinct from technical truncation. Deterministic syntax normalization may repair only an allowlisted transport/format issue and must preserve the raw response and transformation log. Do not invoke a second LLM to improve scientific content. Structurally unusable output follows a frozen bounded retry rule, not selection of the most novel attempt.

## 7. Durable job state, persistence and recovery

### Store and state machine

Minimum database tables: `runs`, `jobs`, `dependencies`, `attempts`, `artifacts`, `events`, and `budget_reservations`. Schema migrations are explicit/versioned. Enforce unique logical job IDs, unique attempt numbers per job and at most one selected attempt per job. All external response metadata is data, never executable instructions.

```text
planned -> ready -> running -> succeeded
                      |-> retry_wait -> ready
                      |-> failed_terminal
                      |-> needs_reconciliation
planned/ready -> blocked_dependency or blocked_input
```

A stopped coordinator/run is a runtime status, not a scientific exclusion. Pending jobs retain their identities. Cancelled work has explicit audit events, never silent deletion. A terminal ancestor blocks P03 descendants; independent jobs can continue within configured failure limits. A selected result is immutable; any necessary correction creates a versioned artifact/analysis change, not a silent history mutation.

### Per-attempt write order

1. Claim a ready job transactionally and create its attempt record with lease/owner and immutable request identity. Reserve the configured token/cost bound before dispatch.
2. Render and persist the exact request and input hashes before sending. P03 verifies its ordered ancestor selections here.
3. Send through the selected adapter with explicit timeouts and the runner's retry policy. Capture provider request identity where available.
4. Save the raw response/envelope to a unique temporary file on the same filesystem, flush as required, then atomically publish the artifact. Record finish reason, usage and errors even for invalid output.
5. Validate/parsing produces a separate artifact. Commit the artifact hashes, attempt result and selected attempt in a transaction; release the lease/budget reservation and append an event.
6. Make dependents ready only after the ancestor's selected result is durably committed. Periodically export progress; scientific persistence must not wait for that export.

A database transaction and filesystem rename are not one atomic operation. Recovery must reconcile both. If the process dies after saving a response but before committing selection, discover the deterministic attempt artifact, verify hashes and revalidate it without another API call. A job marked succeeded with missing/corrupt selected artifacts must fail integrity checks and block downstream use.

### Retry and ambiguous-outcome policy

Centralize retries in the runner. Account for SDK internal retries explicitly or disable them so attempt/usage counts are complete. Back off with bounded jitter and provider retry guidance for eligible transient errors. Authentication, unsupported model/settings, permanent malformed requests and context overflow require corrective preflight/configuration, not repeated retries or fallback models.

A timeout/disconnect after dispatch may mean the provider completed/billed the request. An expired lease is not proof it failed. Mark uncertain attempts `needs_reconciliation`, inspect stored responses/provider retrieval capabilities, and record resolution before another submission. If recovery cannot determine the outcome, a bounded resubmission may be allowed only by the frozen ambiguous-outcome policy, with potential duplicate cost recorded. Stable job IDs prevent duplicate *accepted records*; they cannot guarantee exactly-once provider execution. Use provider idempotency/retrieval only where documented and verified; do not invent such capabilities.

Select the first technically valid attempt under the predetermined retry policy. Preserve every attempt. No reroll based on similarity, low merit, missing desirable hypotheses or disagreement with expected findings.

On graceful shutdown, stop claiming new jobs, allow bounded in-flight completion and flush state. On restart, check lock ownership, manifest compatibility, attempt artifacts and expired leases before scheduling. Restore the selected P03 history exactly. An already completed run resumes as a no-op except integrity/export checks.

## 8. Execution limits, provider adapters and monitoring

Each adapter exposes: exact model ID, supported settings/response schema mechanism, input/output limits, token accounting policy, generation call and response normalization. Validation checks provider access separately from local registration. Persist requested and returned identity; a documented returned snapshot identifier can differ from the requested canonical ID, but an unexplained substitution is an integrity failure. Do not label metadata missing from the provider as verified.

Hold each model's supported decoding/reasoning settings fixed across conditions. Do not force unsupported temperature values or assume identical reasoning labels mean equivalent computation across providers. Record the intentional provider-specific configuration. Select extraction/verification models separately; the three generation IDs do not automatically define measurement models.

Implement bounded provider-specific concurrency and request/token throttles. Different calls/chains and independent proposal/review jobs can overlap; P03 steps within a chain cannot. Cache reuse must not leak prompt histories or return a previous generation as a new random draw. Transport prompt caching, if used, is recorded and does not replace generation jobs.

Budget policies specify maximum job dispatches, attempts, input/output tokens, run duration and monetary cap if a dated, verified price table is available. Reserve worst-case configured output usage for concurrent requests and include uncertain attempts conservatively. Stop dispatch before a cap is exhausted; document in-flight overshoot bounds instead of promising a perfect dollar limit. If pricing is unavailable, report token bounds and require a token-based live budget. Never extrapolate throughput without accounting for provider limits and sequential dependencies.

Progress summaries include queued/running/succeeded/failed/uncertain/blocked jobs by call/model/condition, complete chains, expected versus completed panels, rate-limit incidents, usage/cost, latency, retry rate, truncation and structural failure rates. Missing usage remains unknown. Print compact progress to notebooks; store detailed logs/artifacts externally. Estimated remaining time is based on pilot observations and labeled uncertain.

Run bulk work under a persistent process supervisor or an available institutional job scheduler on a machine that remains running. Closing a notebook must not terminate its bulk worker. A suspended laptop still suspends local execution; durable resume addresses recovery, not continued execution during suspension. No new cluster service is required for the first implementation.

## 9. CLI and notebook interface contract

These are **proposed commands to implement**, not commands currently available. From the repository root, `PYTHONPATH=src python3 -m NOVO` is a supported entry point; an installed entry point may also be provided. `--help`, configuration validation, dry runs and tests never initiate paid generation.

```text
python3 -m NOVO validate-config --config configs/novo/pilot_v1.yaml
python3 -m NOVO ingest --config configs/novo/pilot_v1.yaml
python3 -m NOVO prepare-inputs --config configs/novo/pilot_v1.yaml --offline
python3 -m NOVO plan --config configs/novo/pilot_v1.yaml --dry-run
python3 -m NOVO preflight --run RUN_ID --offline
python3 -m NOVO preflight --run RUN_ID --live --max-jobs BOUND
python3 -m NOVO run --run RUN_ID --live --max-jobs BOUND
python3 -m NOVO status --run RUN_ID
python3 -m NOVO reconcile --run RUN_ID --offline
python3 -m NOVO resume --run RUN_ID --live --max-jobs BOUND
python3 -m NOVO export --run RUN_ID
python3 -m NOVO measure --analysis ANALYSIS_ID --stage STAGE --offline
python3 -m NOVO measure --analysis ANALYSIS_ID --stage STAGE --live --max-jobs BOUND
python3 -m NOVO analyze --analysis ANALYSIS_ID --endpoint ENDPOINT
python3 -m NOVO validate-results --analysis ANALYSIS_ID
```

`prepare-inputs --offline` validates existing packets/profiles and reports missing materials; it does not pretend LLM extraction or retrieval occurred. Online preparation uses explicitly scheduled P00/profile tasks under live limits. Measurement stages needing an API cannot execute with `--offline`; they report their missing artifacts/jobs. Live preflight/sample jobs are tagged development-only and cannot silently populate confirmation cells.

A run ID resolves one frozen manifest, not the editable current YAML. Filters may restrict dispatch but cannot alter the schedule; status reports the run as partial. `--max-jobs` bounds new submissions with an explicit separate attempt bound. Commands return machine-readable summaries and nonzero exit codes for invalid/incompatible inputs; finite-budget exhaustion is distinct from scientific completion.

Notebooks use the same services for prompt previews and small pilots, and read the same store for status. Generation notebooks display the exact CLI invocation/manifest for bulk execution. They do not spawn unlimited background jobs or contain a second implementation. The analysis notebook sequence in the analysis plan remains the user-facing organization.

## 10. Measurement and inference implementation

### Text and scientific components

Implement the analysis plan's component schema before rewriting prose. P05 extracts applicant/AI proposal content with deterministic source/schema checks; P06 is retired (2026-11-20); optional P07 neutralizes wording, P10 extracts review appraisals, and P12 screens scientific matches. Preserve aims, component links, missing hypotheses, uncertainty and planned-versus-completed evidence. Verify quotes against immutable normalized sections with source-offset mappings. Invalid quotes, unresolved omissions and ambiguous links remain flagged; no silent empty component substitutions.

The primary `verified_neutral` representation uses verified source-faithful items and relationships without fixed sentence truncation. Keep `original_scientific` and the separately labeled `legacy_ncems_style` bridge. Metadata, assigned focus labels, completion flags and repeated boilerplate are not scientific text. Define symmetric text selection across origins and review score-rationale fields. Do not drop rare components to improve extraction statistics.

Human review of extraction recall, rare-content preservation and scientific equivalence is required before confirmation measurement claims. Export evaluation packets and import judgments; an LLM verifier is not that human validation. Freeze quantitative thresholds from development work before checking confirmation differences.

### Embedding contract

Start the development BioLinkBERT bridge at 448 content tokens with 64-token overlap, preserving room for special tokens. These are pilot values, not final validated settings. Each source token position contributes to pooling once; overlap provides context but does not increase its weight. Mean-pool assigned non-padding/non-special tokens, aggregate chunk vectors by assigned-token count, then L2-normalize. Save chunk assignments, token coverage and norms. Test boundary behavior and absent/empty inputs. Retain legacy CLS-prefix embeddings only as a labeled sensitivity branch.

Use an exact encoder/tokenizer revision and cache key including text hash, normalization/extraction version, component, pooling/chunk settings, special-token rules and encoder revision. No mixing incompatible vectors in a shared matrix. Alternative encoders and language/domain suitability are validated and reported as sensitivity, not chosen by effect size. Build call-level matrices on demand rather than one global all-corpus matrix; block/sparse computation must preserve the declared metric definition.

### Endpoint contracts and RQ traceability

| RQs | Required output and checks |
|---|---|
| RQ1/H1 | Per-call applicant/AI whole-proposal spread and Vendi q=1 at matched N_c; log ratios, sample/yield flags, model-specific effects |
| RQ2/H2 | Component presence/applicability plus matched substantive n_cj; direct component-effect contrasts and common-support sensitivity |
| RQ3/H3 | Disjoint C/H/T human partitions; AI reference matched to H; independently defined peripherality; excess AI-minus-human omission |
| RQ4/H4, RQ5/H5 | Within-target matched panels; whole/strength/weakness/component effects, attention and paired contrasts; aggregate targets within call |
| RQ6/H6 | Paired persona-versus-independent effects on common eligible calls/targets; improvement and residual applicant/human gap separately |
| RQ7 | Expert-adjudicated issue opportunities, recognition precision/recall and unsupported claims; cannot use human review as exhaustive truth |
| RQ8 | Recomputed assessment-only scores; verified rubric direction; within-call AUC/ranks on identical support and score-panel sizes |
| RQ9 | Original-versus-neutral sensitivity and declared call heterogeneity; no generation-stage mechanism estimate |
| RQ10/H10 | P03-versus-P01 effects at N_c and residual applicant gap; retain dependence and context-feasibility selection |
| RQ11/H11 | Focus-versus-independent diversity, substantive issue coverage and recognition; distinguish topic allocation from within-component judgment differences |
| RQ12 | Expert-coded incidence/frequency spectra; Vendi audit; volume/cost/coverage curves and observed budget-limited crossings |
| RQ13 | Blinded contemporary expert quality scores; weighted/rater-aware comparison; peripherality/missed-edge associations; archival scores separately |

Zero human denominators, insufficient support and failed metric assumptions produce explicit undefined estimates/reasons, not an arbitrary epsilon that manufactures a ratio. Report both raw metrics for such cells. Treat missing component information and technical failures separately from scientific absence. Preserve every predeclared endpoint in exports, including unsupported cells.

Call effects are summarized with equal call weight. Average independent generation replicates/chains within call before the principal summary; report between-run variation. Bootstrap call-family clusters retaining all sampled family calls and their contributions, without treating document subsamples as independent calls. Implement the analysis plan's two-sided null-centered test, percentile interval, Monte Carlo convention and Holm/BH families with stored seeds/settings. Validate coverage on synthetic null/known-effect cases; investigate few-family limitations. Reviewer reuse requires the planned dependence sensitivity; do not declare independence solely from separate API calls.

Do not use UMAP coordinates for distances, apply a global label permutation that breaks dependencies, or bootstrap proposal rows with replacement to estimate within-set Vendi as though duplication had no effect. New scientific/statistical decisions are recorded in the protocol and configuration before confirmation, not silently encoded in plotting utilities.

## 11. Idea counts, scaling and human validation

### Literal counts and Vendi trace

Implement a joint, origin-blinded idea codebook within call. Experts adjudicate linked scientific contributions and central-proposal equivalence separately. Store binary proposal/type incidence, source evidence, ambiguity and conservative/liberal coding variants. Count each type once per proposal. Export D_g, F_g(k), shared types and sample-exclusive types. No transitive single-link clustering substitutes for scientific equivalence. Multiple contributions can make type counts exceed proposal counts.

Keep matched-size per-model comparisons primary. Mixed-model unions are explicitly larger portfolios and get matched-size mixture subsamples as secondary diagnostics. Do not translate Vendi into a literal X/Y idea count. Test the illustrative kernel with repeated A/B and distinct C/D: four proposals, three coded types, Vendi sqrt(8). Produce a real trace artifact with selected source excerpts, components, vectors, full similarity/eigenvalue matrix and entropy calculation once inputs are validated.

### Volume extensions

Implement extensions as a separately frozen budget/schedule linked to the parent run; reuse its first N_c selected proposals only when exact configuration and history identities match. A starting budget grid of N_c, 2N_c and 4N_c is a development proposal, not automatically authorized runtime volume. Preflight full history through the largest P03 checkpoint before enrolling the cell. Freeze call subset, models, conditions, replicate count and maximum spend before inspecting confirmation curves.

For P01, support without-replacement rarefaction and observed independent streams. For P03, use chronological prefixes for deployment curves; shuffled final-pool subsamples answer a separate descriptive question. Report type count, Vendi, held-out human-idea coverage, yield and cost separately. Vendi can decrease as duplicates accumulate. Observed crossing and persistence above target are separate fields; “not reached by B_c” is a valid result. Do not generate until the desired crossing appears.

### Human tasks and honest completion status

Provide blinded packet exporters/importers for extraction validation, scientific matching, idea coding, review-issue adjudication and P14 proposal-quality ratings. Keep assignments and restricted identity linkage outside generator/annotator packets. Validate rater IDs, rubric/codebook versions, completeness, conflicts, sampling probabilities and adjudication history. Preserve independent initial judgments before consensus.

Quality sampling includes applicant and AI proposals across models/conditions, with matched information and randomized order. Store peripherality/omission labels before examining ratings. Call/stratum oversampling uses inclusion weights; rater effects and uncertainty remain explicit. Prefer contemporary human expert quality assessment; any AI ratings are supplementary and identify generator/reviewer family combinations. Historical human scores/funding are not an interchangeable quality reference.

The implementing agent can build packet generation, import validation, analyses and synthetic demonstrations. It cannot fabricate expert scores, infer missing historical chronology, or declare automated matching scientifically validated. Mark these endpoints `awaiting_external_validation` until the required records arrive; unaffected runtime and analysis work continues.

## 12. Verification matrix

Use synthetic, nonconfidential fixtures for automated tests and mocked provider responses for normal CI. Test failure modes and scientific invariants, not merely whether functions return a dataframe. Live provider tests are bounded and explicitly separate from default tests.

| Test | Concrete evidence required |
|---|---|
| Source conservation | Nested multi-version assessments and recommendations survive ingestion; exactly one selected admissible version per assessor/stage or an unresolved flag |
| Variable native sizes | Two synthetic calls with different N_c and unequal R_ci produce the exact six-condition schedules without global-count assumptions |
| Eligibility | Missing personas/rubrics and unresolved versions affect only dependent endpoints/conditions; exclusion totals reconcile |
| Prompt isolation | Forbidden outcome/target fields cannot enter proposal prompts; review prompts omit old reviews; sanitized persona assignment fields do not leak |
| Exact model/settings | Registry rejects unknown/aliased replacements and unsupported settings; offline tools require no SDK credentials |
| P03 dependencies | Job t cannot run before its predecessors commit; full ordered history hashes match; no cross-chain contamination; failed ancestor blocks descendants |
| Focus panels | Exactly R_ci assignments; reproducible same assignments across models; no inapplicable focus or hidden increase in panel size |
| Failure injection | Interrupt before dispatch, after dispatch, after raw-file save and after DB commit; recover without lost selected outputs or duplicate accepted jobs |
| Ambiguous outcomes | Uncertain dispatched requests remain distinguishable from confirmed failures; no automatic blind reroll; potential duplicate cost recorded |
| Concurrent limits | Two workers cannot claim/select the same job; provider throttles and budget reservations hold under mocked delayed responses |
| Retry/yield | Malformed/truncated responses follow bounded technical rules; valid repetitive/weak outputs are retained; null scientific scores are not transport failures |
| Resume identity | Completed run is a no-op; modified input/prompt/model/history refuses resume; corrupt/missing selected artifact is detected |
| Extraction | Multiple aims, absent hypotheses, qualifiers, negatives and source offsets preserved; invented quote rejected; unmatched/rare content audited |
| Chunking/cache | Every source token assigned once; overlap not double-counted; cache invalidates for every representation-affecting change |
| Numerical metrics | Known Vendi cases 1, n and sqrt(8); PSD/symmetry/trace tolerance; zero denominators and undersized panels flagged |
| Inference | Synthetic identical groups and known shifts; call/family grouping retained; repeated subsamples do not inflate units; correction families fixed |
| Codebook/scaling | Counts reconcile with binary incidence; P03 prefixes remain ordered; noncrossing and nonmonotone Vendi handled |
| Ratings | Blinded linkage stays separate; impossible scores/duplicate assignments rejected; stratified weights and rater reuse preserved |
| Output safety | Launch from root and notebook directory yields identical intended paths; no writes to NCEMS/source trees; exports reference correct run |

Run existing relevant metric/ingest tests when reusing or changing shared functions. Do not broadly rewrite legacy modules to make NOVO tests pass. Human scientific-validation gates supplement these software tests; passing code tests does not validate scientific equivalence.

## 13. Ordered implementation milestones

Each milestone ends with a short status record: changed files, commands/checks run, artifact locations, results, remaining scientific inputs and next runnable step. The dependency order below allows independent work within a milestone; it does not require spawning agents.

### M0 — Inspect and establish the package

- Re-read sources/instructions; inventory data and existing tests; record current Git state.
- Add the NOVO package/entry point, root/config/contract utilities and isolated dependency specification. Check official SDK documentation at implementation time and pin tested versions.
- Add synthetic fixture conventions and offline command scaffolding.
- **Exit:** package imports and offline help/config validation work without credentials; path tests pass; original modules/data unchanged.

### M1 — Auditable inputs and eligibility

- Implement manifests, assessment/version separation and selection, flags, source hashes and family/split inputs.
- Export candidate call packets, persona evidence/assignments and applicable review-focus catalogs for checking; report missing inputs explicitly.
- **Exit:** source/derived totals reconcile; N_c and R_ci are derived correctly; no recommendations leak into review panels; scientific eligibility decisions are recorded or unresolved.

### M2 — Recoverable runner using simulated APIs

- Implement job database, scheduler, attempts/artifacts, events, exact resume, budgets, throttling and fault recovery.
- Exercise mock timeouts, duplicate delivery, parsing errors, partial writes, coordinator crashes and restart at every persistence boundary.
- **Exit:** complete synthetic run exports reproducibly; failure-injection tests pass; uncertain attempts are visible; completed jobs are not regenerated on resume.

### M3 — Six conditions and provider adapters

- Materialize approved prompt files/schemas/citations and exact-model adapters. Implement P01/P02/P03 and P08/P09/P13 payloads and schedule builders.
- Build preview/dry-run notebooks and CLI; verify full sequential histories and focus/profile assignments using mock outputs.
- **Exit:** mock execution covers all six conditions and all three model interfaces; exact per-cell counts and dependency invariants pass; live readiness reports missing access/settings explicitly.

### M4 — Measurement pilot and bounded live generation

- Implement P05/P10 measurement contracts and initial embeddings sufficiently to inspect development outputs. Reuse current NCEMS text only under new hashes/versions.
- Use a small, prespecified development call set and checked inputs. A smoke test can use a few slots to verify APIs but is explicitly incomplete; complete native-size development cells are required to validate count-dependent behavior and P03 feasibility.
- Run bounded live tests of selected adapters/conditions, interrupt/restart a pilot, and record actual tokens, latency, usage, finish reasons, failures and throughput. No arbitrary 10-proposal scientific target is introduced.
- Obtain/check a development sample of extraction and matching judgments. Audit source leakage, missing scientific content and output-format completeness.
- **Exit:** pilot report distinguishes technical reliability from scientific validation, proves resume behavior, and provides evidence for settings/budget/replicate decisions. No confirmation effects are used to choose prompts.

### M5 — Analysis, validation interfaces and traceability

- Implement whole/component preparation, metrics, inference, idea incidence/scaling, outcomes, expert packet imports and quality/edge analyses.
- Produce the Vendi trace and synthetic end-to-end figure/table examples. Match each planned RQ to an artifact and its validation status.
- **Exit:** numerical/inference tests pass, provenance paths resolve, human-validation tasks have export/import workflows, and unresolved expert-dependent endpoints remain labeled incomplete.

### M6 — Freeze and execute confirmation

- Resolve the Section 14 gates applicable to selected endpoints. Freeze the complete confirmation schedule, exact models/settings, prompts, source/split/assignment manifests, measurement revisions, multiplicity rules, costs and stop policy.
- Execute via the resumable runner on a persistent host. Monitor yield, failures and limits; do not change prompts/conditions based on emerging effects.
- Export all selected responses and attempts, complete/incomplete cells, exclusions, cost and provenance. Execute measurements with their frozen versions.
- **Exit:** every planned job has a recorded outcome, cells meet completeness rules or are explicitly unsupported, and integrity/yield reports reconcile. Merely exhausting a budget is not experiment completion.

### M7 — Reporting and handoff

- Produce planned call-level tables, figures, robustness, scaling and validated quality/recognition analyses as their inputs permit. Separate historical NCEMS, rerun NCEMS and NOVO findings.
- Deliver reproducible CLI/notebook instructions and environment/config manifests; list any external-validation tasks still outstanding.
- **Exit:** an unfamiliar collaborator can trace a displayed effect to source texts, generation attempts, representation settings and statistical inputs. Empirical claims do not exceed completed validation.

## 14. Decisions to resolve before dependent execution

| Decision/input | Who/evidence resolves it | Work that can proceed meanwhile |
|---|---|---|
| Scientific eligibility, assessment chronology and call-family mapping | Archival provenance and scientific review | Schemas, ingest reports, unresolved flags, synthetic tests |
| Verified call formats, rubric anchors/directions and admissible dossier | Checked historical materials | Packet extraction/validation and missingness reports |
| Persona evidence and reviewer matching | Dated publications, disambiguation and scientific checking | Payload/assignment validators and independent/focus scheduling |
| Focus definitions/applicability | Call-specific scientific review before outcomes | Catalog schema and deterministic allocation |
| Provider access/settings/context/token accounting | Official documentation plus bounded API pilot | Mock adapters, exact-ID registry and offline preflight |
| Replicate counts, concurrency, maximum attempts and budgets | Pilot cost/variability/precision evidence; user project constraints | Schedulers and stop-policy implementation |
| Extraction/verification models, thresholds and encoder revision | Development validation across origin/domain/language | Contracts, validation packet export and cache tests |
| Idea-equivalence codebook and matching calibration | Independent scientific adjudication | Coding interface, incidence math and toy traces |
| Human quality sample, rubric anchors and raters | Scientific collaborators plus precision/cost assessment | Blinded assignment/export/import code and synthetic analysis |
| Confirmation inference/secondary families and small-family treatment | Preregistered statistical specification informed by development | Metric tables, simulation tests and explicit unsupported flags |
| Volume budget and included cells | Frozen cost/context preflight before curve inspection | Extension scheduler and noncrossing/prefix logic |

Use explicit `unresolved`/`blocked_input` states. Do not silently invent values, remove the affected condition, or declare the whole project blocked while independent work remains. At handoff, identify the exact missing record or decision, its affected jobs/endpoints and the completed unaffected work.

## 15. Definition of done and boundaries

**Pilot implementation done:** M0–M4 technical exits satisfied; shared services power CLI and notebook clients; durable recovery demonstrated; pilot costs and missing scientific-validation inputs reported.

**Analysis implementation done:** M5 software exits satisfied, all RQs mapped to reproducible functions/artifacts, and external-validation dependencies visibly separated from executable calculations.

**Study complete:** confirmed scheduled work, required expert validation and reporting are actually finished under the analysis plan. This is a later status than code completion; generation or fabricated synthetic examples cannot stand in for evidence.

Out of current scope: two-stage proposal generation, R-batch, R-component-guided, sequential disagreement reviews, autonomous literature/revision agents, silent model upgrades, full-corpus distributed infrastructure, and changing historical NCEMS results. The eventual NCEMS rerun can reuse dataset-parameterized services with its own inputs, manifests and result namespace.

The implementing agent's first deliverable is M0 followed by the M1 input audit and M2 mock recovery proof. Do not begin by launching the entire generation schedule.

## Historical P05 abstract design refinement (superseded by accepted execution below)

The proposed one-response P05 extension retains the complete component/aim/link record and adds source-linked abstract sentences, supplemental scientific details, citation provenance and an omission ledger. Include secondary aims, specific methods and explicit cross-field combinations without independently asserting novelty. The [draft addendum](prompt_drafts/P05_scientific_abstract.txt) is not loaded by runtime scripts. The existing P05 v2 schema and pilot outputs remain unchanged until a new versioned request/schema and abstract representation are implemented. PubMed comparison requires compatible encoding and a frozen time-eligible corpus; reference literature must not enter P05. See the analysis plan for the full specification and pending length/primary-representation choices.

## Accepted full-call execution, 2026-11-20

Config: `configs/novo/full_5816366_nonpersona_v2.yaml`; generation run `novo_5816366_full_nonpersona_v2`. Native non-persona schedule: 168 proposals and 498 reviews of the 28 human proposals. P05 v4 includes the abstract in the extraction response, superseding the initial v3 citation-location implementation; source-item coverage, exact citations and omissions receive deterministic checks. The 300–450-word target is soft and does not cause scientific rerolls. P06 is retired; P07 is unused. Original/component/abstract comparisons remain development measurements, not fabricated expert validation. PubMed comparison and human-judgment endpoints are gated on actual reference inputs. Historical smoke outputs/configurations remain unchanged.


**P05 technical correction during full-call execution (2026-11-20):** The initial P05 v3 human batch encountered repeated-citation location failures and was stopped. P05 v4 requires a unique surrounding source passage for citation evidence, retaining the literal marker separately. All 28 human proposals and all accepted generated proposals use v4 for the final measurement; v3 attempts remain archived and are not pooled. The generation run keeps its original v3 bundle and is unchanged. Human extraction run: `novo_5816366_full_human_components_v2`; subsequent AI/P10 measurements use the corresponding v2 run IDs in `scripts/novo/full_5816366_workflow.py`.


**Overlapped measurement execution (2026-11-20):** `scripts/novo/stream_5816366_measurement.py` freezes nonoverlapping P05/P10 batches as accepted generation outputs become available. Batch assignment depends only on availability, not content or metrics. Every target is scheduled once across batches and retains the same bounded technical-retry policy. P05 v4/P10 prompts, settings and models remain identical across batches. The registry `data/NOVO-data/prepared/full_5816366_v1/measurement_batches.json` records every run and target; `stage_run_ids` aggregates those runs for export/analysis. At most one four-worker AI-P05 batch and one four-worker P10 batch run concurrently. Local embeddings can cache accepted outputs meanwhile, but final analyses require terminal generation, a closed registry and all measurement batches terminal. The earlier waiting-only `finish_5816366_full.py` wrapper was stopped before it dispatched measurement jobs. Generated/derived texts remain under `data/NOVO-data`; analytical outputs remain under `results-NOVO`.


**OpenAI credit interruption (2026-11-20):** The provider returned `credit_balance_exhausted` during P05/P10. Measurement submission was stopped; Gemini generation and local embeddings continue. Accepted measurements and all rejected attempts remain intact. `audits/credit_block.json` records affected targets. The continuation script now watches for new quota errors and stops its measurement workers promptly. After user-confirmed credit restoration, `--resume-after-credit-restored` can reopen only known credit-rejected, unselected jobs with unused allowance under the original two-attempt bound, recording an explicit recovery event. It does not retry refusals, change prompts or replace selected outputs. No recovery API calls occur before credit restoration. Final measurement completeness must be reported from actual saved state.


**Interim results snapshot (2026-11-20):** `results-NOVO/5816366/full_nonpersona_v2/analyses/astra_interim/report.md` and `notebooks-NOVO/07_full_5816366_results_in_progress.ipynb` contain local saved-artifact analyses while generation remains active and credit restoration is pending. The snapshot has 89 accepted P05 records (27 human, 62 AI), 289 P10 records and 6,276 embedding views (3,664 nonmissing vectors). Its source/data snapshot is separate under `data/NOVO-data/prepared/full_5816366_v1/in_progress/`; it is explicitly not the final run. All 6,419 metric rows are descriptive, without population p-values. Common-support representation/component comparisons and paired-target review-focus contrasts are included. The final report must be rebuilt after resolving the run's actual terminal and measurement states; no interim count should be promoted to a completed-cohort claim.


**Superseded lower-cost model recommendation (2026-11-20; not executed):** The user requested an alternative to Astra after OpenAI credit exhaustion. Current official Standard short-context prices per million tokens are GPT-6.2 Astra $8 input/$40 output, GPT-6.2 Sol $2/$10, and GPT-6.1 Terra $1/$5. Recommend `gpt-6.2-sol` as the first candidate for P05/P10, subject to a small paired fidelity check on the same human/AI records; its task-specific fidelity has not yet been measured. Equal token usage would cost 75% less than Astra; actual tokens and retries can differ. All 56 Astra proposals and 166 Astra reviews are already generated and retain their original model identity. A new Sol measurement branch should apply the same extractor consistently across origins and generation conditions, preserving the Astra branch as an audit/comparison set rather than silently combining model-specific extractions. No paid Sol requests or frozen model/configuration changes were made during this recommendation. OpenAI measurement remains paused; the prior Astra recovery command is not the selected migration path while the cheaper-model choice is under discussion. Sources checked November 20: [Sol](https://developers.openai.com/api/docs/models/gpt-6.2-sol), [Terra](https://developers.openai.com/api/docs/models/gpt-6.1-terra), [pricing](https://developers.openai.com/api/docs/pricing).


## Earlier November 20 model-policy update (Carbon tier superseded)

**Earlier model decision — 2026-11-20 (current Flash tier above supersedes Carbon):** Preserve the completed call's **56 Astra proposals and 166 Astra reviews** with their original `gpt-6.2-astra` identity. Future OpenAI proposal/review generation defaults to `gpt-5.6-sol`, the current standard GPT-5 flagship, alongside `gemini-4-carbon` and `claude-opus-5-5`; see `configs/novo/defaults_v2.yaml`. Its official listed $4/$20 per million input/output tokens are promotional through November 30, 2026 and must be rechecked before future execution ([model documentation](https://developers.openai.com/api/docs/models/gpt-5.6-sol)). This is a future configuration, not an OpenAI rerun or relabeling of existing outputs. P05 and P10 now use **Gemini only**, uniformly across human and AI sources. Astra measurements remain archived and must not be pooled with Gemini measurements. No Astra extraction resumption or credit restoration is assumed.

**Historical full-call yield and Carbon pilot branch (superseded):** All 666 generation jobs are resolved: **94 accepted proposals and 411 accepted reviews**. Proposal yield by independent/sequential condition: Astra 28/28, Gemini 28/6, Opus 4/0; review yield by independent/focus-diverse condition: Astra 83/83, Gemini 83/83, Opus 39/40. Refusals, technical failures and blocked sequential descendants remain missing; accepted counts do not establish full native-size completion. The archived Carbon pilot branch is `full_5816366_gemini_v2`: prepared records in `data/NOVO-data/prepared/`, generated/derived text in `data/NOVO-data/generated/exports/`, analytical artifacts in `results-NOVO/`, each under that branch name. `configs/novo/full_5816366_gemini_measurement_v2.yaml` specifies Gemini low thinking and a 32,768-token output cap. `scripts/novo/finish_5816366_gemini.py` runs bulk extraction and local analysis independently of notebooks; `notebooks-NOVO/08_full_5816366_gemini_results.ipynb` is the saved-results interface when built. The preceding v1 Gemini pilot accepted 3/4 P05 records; one failed JSON/component-ID validation. P05 v5 clarifies that optional component records belong inside `components`, and links/abstracts reference item IDs rather than aim IDs. It preserves the scientific task, source checks and abstract policy; v1 pilot measurements are archived, not pooled. The four-record Carbon v2 pilot passed; the user selected Flash Batch before any Carbon bulk extraction. P06 remains retired and P07 unscheduled.

New v9 runs implement N_c proposals with random memory of at most 20 earlier summaries. Historical generation keeps full history; the six-proposal Gemini prefix stopped on output/reasoning allowance, not input context. No live v9 generation has run yet; compact memory does not guarantee prevention of reasoning exhaustion.


### Lower-cost measurement and bulk execution

P05/P10 use `gemini-3.8-flash` with medium thinking, a 32,768-token output allowance, P05 v6 serialization clarification and unchanged P10 prompt. This is a measurement-model change, not a change to the proposal/review generation conditions. The same extractor/prompt/settings apply to human and all AI model/condition cells. Preserve source fidelity, secondary aims, unusual methods and explicit omissions; validate exact quotations, IDs, JSON and source relations. Passing these checks is not expert validation of scientific completeness. Inspect a small human/AI pilot before scaling; do not choose the extractor according to the compression effect it produces.

Google's current [pricing](https://aistudio.google.com/docs/pricing#gemini-3.8-flash) lists Flash standard input/output at $0.75/$3.75 per million tokens, and Batch at **$0.375/$1.875**, including thinking in output, through December 31, 2026. Batch prices become $0.75/$3.75 on January 1, 2027. Recheck before new runs; invoice totals may differ with caching, failures and usage. Gemini 3.1 Pro is $2/$12 for prompts up to 200k tokens and is not a cost reduction from Carbon's current promotional $2/$10. Flash is selected for lower cost subject to pilot checks, not assumed equivalent solely from its tier name. [Model capabilities](https://aistudio.google.com/docs/models/gemini-3.8-flash) include structured output, low/medium/high thinking and a 65,536-token output limit.

The [Batch API](https://aistudio.google.com/docs/batch-api) has a target turnaround of 24 hours and costs half the corresponding standard rate. It presently uses generateContent, so transport is explicitly frozen as `measurement_execution.mode=google_batch`, with JSON response MIME and the same scientific prompts/settings. One independent source record remains one model request; an API batch does not combine records into one prompt or create a scientific batch-generation condition. P10 waits for its target's accepted human P05 components. Independent P05/P10 requests are submitted in bounded groups (the current continuation uses at most 50 requests per batch, with a two-record stage pilot); a sequential proposal chain cannot submit dependent later steps before predecessors finish. Current Batch transport supports both independent generation and measurement in newly frozen configs; historical configs are unchanged. Sequential transport is standard.

`src/NOVO/gemini_batch.py` claims jobs in the existing SQLite store, saves an immutable batch intent and wire payload, records the returned provider batch name, and matches responses by stable attempt keys. Unknown creation outcomes stop for reconciliation; no automatic resubmission. Polling retrieves existing jobs and never generates replacements. Repeated imports are idempotent. Refusals are terminal; technical retries follow each frozen run: historical measurement budgets may allow two attempts; future generation defaults allow one. Missing, duplicate or unexpected response keys stop ingestion rather than matching by output order. Token reservations, original response usage, mode-specific cost and failed attempts remain auditable. Inline batches are bounded below 20MB; use smaller partitions rather than trimming text. There is no synchronous fallback. The ordinary live extraction CLI rejects configs frozen for batch execution.

Interactive notebooks load the future defaults and display explicit commands; they do not dispatch paid calls when executed. Bulk execution is independent of an open notebook. Google continues a submitted batch if the notebook/monitor closes; the local host must run later to poll, validate and analyze it. Use `scripts/novo/run_gemini_batch.py submit --run RUN_ID --max-jobs N --live`, then `poll --run RUN_ID --live`; use `status` for local counts. Freeze a new run using `NOVO measure --config CONFIG --stage extract-components --input RECORDS` (or `extract-review-claims`) before submission. Record/run inputs must be prepared and current config fields resolved. Do not use generic synchronous `resume` or expired-lease reconciliation on pending batch attempts. Inspect `batches/*/created.json` and poll its provider name.

For call 5816366, prepared data are in `data/NOVO-data/prepared/full_5816366_flash_batch_v2/`, accepted generated/derived text in `data/NOVO-data/generated/exports/full_5816366_flash_batch_v2/`, and metrics/figures/audits in `results-NOVO/5816366/full_nonpersona_v2/analyses/flash_v2/`. Run IDs are `novo_5816366_flash_batch_human_components_v2`, `novo_5816366_flash_batch_ai_components_v2`, and `novo_5816366_flash_batch_review_claims_v2`. The initial Flash low-effort pilot returned source-offset/quote errors on both AI records. Its measurements are archived and excluded. P05 v6 explicitly requires contiguous verbatim quotations and omits model-written offsets; deterministic code calculates offsets from unique matches. The new uniform medium-effort, two-human/two-AI batch pilot is submitted; bulk execution remains gated on its inspection. Medium thinking may consume more output tokens than low; the discounted Flash batch rate still applies. `scripts/novo/finish_5816366_gemini.py --p05-pilot-checked` uses a saved pilot gate, submits/polls remaining P05, pilots P10, continues accepted-protocol extraction, then runs local embeddings/analyses. Despite the legacy script name it reads the active Flash branch. P06 remains retired; P07 is unscheduled. No success/completion is inferred from submission.

