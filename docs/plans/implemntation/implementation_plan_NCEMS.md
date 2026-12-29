# NCEMS implementation plan

**Created: November 23, 2026. Status: implementation specification; code migration implemented and verified offline. New experiments have not been executed.** See [implementation status](implementation_status_NCEMS.md) for tested commands, completed work and remaining live inputs.

**Scientific authority:** [NCEMS analysis plan](analysis_plan_NCEMS.md), plus the user's subsequent decisions recorded here: use discounted provider Batch APIs for independent/persona proposals and reviews plus P05/P10 extraction; keep sequential proposals and sequential R-focus-diverse reviews on standard requests; preserve the NCEMS scored review form; and remove the mandatory `audited=True`/external scientific-audit prerequisite from both NCEMS and NOVO. These decisions override older conflicting passages. Keep scientific-validation labels truthful; skipped audits do not mean validated science.

**Target:** modify the nine existing notebooks in `notebooks-NCEMS/`, implement their supporting services/scripts, and add the shared SPECTER2 and no-audit-gate changes to NOVO. This is an executable implementation specification for an AI coding agent. Commands and new APIs below are targets to implement, not claims that they already work.

## 1. Instructions for the implementing agent

1. Read this plan, the analysis plan, applicable `AGENTS.md` files, and the current Git diff. Preserve unrelated edits and archive moves. Do not reset the checkout, restore user-deleted files or move notebooks back to `notebooks/`.
2. Complete the milestones in Section 13. Each milestone has deliverables and observable checks. Record implemented, verified, unresolved-input and unexecuted-live work separately in `docs/plans/implementation_status_NCEMS.md`.
3. Edit the real notebooks in place as thin clients of tested Python services. Updating notebook markdown without replacing the old execution path is not completion. Do not recreate the obsolete `notebooks/` directory.
4. Build on existing durable job storage, exact-model adapters, prompt rendering, measurement parsing and pure metric functions. Do not duplicate the whole NOVO package or broadly refactor a working NOVO run merely to change NCEMS paths.
5. Implement and test locally with fixtures and provider doubles. No model calls or downloads occur on import or an ordinary notebook Run All. Paid dispatch is an explicit CLI action with `--live` and bounded scheduling. This plan does not itself launch a paid rerun.
6. When real inputs are incomplete, finish unaffected code and return actionable per-stage/cell reasons. Never invent rubric anchors, dates, reviewer identities, persona evidence, extraction text or matching judgments to make a gate pass.
7. Preserve legacy results and frozen provider requests. All new generation, measurement and encoding artifacts have explicit versioned identities. Shared-code changes must retain the ability to inspect historical NOVO data without rewriting it.

### Fixed design

| Requirement | Implementation contract |
|---|---|
| Analytical population | `dataset=NCEMS`, `call_id=ncems_pooled`; 23 applicant proposals pooled across y1/y2; cohort/source provenance retained; no persona date cutoff |
| Generation models | Exactly `gpt-5.6-sol`, `claude-opus-5-5`, `gemini-4-carbon` |
| Proposal conditions | `G-independent`, `G-sequential-different`, `G-persona`, all enabled |
| Review conditions | `R-independent`, `R-focus-diverse`, `R-persona`, all enabled |
| Proposal requests | One complete proposal plus memory card per slot; 23 slots per model/G condition/replicate |
| Sequential memory | All earlier summaries through 20 predecessors, then a seeded uniform sample of 20; chronological presentation, no recency/quality selection |
| Review requests | One review per request; R_i equals the eligible human textual panel size of that target |
| Review structure | Preserve NCEMS criteria, required criterion justifications/scores and overall assessment/score; use verified NCEMS anchors |
| Transport | Provider Batch for G-independent/G-persona and R-independent/R-persona; standard API for G-sequential-different and R-focus-diverse, including their first P01/P08 slots |
| Measurement | P05/P10 with `gemini-3.8-flash`, medium thinking, Google Batch, consistently across human/AI sources |
| Measurement acceptance | `accept_all_returned_v1`; returned content retained provisionally; genuinely absent or unreadable content remains unavailable |
| Audits | No required external scientific audits and no `audited=True` analysis prerequisite, in either study; do not fabricate a validation status |
| Encoders | BioLinkBERT complete-content mean pooling primary; SPECTER2 base + proximity adapter robustness in both studies |
| Inference | NCEMS is one analytical call; no NOVO call-family bootstrap; explicit single-call method/support status |
| Failure policy | One generation attempt per slot; no automatic model fallback, replacement output or token escalation; local content-preserving JSON repair allowed |
| Review targets | Human proposals only; no G×R factorial of reviews of AI proposals |

With the historical eligibility counts retained, one full replicate schedules **207 proposals + 765 reviews = 972 generation requests**. P05 covers 23 human + 207 AI proposals = 230 sources; P10 covers 85 human + 765 AI reviews = 850 sources. Thus **1,080 measurement requests** and **2,052 logical LLM requests** are the complete-yield first-replicate illustration. A provider batch can contain many requests; batch count is not request count. Human extraction is shared across conditions and later replicates if source/measurement hashes match. Recompute actual schedules from eligibility and accepted generation; do not hardcode completeness.

## 2. Verified repository baseline and migration hazards

The following were observed during this planning inspection. Recheck before editing because the workspace is active.

| Existing location / behavior | Required response |
|---|---|
| `notebooks-NCEMS/` contains the nine former NCEMS notebooks; `notebooks/` is absent | Use the new directory as the root marker and notebook target. Update active documentation references. |
| Git shows notebook moves and NCEMS archive moves as deletes/untracked additions | Preserve these user changes; do not infer accidental deletion. |
| `data/NCEMS-data/human-proposals/human-proposals-y1.json` and `...y2.json` | Observed `proposals` arrays contain 12 and 11 records; IDs need cohort namespacing before pooling. |
| Proposal record fields include `proposal_id`, `proposal_title`, `abstract`, `full_draft`, authors, status and ranking | Separate scientific source sections from identities/outcomes; do not feed a whole raw record to a generator/extractor. |
| `data/NCEMS-data/call_and_info.json`; `reviews/evaluation_criteria.json` | Source inputs for NCEMS packet; the criteria file has four category objects with subcriteria, not automatically verified numeric anchors. |
| `reviews/human_reviews/human_reviews_human-y1.xlsx` and `...y2.xlsx`, `Sheet1` | Adapt the real review form; preserve workbook/sheet/row provenance and separate text/score eligibility. |
| `literature/persona_cards.json` contains 23 team cards linked to applicant proposals | Raw cards contain target titles/IDs and are unsafe to serialize wholesale. Existing reviewer loader reuses team cards, so label synthetic expertise perspectives unless actual assessor evidence is available. |
| Legacy AI proposals and human rephrases now occur under `ai-proposals/archive/` and `human-proposals/archive/` | Read only through an explicit optional legacy manifest, never as the source of a new run. |
| `src/proposal_generation.py` | Two-pass idea/expansion orchestration and old aliases; remove it from active notebook execution. |
| `src/review_generation.py` | Fixed five-review scheduling, team-card rotation and a 60,000-character dossier truncation path; replace these assumptions. |
| `src/rephrase_reviews.py::build_human_review_text_sheet1` | Inserts score values into text headings. Reuse field knowledge, not this formatter's score-bearing strings for P10/embeddings. |
| `src/prepare_proposals_for_analysis.py::embed_texts` | CLS default and 512-token truncation; not the new primary encoder path. |
| `src/NOVO/config.py`, `paths.py`, `cli.py` | Enforce NOVO study/schema/roots, approved model panels and prompt directory names; do not call their top-level configuration/CLI for NCEMS. |
| `src/NOVO/measurement_pipeline.py::embed_records` | Cache identity hardcodes token-mean pooling and omits adapter identity; must support an encoder descriptor before SPECTER2 is used. |
| `src/NOVO/panel_analysis.py::validate_embedding_records` | Requires `audited is True`, inconsistent with the current no-audit decision; remove that inclusion prerequisite. |
| `src/NOVO/secondary_facets.py::secondary_facets` | `evenness_excess` uses a Vendi-slope reference; it is not the legacy Ripley close-neighbor excess statistic. Do not substitute it silently. |
| `src/NOVO/gemini_batch.py` | Existing durable Gemini Batch implementation; GPT/Claude provider batch transports are not present in the inspected adapter files. |

## 3. Architecture and file ownership

Create a small explicit `NCEMS` package, reusing compatible `NOVO` services behind an NCEMS boundary. Keep legacy flat `src/*.py` orchestration available for historical reproduction, but make new notebooks import `NCEMS.*`. Pure functions in `src/diversity_facets.py` remain shared.

```text
configs/ncems/
    defaults_v1.yaml                 # exact design, unresolved source/encoder references explicit
    pilot_v1.yaml                    # full design + bounded development dispatch filters
    analysis_v1.yaml                 # representations, metrics, support and inferential policy
    sources_v1.json                 # explicit input paths, hashes and eligibility policy
    requirements.lock.txt            # tested interpreter and dependencies
prompts/ncems/v2_sequential_reviews/
    prompt_manifest.json
    p01.txt p02.txt p03.txt          # one-pass proposal family
    p05.txt                         # components + analytical abstract
    p08.txt p09.txt p13.txt          # NCEMS scored review form
    p10.txt                         # appraisal extraction, optional mapping
src/NCEMS/
    __init__.py __main__.py cli.py
    config.py paths.py contracts.py ingest.py call_packet.py personas.py
    generation.py runtime.py batch.py exports.py
    measurement.py prepare.py facets.py inference.py coverage.py outcomes.py
    synthesis.py figures.py notebook.py
src/study_embeddings/
    __init__.py factory.py specter2.py
scripts/ncems/
    check_contracts.py               # offline readiness and artifact reconciliation
    smoke_notebooks.py              # fixture execution from root and notebook directory
    run_pipeline.py                 # thin wrapper around NCEMS.cli.main
scripts/novo/
    embed_representation_branch.py   # explicit new encoder branch for supplied NOVO records
tests/ncems/
    fixtures/                       # synthetic data only; no real confidential text
    test_*.py
tests/embeddings/
    test_*.py
docs/plans/implementation_status_NCEMS.md
src/NCEMS/README.md
```

The nine notebooks keep their current filenames. `00c_rephrase.ipynb` gets a new title explaining P05/P10; do not break references by renaming it unnecessarily. No extra mandatory ingest notebook is needed: expose ingest/validation through CLI and the shared notebook bootstrap.

### Reuse boundary

| Service | Reuse / change instruction |
|---|---|
| Durable store | Reuse `NOVO.job_store.JobStore` with an explicit NCEMS manifest and run directory. Inspect storage contracts; do not use its minimal NOVO default manifest. |
| Standard execution | Reuse `NOVO.runner.Runner`, `NOVO.ai_models_interface.AIModelsInterface`, provider adapters and proposal response repair. Explicitly pass `max_attempts=1`; Runner's constructor defaults to 3. |
| Prompt rendering | Reuse `NOVO.prompt_templates.PromptManager` with an explicit NCEMS prompt root and hashed manifest. No fallback root. |
| Generation protocol | Reuse `proposal_memory.select_history`, `validate_memory`, compatible response validators and request-building logic. NCEMS owns schedules and IDs; do not route through NOVO-only config/CLI. |
| Measurement planning | Reuse `NOVO.measurement_jobs.planning_report`, validators and acceptance adapters through `NCEMS.measurement`. If job IDs use `novo-`, add a validated optional prefix in the shared `_job` builder with the historical default unchanged; set NCEMS explicitly. |
| Gemini Batch | Reuse low-level submit/poll against an explicit store where compatible. Never pass NCEMS into a script that discovers a NOVO run path. |
| GPT/Claude Batch | Add provider adapters in `src/NCEMS/batch.py` or small sibling modules; keep the normalized transport contract below. Avoid changing existing standard adapters' behavior. |
| BioLinkBERT | Wrap/reuse `NOVO.embedding_encoder.PinnedEncoder` through the encoder factory; preserve token-coverage behavior. |
| Embedding persistence | Extend `NOVO.measurement_pipeline.embed_records` for encoder descriptors and explicit no-audit eligibility. Same implementation serves both studies. |
| Panels | Reuse/refactor `NOVO.panel_analysis` for support-aware set construction after removing mandatory audit gating. Validate one encoder stratum at a time. |
| Metric math | Reuse `diversity_facets`, `NOVO.diversity_inference.set_metrics`, Holm/BH helpers and suitable pure score functions. NCEMS owns inference and result routing. |
| Coverage | Reuse disjoint partition construction; separate geometric screening from scientifically validated matching. Do not disable truth-status checks by fabricating validation. |

Do not loosen `NOVO.config` to accept arbitrary roots, overwrite NOVO defaults with NCEMS model scope, or migrate every historical script. Shared changes are limited to explicit interfaces needed by both studies: encoder descriptions/cache keys, non-mandatory scientific audits, and optional namespacing where needed. Add regression tests around them.

## 4. Configuration, identities and output contracts

### 4.1 NCEMS configuration

Implement `NCEMS.config.load_config(path, project_root=None)` and `validate_config(config, stage)` independently of NOVO's path rules. Permit JSON-formatted YAML for consistency with the repository. Resolve roots from explicit project_root or the ancestor containing `notebooks-NCEMS/` and `src/`. Validate paths after resolving symlinks and reject traversal.

Required fixed defaults:

```yaml
schema_version: ncems_run_v1
study: NCEMS
call_id: ncems_pooled
models: [gpt-5.6-sol, claude-opus-5-5, gemini-4-carbon]
proposal_conditions: [G-independent, G-sequential-different, G-persona]
review_conditions: [R-independent, R-focus-diverse, R-persona]
enabled_proposal_conditions: [G-independent, G-sequential-different, G-persona]
enabled_review_conditions: [R-independent, R-focus-diverse, R-persona]
source_root: data/NCEMS-data
prepared_root: data/NCEMS-data/prepared
generated_root: data/NCEMS-data/generated
embedding_root: data/NCEMS-data/embeddings
results_root: results/NCEMS
prompt_root: prompts/ncems/v2_sequential_reviews
replicate_count: 1
runtime:
  max_attempts_per_job: 1
  automatic_model_fallback: false
  automatic_standard_fallback: false
  per_attempt_timeout_seconds: null
  budget_policy: null
execution:
  independent_proposals: provider_batch
  persona_proposals: provider_batch
  sequential_proposals: standard
  independent_reviews: provider_batch
  persona_reviews: provider_batch
  focus_diverse_reviews: standard
  measurements: google_batch
measurement_models:
  extract-components: gemini-3.8-flash
  extract-review-claims: gemini-3.8-flash
measurement_validation_version: novo_measurement_validation_v2
measurement_acceptance_policy: accept_all_returned_v1
review_mapping_mode: optional
scientific_audit_required: false
analysis:
  primary_representation: scientific_abstract_v1
  component_representation: extracted_provisional
  review_representation: appraisal_provisional
  primary_encoder: biolinkbert
  robustness_encoders: [specter2]
  primary_family_size: 9
  primary_correction: holm
  inference_policy: descriptive_v1
```

One replicate is the initial workload default, not a power claim or proof that chain variability is estimable. Copy the complete current compact-memory policy into a frozen NCEMS config, not a dynamic reference to mutable NOVO defaults: version `compact_random_predecessors_v2`, max memory 20, seed 20261120, 150–250 words, 6,000-byte title/card bound. Do not include the superseded `max_proposals=20` generation cap.

Provider settings begin with the agreed 32,768 output-token allowance and medium provider-specific reasoning/effort/thinking. Reject unsupported settings and aliases. Readiness needs verified account/model access and compatibility on the selected transport; metadata support is not evidence that an account can use it. Do not invent monetary budgets or model/tokenizer revision hashes. A config can validate offline while separately reporting unresolved live bounds or encoder revisions.

Batch grouping limits, standard-request timeout, batch completion policy, polling intervals, wall-time/submission/token caps and exact prices belong in frozen runtime/cost metadata. A standard transport timeout is not the lifetime of a provider batch. SDK network retries must not multiply logical attempts without the ledger knowing.

### 4.2 Stable IDs and paths

- Human proposal UID: `ncems:human:{cohort}:{source_proposal_id}`; analytical call stays `ncems_pooled`. Never pool by bare numeric proposal ID.
- Human review UID: `ncems:review:{source_file_hash}:{sheet}:{source_row}` plus a stable source-reviewer ID only when supported. Preserve an ID crosswalk; changing source files creates a new snapshot.
- AI logical identity: dataset/run, task, call, exact model, condition, replicate, target and one-based slot. Hash to a filesystem-safe `ncems-...` job key; transport IDs map to attempts, not arbitrary output order.
- Measurement deduplication key: source UID/hash + stage + exact measurement model/settings + prompt/schema + mapping-context hash/policy. A given human source is not scheduled anew for each AI condition/model.
- New run: `data/NCEMS-data/generated/{run_id}/`, with `runtime/`, `tables/`, `measurements/`, immutable attempt payloads and batch registry. Each measurement subrun has its own durable store referenced by the trial registry.
- Prepared records: `data/NCEMS-data/prepared/{analysis_version}/`; embeddings: `.../embeddings/{analysis_version}/{encoder_key}/`; results: `results/NCEMS/{run_id}/{analysis_version}/{encoder_key}/`.

Freeze exact source/prompt/config/assignment/code/environment hashes before dispatch. Record dirty-code content hashes when a clean commit is unavailable. New scientific inputs require a new run/version; run resume never selects “latest” files. Derived results can be rebuilt deterministically under an explicit analysis version without replacing immutable responses.

### 4.3 Minimum normalized records

| Record | Required fields beyond schema/version |
|---|---|
| Proposal | `proposal_uid`, `dataset`, `call_id`, `cohort`, `source_id`, `source_hash`, immutable `source_sections`, `admissible_dossier`, eligibility/reasons; identity/outcomes separate |
| Review | `review_uid`, `proposal_uid`, source file/sheet/row, reviewer ID or unknown, `review_sections`, criterion scores, overall score, eligibility, source hash |
| Panel | target UID, `human_review_ids`, `R_i_text`, `R_i_score`, scored-review IDs, origin/model/condition/replicate, scheduled/selected AI IDs |
| Persona | sanitized expertise/evidence payload; separate assignment with target/slot, profile ID, provenance, explicit no-cutoff policy and supported/synthetic role |
| Measurement | source UID/hash, stage, prompt/model/settings, immutable response reference, acceptance policy, warnings, component/abstract/appraisal/mapping availability and unverified scientific status |
| Representation | source/sample UID, target UID for reviews, representation/component/stance, text or null, presence reason, measurement hash, source sections/hash, encoder key |
| Embedding | vector/null, token/chunk trace, descriptor/cache hash, finite/unit-norm checks, representation provenance; scientific audit status never fabricated |
| Metric result | task/model/condition/replicate/encoder/representation/component/stance, metric ID/formula version, native/present/matched counts, exact support IDs/hash, values/effect, inference/interval type, null p-values where unsupported |

Store human sources once; join them into comparisons by reference. Keep sample UID versus review target UID distinct. A nonexistent representation is `unresolved`/`failure` with null vector, not a synthetic absent hypothesis. `not_applicable` is distinct from absent. A returned empty appraisal list means no extracted appraisal; an unreturned record means unavailable measurement.

## 5. Input, persona and scored-review migration

### 5.1 Ingest current NCEMS sources

Implement `ingest_sources(config) -> ManifestBundle` in `NCEMS.ingest`:

1. Load explicit source paths from `sources_v1.json`. Parse both proposal JSONs and workbook `Sheet1` records; never use the prepared legacy masters as authoritative new sources.
2. Preserve every raw record and hash. Construct namespaced IDs and one analytical-call record with N_c=23, retaining y1/y2 and original deadlines separately. Compare instructions and register the user-approved pooled-call definition; do not pretend the original submission dates were identical.
3. Define immutable scientific sections from `full_draft` and the supplied abstract, with a deterministic documented rule for an abstract already contained in the full draft. Preserve field-to-section provenance and any excluded duplicate representation. Do not concatenate outcome/author metadata into science text.
4. Map each review to a proposal by cohort + normalized source ID, not title similarity. Preserve every record/version; flag ambiguous duplicate reviewer/target records for explicit resolution rather than silently dropping identical scientific comments.
5. Compute R_i from distinct eligible substantive human reviews, score eligibility independently. Compare observed totals with 23/85 and emit differences/reasons. Eligibility changes require an explicit manifest, not a hidden schedule shrink.
6. Export `calls.jsonl`, `proposals.jsonl`, `human_reviews.jsonl`, `review_panels.jsonl`, `outcomes.jsonl`, `source_manifest.json`, `eligibility.json` and `source_id_crosswalk.json` under the new prepared version.

**Input checks:** all review target joins resolve, source row conservation holds, IDs are unique, exactly one analytical call exists, and scientific model-visible payloads omit funding/ranking/authorship metadata. Do not log full confidential texts in terminal/notebook test output.

### 5.2 NCEMS review form remains scored

Implement a new pure `build_review_sections(row)` rather than calling the old score-bearing text builder. The observed form includes:

| Human field family | Text sent to P10 | Numeric analysis field |
|---|---|---|
| `scientific_merit_and_innovation_*` | `..._justification` with criterion context | `..._score` |
| `feasibility_*` | `feasibility_justification` | `feasibility_score` |
| `data_sources_and_limitations_*` | `..._justification` | `..._score` |
| `open_science_compliance_*` | `..._justification` | `..._score` |
| `overall_rating_*` | `overall_rating_summary` | `overall_rating_score` |

The raw form is preserved unchanged. P10 sections may have criterion names as source context, but do not synthesize `Score: 4`, `Not provided`, or numeric score boilerplate into their text. Do not strip scientific numbers already present in a justification. Keep headings and assigned focus labels out of the final appraisal embedding string unless part of substantive returned appraisal text.

AI P08/P09/P13 must return the same required NCEMS criteria and justifications plus the overall assessment and score. Use the shared response schema `criterion_scores[{criterion_id, score, rationale}]`, `assessment_text`, `overall_score`, `score_unavailable_reason`, `dossier_limitations`, with an NCEMS export mapping to the human criterion names. P10 receives all substantive criterion rationales and overall narrative, not just `assessment_text`; human and AI input selection must be symmetric. Do not require the AI to repeat the same judgment in each field.

Read numerical allowed values, favorable direction, subcriteria and any required weights from verifiable NCEMS source material. If anchors are not present, report a specific unresolved rubric field before the scored live request; do not copy NOVO's global “numeric scoring unavailable” text, invent weights, or silently turn all scores null. Genuine unrateable cases follow the verified rubric's policy with a reason. Textual review eligibility remains separate from scoring.

### 5.3 Packet, personas and review-chain policy

`NCEMS.call_packet.build_packet(...)` creates one checked packet with source quotations and distinguishes archival requirements from study-defined format rules. Never mark guessed content as checked. Existing NCEMS templates may document interpretation but are not automatically authoritative sources of historical requirements.

`NCEMS.personas.prepare(...)` adapts the 23 existing team cards using an allowlist of supported expertise/publication evidence. Remove submitted proposal titles, target IDs, funding and raw administrative linkage from rendered payloads. Record available identity/publication provenance locally; dates are optional metadata and no scientific audit is required. Never invent full ISO dates from a year.

By explicit user decision, NCEMS has no publication-date or cohort-deadline cutoff for personas. Do not require dates, filter later papers, or label undated evidence inadmissible. Preserve supplied dates only as metadata without inventing dates or claiming pre-deadline knowledge. Keep publication-supported expertise, payload sanitization, distinct profile assignments and target-team self-review exclusion. This changes NCEMS only; NOVO's persona policy is unaffected.

For R-persona, the currently inspected cards describe applicant teams, not demonstrated historical assessors. Preserve the existing synthetic-expertise interpretation unless actual reviewer evidence is supplied; exclude the target's own team card and choose R_i distinct eligible profiles deterministically. Same assignment across models. Do not claim reconstructed human reviewers or infer their identities.

Build `persona_assignments.json` with exact slots and saved seeds. R-focus-diverse no longer consumes preassigned focuses; retain an empty compatibility focus-assignment artifact if needed. Each review chain has its own target/model/replicate identity and dynamically chooses later focuses from the preceding review context. A missing supported persona blocks that persona slot/cell, not the independent experiment; keep persona enabled in the design.

## 6. One-pass prompts and schedules

Create a frozen NCEMS prompt bundle adapted from NOVO's current templates, with hashes, variables, schema versions and provenance. P01/P02/P03 retain scientific coherence and anti-fabrication instructions. Remove the study-format bundle's blanket unavailability of numeric scoring when building NCEMS review prompts. P05/P10 retain the current content-preservation and optional-mapping semantics.

Required rendering checks:

- P01 contains no idea-generation/expansion stage, applicant submission, previous output or review/outcome information.
- P02 inherits P01 and changes only supported expertise context.
- P03 inherits the same output contract and adds sampled prior summaries and substantive differentiation instructions; no ranking or revision of earlier outputs.
- All proposal outputs include complete `sections`, `title` and `memory_summary`, with the current eight-opening-word exact source anchor. Define which first nonempty scientific section supplies the anchor; persist that section ID.
- P08/P09/P13 use the same scored NCEMS form, rubric, dossier, length/settings and source-selection policy. P09 adds expertise only. The first R-focus-diverse slot uses a fresh P08 request; later slots use P13 with all preceding complete reviews, asking for a distinct scientific evaluation focus while retaining the same form and independently justified scores.
- P05/P10 prompts never receive outcomes or source-origin/model/condition labels. Their context is source science/review text plus optional mapping evidence only.
- P04/P06/P07/P11/P14 have no active scheduling path. Do not retain obsolete stages simply because prompt files exist elsewhere.

Implement `NCEMS.generation.plan(config, bundle) -> {jobs, blocked, counts}`. Reuse the common job/request schema and validators, but make NCEMS scheduling explicit. Proposal slots 1..23 exist for every model/G condition; review slots 1..R_i exist for every model/R condition/target. Keep native/scheduled/accepted counts distinct.

For sequential proposal chains, slot 1 is its own independent P01 draw, not copied from G-independent. Depend on all predecessor slots so a failed predecessor blocks every descendant. At execution, use the existing seeded memory selection and validate selected summaries/hashes; supply at most 20 histories but preserve the complete dependency prefix. Record chain ID, slot, history IDs and per-step seed. Route by **condition**, not prompt ID: sequential slot 1 is standard even though it uses P01.

For R-focus-diverse, freeze `full_prior_reviews_v1` and `prompts/ncems/v2_sequential_reviews`. Slot 1 uses fresh P08; subsequent P13 requests receive all earlier complete reviews in chronological order, including scores and rationales, and return a nonempty `evaluation_focus` metadata string. No predetermined focus roster or semantic audit gate is used. Depend on all earlier slots, block descendants after failure, persist exact rendered-context hashes, and keep histories separate for each target/model/replicate. Route every slot through standard execution, including P08 seeds. Do not truncate history to fit a context budget; block and report an oversized request. Keep original `v1` prompt files for historical interpretation.

Completion checks must distinguish a complete set from an accepted prefix or partial persona cohort. Never generate extra proposals because the first ones repeat, appear weak or fail a diversity target.

## 7. Batch and standard execution

### 7.1 Provider routing

| Requests | Provider endpoint/transport | Scope |
|---|---|---|
| GPT independent/persona proposals and independent/persona GPT reviews | OpenAI Batch with `/v1/responses` requests | `gpt-5.6-sol` |
| Claude independent/persona proposals and independent/persona Claude reviews | Anthropic Message Batches | `claude-opus-5-5` |
| Gemini independent/persona proposals and independent/persona Gemini reviews | Google Batch `generateContent` | `gemini-4-carbon` |
| Every sequential proposal and R-focus-diverse review slot | Existing standard provider adapter | All three generation models |
| All P05/P10 requests | Google Batch `generateContent` | `gemini-3.8-flash`, regardless of source model |

The selected models document Batch support, but account access and wire compatibility still need checks. Batch services advertise approximately half standard token pricing; actual tokens, failures, promotions and caching affect total cost. This does not imply an exact dollar budget. Sources checked November 23, 2026: [OpenAI Batch](https://developers.openai.com/api/docs/guides/batch), [GPT-5.6 Sol](https://developers.openai.com/api/docs/models/gpt-5.6-sol), [Claude Message Batches](https://platform.claude.com/docs/en/build-with-claude/batch-processing), [Google Batch](https://aistudio.google.com/docs/batch-api), [Gemini Carbon](https://aistudio.google.com/docs/models/gemini-4-carbon), [Gemini Flash](https://aistudio.google.com/docs/models/gemini-3.8-flash). Recheck SDK payload contracts when implementing.

Batch is transport, not a scientific condition: each record is a separate request with independent context. Never ask for 23 proposals in one prompt to obtain a discount. Sequential generation remains standard by explicit user decision, so no dependent batch-round coordinator is required.

### 7.2 Concrete transport interface

Implement provider-specific adapters behind:

```python
build_payload(request, attempt_key) -> ProviderRequest
submit_batch(payloads, submission_identity) -> ProviderBatchHandle
retrieve_batch(handle) -> ProviderBatchStatus
read_results(handle) -> iterable[NormalizedResult]
```

`NormalizedResult` contains attempt key, provider request ID, requested/returned model, raw scientific response, provider envelope, finish reason, usage including reasoning tokens where available, error/refusal status and execution mode. Keep input, output and cached/reasoning accounting distinct where the provider supplies them.

- **OpenAI:** create JSONL rows containing `custom_id`, POST `/v1/responses`, and the same supported request body as the standard adapter. Upload with the batch file purpose, create a batch with an explicit supported completion window, retain input/output/error file IDs. Parse `response.body.output` content blocks for `output_text`; do not assume a convenience SDK `output_text` property exists in downloaded JSON. Normalize per-line HTTP errors and incomplete/refusal results.
- **Claude:** use `client.messages.batches.create` with `{custom_id, params}` rows; retrieve status and stream results by custom ID. Normalize `succeeded`, `errored`, `canceled`, `expired`, message stop reason, text blocks and usage. Keep identical scientific prompts and supported effort settings. Download results promptly within the documented retention period.
- **Google:** reuse checked `NOVO.gemini_batch.payload/normalize` behavior and existing durable submission/polling logic where possible. Do not use the synchronous Interactions request body for Batch. Partition large requests below provider byte/queue limits instead of trimming source text.

Group batches by provider/model/endpoint and frozen request configuration. Never depend on response order. Use short safe attempt keys and retain their complete logical-ID mapping locally. Imports are idempotent; duplicate/unexpected/missing keys yield a reconciliation status rather than positional guesses.

### 7.3 Durable state and failure semantics

Before a remote create request, persist submission intent, request payload hash, reserved attempt IDs and budget reservation under the run. Then persist provider batch ID/handle. An uncertain creation outcome is `needs_reconciliation`; do not automatically submit another batch. Polling is read/retrieve work, not a new generation attempt.

Maintain a registry keyed by local batch ID with provider/model, request identities, input hash, timestamps, provider handle, state, raw status/result hashes and import status. Integrate batch status with `JobStore`; distinguish submitted-awaiting-result from a crashed standard worker. Do not let standard lease recovery reopen pending batch jobs.

Use one store coordinator lock and route-specific job selection: standard execution can claim only G-sequential-different or R-focus-diverse jobs; batch execution can claim only batch-eligible jobs. If the existing Runner/Gemini Batch API cannot express this filter safely, add an explicit claim predicate/route parameter with backward-compatible defaults and test it. Do not alter frozen job specs to achieve filtering. Batch/standard coordinators may interleave safely under the lock, but never dispatch the same slot twice.

Keep transport expiration, provider refusal, truncation, malformed JSON and schema failure distinct. Generation retains one attempt and no refill; deterministic JSON repair may recover the saved response without a new request. Batch completion does not imply every item succeeded. Preserve successfully returned items even when the batch is partially failed. Never silently fall back to standard-price requests after a batch error.

Expose `status`, `batch submit`, `batch poll`, `run-standard`, `reconcile` and `export` as separate operations. A bounded `advance` command may poll existing batches, import completed results, submit ready batch work and advance standard chains, with frozen budgets and stop reasons. It must survive restarting the local process and must not require an open notebook. Do not add a recurring app automation to watch this run.

## 8. Measurement acceptance and removal of audit prerequisites

Implement `NCEMS.measurement.plan_sources/plan_jobs/import_results/build_views`. P05 input is each full human/accepted AI proposal once per source/measurement identity. P10 input is each full human/accepted AI review's substantive form sections once. Optional component context can enrich mapping; P10 must still schedule without it. If mapping context changes, give that mapping measurement a separate version rather than silently rerunning basic claims.

P05 returns complete component inventories plus the 300–450-word soft-target abstract in one request. Preserve all aims/links, supplementary scientific details, quotations, abstract inclusion/omission references and warnings. P10 preserves substantive claims, stance and labels. Build whole appraisal text once per claim in stable order; multi-component claims may appear in multiple component views but do not multiply reviewer weight or duplicate the claim in the whole view.

### Required cross-study changes

1. **`src/NOVO/panel_analysis.py`:** remove the unconditional `audited is True` rejection from normal `validate_embedding_records`. Keep UID uniqueness, source/encoder provenance, finite/nonzero vectors, dimensional consistency and explicit presence-state checks. Expose scientific status as metadata, not normal inclusion eligibility. Do not write `audited=True` to bypass the old check.
2. **`src/NOVO/measurement_pipeline.py`:** make external scientific validation non-required for the active extraction/abstract/appraisal representations. An explicit historical strict-policy option may remain for reproducing a historical subset, but new NCEMS/NOVO defaults cannot request it. Preserve original verification records and never turn structural warnings into external-validation success.
3. **Both studies' callers:** remove active `require_scientific_validation=True`/audited-flag gates from preparation and panel paths. Update configs/notebook text so neither implies a scientific audit must be supplied before ordinary diversity analysis. Do not enable P06/P07 or expert validation-packet generation as a prerequisite.
4. **Acceptance:** use existing `measurement_acceptance.accept_payload/accept_response` and representation availability fields where compatible. Preserve original responses and local repairs. Structural/source warning flags are non-gating under the selected accept-all policy. If text cannot be parsed or is actually absent, record missing rather than manufacture it.
5. **Claims:** skip external scientific audits for now. Consequently, source-linked component/appraisal diversity and geometric coverage can run, while independently validated scientific accuracy/quality endpoints remain unavailable. Do not relabel automated matching as scientific truth or use a fake validation flag to enter `calibrated_omission`'s scientifically validated path.

Current human/AI review scores remain fully available for numeric analyses. Their exclusion from P10's narrative input is a measurement-selection rule, not a change to the NCEMS review form.

Required test: an accepted, unverified P05/P10 record with substantive returned text reaches embedding and panel metrics with `audited=False` or no audited field, while zero/NaN vectors, mismatched target/source identities and missing text remain correctly rejected or unavailable. Verify this through **both** NCEMS and NOVO entry points.

## 9. Embeddings, preparation and SPECTER2 in both studies

### 9.1 Encoder interface and cache identity

Provide a shared factory `study_embeddings.factory.create_encoder(spec, local_files_only=True)` returning an object with:

```python
descriptor() -> dict  # model/tokenizer/adapter revisions, pooling, chunks, normalization, input policy
embed(text, *, representation, extraction_version, component,
      content_tokens, overlap) -> dict  # vector, tokens, chunks, status, cache/descriptor metadata
```

BioLinkBERT wraps the current `PinnedEncoder`. SPECTER2 uses a new adapter-aware class and supported package environment. No network on import. Resolve immutable weights/tokenizer/adapter revisions in an explicit environment preparation step; do not use floating `main` in a frozen run.

Modify `NOVO.measurement_pipeline.embed_records` to obtain encoder identity from its descriptor rather than hardcoded `assigned_token_weighted_mean_l2`. Include model/tokenizer/adapter IDs and revisions, pooling, input selection, chunk size/overlap, special-token policy, normalization, source/text hashes and extraction/acceptance version. Use a new cache schema for descriptor-based encoding. Existing v1 BioLinkBERT caches remain readable through their historical path; never reinterpret or overwrite them as SPECTER2. Extend result provenance and compatible panel validators to include the adapter and descriptor hash.

Test that changing **only** the adapter revision, pooling or input policy changes the key. Different encoders may have different vector dimensions; compare their results after separate analyses, never stack the vectors together. Partition records by encoder before panel construction; the old duplicate-key check lacks an encoder dimension.

### 9.2 Encoding policies

**BioLinkBERT:** 448 content tokens, 64-token overlap, each source token assigned once for mean pooling, weighted aggregation and L2 normalization. Exclude special/padding tokens. Preserve coverage trace and reject prefix truncation.

**SPECTER2:** load `allenai/specter2_base` plus active `allenai/specter2` proximity adapter. Use each chunk's first-token representation, aggregate with newly covered content-token weights, then L2-normalize. Use the same scientific input fields as the primary branch for the main encoder comparison; do not add titles only to one encoder. Label the long-input chunk aggregation as a study extension, not native token-mean SPECTER2. A title-plus-abstract variant, if implemented, is a separately named sensitivity. Preserve source coverage even though CLS overlap weighting is not token-exact additive evidence. The native model-specific approach is documented in the [SPECTER2 repository](https://github.com/allenai/SPECTER2).

Absent components return null vectors with reasons. Avoid placeholder strings. A component view aggregates substantive items once per proposal; a review component/stance view aggregates claims once per reviewer. Whole abstract text comes from P05; no reconstruction of component inventories from that abstract.

### 9.3 Preparation and NOVO integration

Implement `NCEMS.prepare.proposals/reviews` producing explicit masters, representation rows, presence/attention counts, embeddings/distances and native/available panel registries. Verify input order, sample/target joins and complete expected-member lists including failed scheduled AI slots. Do not require the old fixed master sizes 92/430; 92/340 are complete-yield illustrations only.

For NOVO, add an explicit `--encoder`/encoder-config path to the supported embedding CLI and `notebooks-NOVO/01a_prepare_proposals.ipynb` / `01b_prepare_reviews.ipynb`. Add `scripts/novo/embed_representation_branch.py` accepting an explicit existing measurement/representation manifest and a new analysis destination. Do not rerun NOVO generation/P05/P10 just to change encoders. Update NOVO facet notebooks `02`/`03`, synthesis `04` and figure `05` selection so they can consume both branches without assuming BioLinkBERT or audited=True. Historical frozen workflow scripts retain their original encoder unless explicitly invoked with a new versioned branch.

Re-encode literature under the corresponding encoder when computing literature-relative metrics. Freeze corpus membership and literature-only map construction; do not reuse old BioLinkBERT distances with new proposal vectors. If optional literature assets are unavailable, emit explicit unsupported domain rows while continuing proposal/review facets.

## 10. Analysis implementation and inferential boundaries

### 10.1 Metric registry

Implement `NCEMS.facets.compute(...)` with explicit metric IDs and support/reference policies. Reuse pure functions instead of old path-bound analysis orchestration.

| Endpoint | Existing computation to reuse | Required wrapper behavior |
|---|---|---|
| Spread | `diversity_facets.mean_pairwise` / NOVO `set_metrics` | n>=2; matched sets; signed log AI/human ratio where positive |
| Vendi q=1 | `diversity_facets.vendi_scores` / NOVO `set_metrics` | Kernel/eigenvalue numerical checks; no literal idea-count label |
| Evenness | `ripley_K`, `ripley_excess_area` and inspected legacy null construction | Freeze radii and same-size reference draws; implement integrated close-neighbor excess. Do not rename a Vendi slope to this endpoint. |
| Geometry | `coverage_density`, `loo_self_coverage`, cosine neighbors | Explicit neighborhood k/support/reference; descriptive geometry distinct from scientific equivalence |
| Displacement | `mmd2_rbf`, `wasserstein_ot` | Explicit bandwidth and solver/support metadata; do not force ratio effect |
| Dimensionality | `participation_ratio`, `effective_rank` | Diagnostic status, correct support |
| Simpson | `simpson_similarity`, `simpson_categorical` | Separate embedding and categorical quantities |
| Domain/MeSH | `region_coverage`, `mesh_coverage` | Compatible encoder/corpus/map and matched-size occupancy |

Freeze support minimums in `analysis_v1.yaml`; use n>=2 for spread/Vendi and at least k+1 for k-neighbor quantities, with explicit additional stability policies. Do not return zeros for unsupported cells. Preserve primary/secondary flags and metric formula versions.

### 10.2 Presence, panels and direct contrasts

Implement presence over all eligible proposals and attention over all eligible reviews/panels, with separate present/absent/not-applicable/unresolved/failure counts. Conditional facets use substantive vectors and `min(human_present, ai_present)` without-replacement matching. Save draw membership and seeds; no replacement bootstrap inside diversity sets.

For reviews, compute metrics per human target and model/R condition, matching the number of contributing reviews for the selected component/stance. Aggregate supported target effects equally. Preserve target-specific R_i and actual component support. No independent observation per claim. Common-support contrasts use the same target/sample support across the compared dimensions/conditions, not two independently selected subsets.

Add direct outputs for sequential/persona minus independent proposal effects, focus/persona minus independent review effects, component differences and weakness-versus-strength differences. Residual human gaps are separate outputs. For components with different presence, export both presence-conditioned and common-support versions.

Per-model results lead. Optional pooled portfolios declare mixture and matched total n; all successful outputs mixed in whatever proportions happened to survive is not a stable intervention contrast. No new model-ranking hypothesis is inferred from legacy gradient files.

### 10.3 Concrete inference policy API

Implement `NCEMS.inference.evaluate(metric_rows, policy, support_registry)`. Every output includes `status`, `estimand`, `method`, `unit`, `null`, `assumptions`, `p_value`, `interval`, `interval_type`, seed/draw count and the support hash.

- `descriptive_v1` is the runnable initial default: observed effects and explicitly labeled matched-without-replacement sensitivity distributions; no p-values or population-confidence labels. This permits a complete honest local pipeline with the current one-call/one-replicate design.
- Implement policy validation and documented optional single-call methods only where their assumptions are supplied and tested. A permutation method requires an explicit exchangeability declaration and unit; it is not automatically a causal test. Repeated-reviewer dependence needs a recorded policy/identity-availability flag. Do not assume target-level independence merely because there are 23 targets.
- Sequential proposal inference cannot permute individual slots. With one realized chain, report descriptive condition contrasts and `between_chain_variance_unavailable`. Additional independent chain replicates require a new frozen workload, not a silent increase.
- Apply Holm to the declared nine primary endpoint/model cells only after their p-values are legitimately produced; preserve unavailable cells and family size. Named secondary families use BH. Do not call NOVO's family bootstrap with y1/y2 masquerading as independent calls.
- Test paired differences directly. Undefined/zero metrics have explicit support status and a predeclared difference-based alternative; no arbitrary epsilon.

This milestone is complete when the descriptive route, explicit inference contracts and supported methods are implemented/tested and unresolved scientific assumptions are reported. It is not complete if arbitrary p-values are inserted to fill a figure, nor must unrelated generation/embedding code wait for those assumptions.

### 10.4 Coverage, scores and synthesis

`NCEMS.coverage` builds disjoint human C/H/T partitions, equal-sized human H and AI A reference pools, peripherality from C and target-level AI-minus-human omission. Store partition identities and threshold provenance. Geometric matching can run under explicit exploratory/calibration settings without an external audit. Return `matching_status=geometric_screening_unvalidated`. A scientifically validated linked-contribution claim still requires actual reference evidence; skip that endpoint with a reason if absent. Missing comparisons do not become misses. One candidate must preserve linked relationships; do not assemble a match across several candidates.

`NCEMS.outcomes` uses preserved numeric scores with verified favorable direction, matched scored targets/panels, explicit both-class support for AUC, and paired human/AI contrasts where supported. Reuse pure functions from `decision_outcome.py` after inspecting sample assumptions. Do not put score digits into appraisal vectors. Label funding/rank analyses exploratory and institution-dependent.

`NCEMS.synthesis` integrates new result tables, eligibility/yield, presence/attention, direct contrasts, compatible literature summaries and encoder robustness. It must never read a fallback legacy result to fill an unsupported new cell. Write result manifests with input hashes and terminal/interim status. Partial outputs can be useful, but must show exact available denominators.

## 11. Notebook-by-notebook edit instructions

Use a shared bootstrap from `NCEMS.notebook.load_context(config_path, run_id=None, analysis_version=None)`. It resolves the root from both the repository and `notebooks-NCEMS/`, prints concise stage readiness, and exposes explicit manifests. Notebook parameter cells contain config/run/analysis/encoder selections, not separate model lists that drift from configuration. Read-only inspection is default; provider work is displayed as explicit CLI commands.

Cell numbers below are zero-based positions observed during planning; locate by source/heading before editing because cells may move. Rewrite stale markdown and clear obsolete execution outputs/counts without clearing user-added unrelated work. Preserve valid notebook metadata.

| Notebook | Existing code to replace | Target calls, outputs and checks |
|---|---|---|
| `00a_gen_proposals.ipynb` | Cell 1 old conditions/models; cell 2 flat imports; cells 6/7 Pass A/Pass B | `load_context`, `generation.plan`, prompt previews and standard/batch command display. Show 207 planned slots, all three models/G conditions, persona blockers and sequential ancestry. No live calls in Run All. |
| `00b_gen_reviews.ipynb` | Cell 1 fixed five; cell 2 old registry/roster; cell 5 old execution | Load frozen panel manifest, render scored NCEMS P08/P09/P13 previews, show R_i and score eligibility separately, native sequential-focus/persona schedules and standard/Batch commands. |
| `00c_rephrase.ipynb` | Cells 1–5 old latest-file selection and rephrase calls | Title “Scientific components and review appraisals”; build/deduplicate P05/P10 inputs, preview extraction, display Batch/status commands and returned-record availability. No mandatory audit or P07. |
| `01a_prepare_proposal_for_analysis.ipynb` | Cell 1 old branches, cell 3 legacy literature defaults, cell 4 CLS embeddings, old subsample cache | `prepare.proposals` with explicit measurement manifest and encoder registry; whole abstract/components, missingness, complete coverage, both encoders and compatible optional literature. |
| `01b_prepare_review_for_analysis.ipynb` | Old 345/15/430 assumptions, rephrased-section readers and token-limited embeddings | `prepare.reviews`; P10 views with score-free text and criterion context, one vector per review/view, R_i registries, separate score panels, both encoders. |
| `02_facets_proposals.ipynb` | `CONFIG` legacy conditions/branches, `proposal_comparison` path loader, fixed n23 assumptions | `facets`/`inference` services; presence, complete metric registry, conditional/common support, direct G contrasts and encoder-separated exports. |
| `03_facets_reviews.ipynb` | Legacy exact-five reservoir, old sentence-claim extraction, inline outcome assumptions | Native panels, attention, appraisals/stance, paired R/field contrasts, current P10 claims, scores/outcomes and both encoders. No duplicate P10 generation from this notebook. |
| `04_synthesis.ipynb` | Legacy condition markers/paths, stale “display only” assertion and hardcoded builders | `synthesis.build` and `coverage`; one-call semantics, yield, direct contrasts, supported calibrated geometry and encoder robustness. |
| `05_build_production_figures.ipynb` | Old four-figure assumptions and `results/figures/production` destination | `figures.build`; new design, whole/component, coverage and review figures plus scores/encoder supplements; explicit unsupported panels and versioned output paths. |

Update `README.md` and active links to the renamed directory. In `analysis_plan_NCEMS.md`, use `notebooks-NCEMS/` for active implementation. Historical records may mention former paths when clearly historical. `configs/pipeline_conditions.json` and `src/run_condition.py` refer to an older template workflow: identify them as legacy and prevent new notebooks from importing them; do not silently repurpose their old condition names.

## 12. CLI contract and runbook

Implement `python -m NCEMS` and make `scripts/ncems/run_pipeline.py` a thin delegate. The following command names/flags are part of the intended interface; document actual outputs in `src/NCEMS/README.md` when implemented. All relative input paths resolve from the repository root.

```bash
# Offline preparation and schedule inspection
PYTHONPATH=src python3 -m NCEMS ingest --config configs/ncems/defaults_v1.yaml
PYTHONPATH=src python3 -m NCEMS preflight --config configs/ncems/defaults_v1.yaml --offline
PYTHONPATH=src python3 -m NCEMS plan --config configs/ncems/pilot_v1.yaml --dry-run
PYTHONPATH=src python3 -m NCEMS freeze --config configs/ncems/pilot_v1.yaml

# Explicit provider execution after a concrete run is frozen
PYTHONPATH=src python3 -m NCEMS batch submit --run RUN_ID --provider openai --max-jobs 10 --live
PYTHONPATH=src python3 -m NCEMS batch submit --run RUN_ID --provider anthropic --max-jobs 10 --live
PYTHONPATH=src python3 -m NCEMS batch submit --run RUN_ID --provider google --max-jobs 10 --live
PYTHONPATH=src python3 -m NCEMS batch poll --run RUN_ID --provider all --live
PYTHONPATH=src python3 -m NCEMS run-standard --run RUN_ID --condition G-sequential-different --max-jobs 3 --live
PYTHONPATH=src python3 -m NCEMS status --run RUN_ID
PYTHONPATH=src python3 -m NCEMS export --run RUN_ID

# Measurement planning is separate from dispatch
PYTHONPATH=src python3 -m NCEMS measure --run RUN_ID --stage P05 --dry-run
PYTHONPATH=src python3 -m NCEMS measure --run RUN_ID --stage P05 --freeze
PYTHONPATH=src python3 -m NCEMS measure --run RUN_ID --stage P10 --freeze
# Measure prints the explicit measurement subrun IDs; submit/poll those with Google Batch.

# Local representations, analysis and figures
PYTHONPATH=src python3 -m NCEMS prepare --run RUN_ID --analysis ANALYSIS_ID --task proposals --encoder biolinkbert
PYTHONPATH=src python3 -m NCEMS prepare --run RUN_ID --analysis ANALYSIS_ID --task reviews --encoder specter2
PYTHONPATH=src python3 -m NCEMS analyze --run RUN_ID --analysis ANALYSIS_ID --task all --encoder all
PYTHONPATH=src python3 -m NCEMS synthesize --run RUN_ID --analysis ANALYSIS_ID
PYTHONPATH=src python3 -m NCEMS figures --run RUN_ID --analysis ANALYSIS_ID
PYTHONPATH=src python3 scripts/ncems/check_contracts.py --run RUN_ID --analysis ANALYSIS_ID
```

`RUN_ID`/`ANALYSIS_ID` are documented placeholders, not literal IDs. Prepare both tasks under both encoders before `--encoder all`; missing branches return explicit pending status. Run manifest/config identity determines model/settings; CLI filters do not rewrite frozen scientific scope. Freeze is a local mutation, not provider submission. `--live` is never inferred from the presence of credentials.

Preflight returns machine-readable `ready`, `blocked_stages`, `unresolved_inputs`, planned counts and exact paths. Examples of legitimate input blockers are missing rubric anchors for required scores, unavailable persona evidence, unpinned encoder revisions or unfrozen monetary/token bounds. They do not erase planned conditions or trigger fallbacks. Routine technical checks need no separate scientific-audit signoff.

## 13. Ordered milestones and acceptance criteria

| Milestone | Concrete edits / deliverables | Completion evidence |
|---|---|---|
| **M0 — Baseline and package** | Record Git/source/notebook inventory; create NCEMS config/path/contracts/bootstrap/CLI package and NCEMS directories | Root resolution works from both directories; no writes to NOVO or legacy outputs; offline imports need no credentials |
| **M1 — Sources and scored form** | Ingest JSON/workbooks, ID crosswalk, one-call manifest, R_i, scores/outcomes, NCEMS packet and safe review sections | Real source inventory reconciles or reports exact exceptions; fixture scores preserved but not injected into P10 text; same scientific justification fields selected for both origins |
| **M2 — Personas, focus and prompts** | Sanitized per-slot expertise, no-cutoff provenance, sequential review contexts, hashed P01/02/03/05/08/09/10/13 bundle | Leakage checks; same assignments across models; all G/R conditions enabled; NCEMS scores required under verified anchors; no retired task dispatch |
| **M3 — Schedules and standard chains** | One-pass job planner, immutable freeze, explicit NCEMS runtime wrapper, standard sequential requests and restart | 207/765 complete-fixture counts; exact R_i; 23-slot chain and 20-memory cap; failure blocks descendants; resumed request hashes match |
| **M4 — Three-provider batches** | OpenAI/Claude batch transports plus explicit-store Gemini reuse, durable batch registry, routing and CLI | Mixed routing cannot double-dispatch; sequential seed stays standard; out-of-order/partial/error/restart/uncertain-create cases pass; no fallback |
| **M5 — Measurement and no-audit policy** | P05/P10 source deduplication, provisional imports/views, cross-study removal of audited/external-audit prerequisites | Humans extracted once per version; P10 works without P05; accepted unverified records reach both studies' panels; missing text remains null; scientific status unchanged |
| **M6 — Two encoders and preparation** | Shared descriptors/factory/SPECTER2, cache identity change, both NCEMS prep paths and NOVO new-branch CLI/notebooks | Full token coverage; adapter/pooling cache isolation; real pinned encoder smoke where cached; separate dimensions; no provider generation needed for NOVO branch |
| **M7 — Facets and panels** | Full metric registry, presence/attention, native/available/common-support policies and contrasts | Hand-computable metric checks; correct evenness identity; no claim pseudo-replication; support/yield and encoder labels propagate |
| **M8 — Inference, coverage and outcomes** | Explicit descriptive/inference policies, nine-test family bookkeeping, geometry partitions, scored-panel analyses | No call-family/slot pseudo-replication; honest missing p-values; disjoint C/H/T and equal H/A; score direction/matched AUC checks |
| **M9 — Notebook and figure migration** | Replace active cells in all nine notebooks, new figures/reporting, README links and NOVO encoder selectors | Fixture Run All without provider/weight downloads; no stale output; root/path independence; visual inspection of representative new figures |
| **M10 — End-to-end verification and handoff** | Fixture full pipeline through schedule→responses→P05/P10→both encoders→facets→figures; status/report/runbook | Idempotent resume, unchanged-source cache reuse, no legacy writes, all scoped tests pass; real-data/live blockers accurately listed |

Work dependencies: M0→M1→M2→M3→M4; M1/M2 feed M5; M5→M6→M7→M8. Notebook edits can accompany their service milestones, but M9 requires all services. M10 closes the implementation. No milestone may report scientific findings from synthetic fixtures. Do not mark the migration complete because notebook syntax alone passes.

## 14. Test and verification specification

Use synthetic fixtures with deliberately different human panel sizes, duplicate source IDs across cohorts, absent components, multi-aim proposals, a repeated reviewer where known, and one technical failure. Add an offline complete-size fixture to validate 207/765 schedules without making 972 provider calls. Fake provider responses must be conspicuously marked test-only and never exported under real run identities.

| Test file / group to create | Essential cases |
|---|---|
| `tests/ncems/test_config_paths.py` | Exact models/conditions; batch/standard routing; root resolution; traversal/symlink escape; no legacy/NOVO output write |
| `test_ingest.py` | y1/y2 ID collision, one pooled call, row conservation, target joins, text/score eligibility and changed source hashes |
| `test_review_form.py` | Criterion/overall scores retained; no score-bearing synthetic headings; scientific numbers in justifications preserved; AI/human P10 fields symmetric |
| `test_personas_prompts.py` | Target/outcome leakage, undated/later evidence retained, no date-based exclusions, missing scientific evidence still explicit, synthetic reviewer label, focus and persona separation |
| `test_schedules.py` | Counts, R_i=2/3/5, independent context, sequential unique seed request, 20 random predecessors at slots 22/23, all ancestry dependencies |
| `test_runtime.py` | Manifest mismatch, coordinator lock, one attempt, failed predecessor, interrupted standard request, restart and bounded execution |
| `test_batch_transports.py` | Three provider wire payloads/results, unique custom IDs, reverse-order results, partial success/refusal/truncation/expiry, unexpected/duplicate key, no synchronous fallback |
| `test_batch_recovery.py` | Intent saved before create; crash after create before ID save → reconciliation; idempotent import; poll does not increment attempts; pending batch not standard-retried |
| `test_measurement.py` | Deduplicated human P05/P10; basic P10 without target components; independent availability; accepted warnings; absent text not invented |
| `tests/novo/test_no_audit_gate.py` | Accepted unverified records pass default embedding/panel path; audited remains false/unset; technical invalidity still handled; no P06 requirement |
| `tests/embeddings/test_descriptors.py` | Adapter/model/tokenizer/pooling/input selection change keys; legacy cache not relabeled; branches never mix |
| `tests/embeddings/test_specter2.py` | Adapter active, CLS chunk extraction, weights and L2 norm, complete long-text trace, empty text, no silent truncation; opt-in real cached-weight smoke |
| `test_panels_facets.py` | Known spread/Vendi examples, correct Ripley excess versus Vendi slope, one vector per sample/view, missingness denominators, common support and matched subsets |
| `test_inference_coverage_scores.py` | Descriptive null p-values, nine-cell family accounting, no single-chain slot permutation, disjoint partitions, missing match not miss, score direction and scored-panel matching |
| `test_notebooks_end_to_end.py` | Each notebook with fixtures from both working directories, no network dispatch, new output paths, readable figures and honest unsupported panels |

Run tests appropriate to each milestone, then the scoped integrated suite. Suggested commands after implementation/environment preparation:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests/ncems -v
PYTHONPATH=src python3 -m unittest discover -s tests/embeddings -v
PYTHONPATH=src python3 -m unittest discover -s tests/novo -v
PYTHONPATH=src python3 scripts/ncems/smoke_notebooks.py --fixtures
```

Use the repository's actual test framework if a listed test requires pytest rather than unittest; document the tested command and interpreter. Pin dependency versions after resolving `adapters`/`transformers`/torch and all three provider SDKs. No test should require a real API key or download model weights by default. Run actual cached-weight smoke tests separately to distinguish arithmetic mocks from real encoder compatibility.

Inspect representative generated figures visually, including long component labels, missing cells and both encoder captions. Validate nonempty tables and manifest lineage; a notebook that skips every cell because inputs are absent has not passed the end-to-end test. Check that real source files, historical outputs and frozen NOVO runs were not modified.

## 15. Definition of done and handoff

Deliver the migrated notebooks, supporting package/scripts, configs/prompts, both encoder branches, cross-study no-audit change, tests, README runbook and implementation-status record. Status records must cite exact commands/results and distinguish:

1. **Implemented and locally verified:** fixture/offline pipeline and concrete real-input contract checks.
2. **Ready for live execution:** actual source/rubric/persona/model/transport/budget prerequisites satisfied, with the frozen schedule and output locations.
3. **Not yet executed:** paid generation/extraction, uncached-weight computation or final real-result figures.
4. **Unavailable scientific endpoints:** independent quality/recognition claims or unsupported calibrated matching; this is not an excuse to block ordinary provisional diversity analysis.

No additional user scientific-audit confirmation is required. Do not ask again whether NCEMS should include all three models/personas, retain scores, pool cohorts, use batch for independent work, keep sequential work standard, add SPECTER2, or skip audit gates: those choices are settled. Resolve routine implementation details autonomously; only report genuinely missing source evidence or account constraints when they prevent the corresponding action.

Update the NCEMS analysis plan and current NOVO status/analysis descriptions to match implemented behavior, keeping historical logs clearly historical. Add the implementation-plan link to the NCEMS analysis plan. Do not claim that an implementation-only task has regenerated the experiment.
