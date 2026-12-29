# NOVO implementation status

## November 28, 2026 — twelve-call downstream execution

The current offline branch is **`novo_12calls_20261128_v1`**, covering all 12 complete-P03 calls, 1,397 proposals and 4,197 human-target reviews. Both pinned scientific encoders completed all 24 call/encoder branches. The local adapter reconciles bulk and persona extraction identities, preserves persona-eligible human references, and leaves generation/measurement ledgers and the P03 pause unchanged. No model API calls were made.

The notebooks `01a`–`05` (excluding the retired `04b` quality notebook) now bind explicit cohort, configuration, result and figure paths. [`run_12_calls_offline.sh`](../../scripts/novo/run_12_calls_offline.sh) reproduces the preparation, cached embeddings, NCEMS-aligned facets, equal-call/family inference, tables and figures. The source snapshot/configuration is immutable within this version; changed inputs require a new version. The original notebook bytes are retained under the result branch.

**Verification:** 48 targeted tests passed, including scalar/vectorized bootstrap equivalence, shared NCEMS metric behavior, persona eligibility and common-component support. All **seven downstream notebooks executed**, with actual tables and **ten embedded figure outputs** saved. All ten exported PNG/PDF figure groups were checked, and report links resolve. The real-cohort integrity audit passed for every saved embedding vector and reported no changed generation inputs. Human reviewer overlaps are contained within the declared program-family clusters. See [`notebook_execution.json`](../../results-NOVO/novo_12calls_20261128_v1/notebook_execution.json) and [`artifact_validation.json`](../../results-NOVO/novo_12calls_20261128_v1/artifact_validation.json).

See the [dated methods and actual results in the analysis plan](analysis_plan_NOVO.md#twelve-call-offline-analysis-specification--november-28-2026), [results report](../../results-NOVO/novo_12calls_20261128_v1/report.html), [ten figure groups](../../results-NOVO/novo_12calls_20261128_v1/figures/NOVO_12_calls_figures.pdf), and [integrity report](../../results-NOVO/novo_12calls_20261128_v1/verification.json). Literal coded-idea counts, scientifically calibrated omission/recognition, unverified-score comparisons and literature-region metrics remain explicitly unavailable; prospective P14 remains out of scope. Earlier pending/running descriptions below are historical and do not describe this downstream branch.

**Authorized persona batch — November 23, 2026:** [P02 → P05 execution and publication review](NOVO_persona_batch_20261123.md). Schedule 2,034 available proposal-team personas (including 79 partial teams), preserving original slots and excluding 78 missing cards. Reviewed v3 cards merge 15 duplicate publication entries; all original records and decisions are retained. Gemini Carbon Batch generates one independent proposal per persona; Gemini Flash Batch performs P05 on accepted generations only. Persona evidence is provisional, with year precision and unresolved author-identity flags preserved. This is an available-persona development cohort, not complete native-size coverage. No persona synthesis, review generation or other measurement stages are included.


**Live launch:** q3 format gate passed; the 56-call coordinator is submitting Carbon batches. Human P05 completed with 1,094 accepted / 990 validation failures; human P10 completed with 2,778 accepted / 711 validation failures, with 3,149 inputs blocked by unavailable target P05. These are execution/validation counts, not scientific findings. Current live status is data/NOVO-data/prepared/gemini_all_calls_20261120_v1/pipeline_state.json.

**Current memory-anchor revision (q3):** Copy the opening eight words of the generated scientific proposal verbatim into the single memory source quote. The exact-substring and 300-character checks remain enforced. This anchor establishes document linkage, not scientific validation of the summary. Prior scheduled slots retain their outcomes: slot 3 succeeded; slots 1, 2 and 4 failed metadata checks. The gate now uses scheduled slots 5 and 6. Accepted earlier output is included once in final exports, and resolved slots are never regenerated. Current execution reads launch_manifest_q3.json.


**Bulk memory-format revision (q2):** The first two scheduled independent proposals completed but failed the source-quote metadata checks. Retain those failed slots without replacement. Remaining generation requests specify exactly one plain-text, exact-substring memory quote of 40–100 characters (within the original <=300-character contract). Summary text remains 150–250 words; full proposals and N_c schedules are unchanged. The revised generation gate checks the next scheduled slots, 3 and 4. Original requests/responses are preserved under runtime_initial_quote_check; current runtime uses the q2 manifest. Human P05 submissions are not repeated.


**Authorized bulk execution — November 20, 2026:** The user approved the study-defined format and Gemini execution for all remaining calls. Active prompts are `prompts/novo/v9_study_format`: archive scientific scope, explicit study-defined formatting/criteria, soft within-call human-median length targets and no numeric AI scores. Native-size sequential generation retains a maximum of 20 predecessor summaries; the analysis cap is null. See [frozen bulk protocol and execution](NOVO_gemini_bulk_run_20261120.md). Earlier missing-historical-format gates are resolved by this explicit design choice, not by claiming recovered historical rubrics.



**Local checks and review merge (2026-11-20):** Implemented same-reviewer/proposal assessment composition and panel-selected human extraction exports. All 32 affected groups merge; 11 score conflicts remain missing. Future defaults activate v9_cost_cleanup; independent generation and P05/P10 route through Batch with context/size checks before dispatch. The 120-test offline suite passed; four updated notebook files/code cells parse. No paid requests were submitted. See [local audit and remaining prerequisites](NOVO_local_request_checks.md); generation previews remain provisional until call instructions are checked.

**Current approved execution design — November 20, 2026:** [Native-size sequential generation with random memory of at most 20 summaries](NOVO_random_memory20_implementation.md) supersedes the total-generation cap. Gemini Carbon schedules N_c independent and N_c sequential proposals per call. At step k, use all k−1 earlier summaries if k−1≤20; otherwise sample 20 uniformly without replacement from all earlier slots using a frozen per-step seed, then present them in chronological order. Independent generation/reviews and Flash P05/P10 use Batch; sequential generation uses standard transport. New prompt bundle v9; historical runs remain unchanged. Analysis has no default 20-proposal cap.

**Model scope:** Gemini Carbon remains primary; Flash Batch performs P05/P10. OpenAI/Opus are optional robustness-subset models. Earlier cap20 options refer to a superseded generation-count cap; the current cap applies only to sampled memory.

**Latest scope and cost decisions — November 20, 2026:** [Balanced-pool option, Gemini Batch and no expert ratings](NOVO_balanced_pool_and_batch.md). Total N/R across three models is a proposed design with two sequential-history alternatives, not yet the scheduler default. Future Gemini independent proposals and reviews now route to Batch; P05/P10 remain Flash Batch. Expert ratings/P14 and the prospective AI–human quality comparison are removed from active scope; recognition correctness is not established without independent reference judgments. Earlier expert-rating requirements below are superseded. No paid run was launched.

**Results cleanup completed — November 20, 2026:** `results-NOVO/5816366/full_nonpersona_v2/` is the single retained call/trial. Moved 73 existing full-run analysis/audit files without altering their content and deleted ten superseded result directories. Current Flash results remain pending; the existing preliminary Astra report is retained separately. Active workflow paths, notebook builders, production-figure routing and document links now use call-first results. No generated records, measurement configurations or provider jobs were changed. [Cleanup receipt](../../results-NOVO/5816366/full_nonpersona_v2/audits/results_storage_cleanup_2026-11-20/cleanup_result.json).

**Storage verification:** 96 offline tests passed after the call-first migration. All 505 accepted generation records and raw scientific artifacts were retained unchanged; both current measurement preflights and the active workflow's new paths passed. [Final checks](../../results-NOVO/5816366/full_nonpersona_v2/audits/generated_storage_cleanup_2026-11-20/final_checks.json). Nineteen old run directories and seven obsolete export branches were deleted; no provider calls were made.

**Current storage — November 20, 2026:** [Call-first storage and cleanup](NOVO_output_storage.md). The sole retained trial is `data/NOVO-data/generated/5816366/full_nonpersona_v2/`, with readable proposals/reviews and JSON tables at its top level, generation ledger under `runtime/`, and current extraction jobs under `measurements/`. Nineteen obsolete run folders and seven old export branches were deleted. Frozen accepted outputs are unchanged; older storage paths below are historical. Future runs are frozen separately per call.

**Latest failure/pooling update — November 20, 2026:** [Policy and billing evidence](NOVO_failure_and_pooling_policy.md). The 111 full-call Opus bio refusals have an estimated published-rate cost of $3.03, excluding other requests. Future defaults now allow one attempt per job; failure retention/blocked-chain behavior already exists in the runtime. No fallback or recovery rerun was launched. Model-pooled matched analysis is specified but not computed; historical per-model reports remain intact. Current measurement run configurations and core hashes are unchanged.

**Follow-up completed — November 20, 2026:** [Detailed evidence and decisions](NOVO_audit_followup_decisions.md). Confirmed author research summaries for 28/28 proposals (CVs 0/28), measured source/abstract means, identified 111 Opus `bio` refusals plus 11 length-rejected attempts, and verified Gemini slot-seven reasoning-cap exhaustion. Future prompt v7 replaces prose null-score explanations with fixed schema-compatible codes; proposal notebook filters to abstract/component endpoints; nested expert-sampling helper added to validation notebooks. Current frozen core/runtime and measurement prompts are unchanged, and no paid reruns were made. Remaining remedy proposals are explicitly distinguished from implemented changes in the follow-up.

**Latest readiness assessment — November 20, 2026:** See the [scientific and implementation audit](NOVO_scale_readiness_audit.md). Full-call generation is terminal at **94/168 proposals and 411/498 reviews accepted**; historical exploratory measurements are not completed current Flash measurements. The audit identifies unresolved selection/comparability, schema, hypothesis-test and multi-call orchestration issues. Recommendations remain unimplemented. Older progress counts and “running” statements below are historical snapshots, not the current completion summary; remote extraction batches were not polled during this local audit.

**Active cost policy — November 20, 2026:** Future P05 abstracts/components and P10 review extraction use **`gemini-3.8-flash`, medium thinking, Google Batch API**, uniformly for human and AI sources. Use `configs/novo/defaults_v2.yaml` when creating future run configurations; use `configs/novo/full_5816366_flash_batch_measurement_v2.yaml` for this completed-generation call. Proposal/review generation remains a separate decision: preserve this call's 56 Astra proposals and 166 reviews; future OpenAI generation uses `gpt-5.6-sol`, with Gemini Carbon and Opus unchanged. Earlier Astra and Carbon measurements are historical, not pooled into Flash measurements. No further Carbon extraction is scheduled.


**Full-call run preparation (2026-11-20):** `novo_5816366_full_nonpersona_v2` is frozen with 168 proposal and 498 review jobs, full-context preflight passed, and 87 tests passed. P05 v3 now implements source-linked abstracts alongside full components; no P06/P07 calls are scheduled. The user explicitly approved the named human-data transfers on 2026-11-20. Full generation and P05 v3 extraction of the 28 human proposals are now running; completion and yield remain pending. [Readiness and next commands](../../results-NOVO/5816366/full_nonpersona_v2/audits/full_run_history/readiness.json). The earlier unexecuted full-run v1 schedule was superseded after conservative context-budget correction; it has zero attempts and is not the active run.

**Updated:** November 20, 2026. **Current state:** live proposal/review generation and exploratory downstream analysis for call 5816366 have been performed. There are 39 P05 proposal extractions, 21 P10 review extractions, full-text and component/appraisal BioLinkBERT embeddings, and descriptive pilot comparisons. No confirmatory population inference or expert scientific validation has been completed. [Current downstream report](../../results-NOVO/pilot_5816366_downstream_v1/report.md).

**Accepted change:** P06 was removed by user decision on 2026-11-20. Active stage planning, prompt rendering, request validation and runner dispatch reject the retired audit; helper scripts no longer prepare it and verification/reporting no longer require it. Its frozen unexecuted run and historical prompt files remain for provenance. P07 has not run; replacing it with a P05-derived scientific abstract is a proposal, not an implementation decision. The older implementation-verification sections below are historical snapshots.

**Verification of the retirement:** 85 tests passed, including rejection of an old P06 request before any provider call. Four affected/results notebooks executed locally with no API calls. Saved proposal/review metrics and embeddings are unchanged by hash. [Verification record](../../results-NOVO/implementation_2026-11-20/audits/p06_retirement.json).

**Subsequent live pilot:** a non-persona development smoke test on call 5816366 has now been run. See [the live pilot report](../../results-NOVO/pilot_5816366_2026-11-19/pilot_report.md) for accepted outputs, provider blocks, token use and protocol limits. The offline-only statements below describe the original implementation verification, not this later pilot.

The work was divided among three agents (inputs/analysis, runtime, and generation/measurement), then integrated and tested in the shared checkout. Existing NCEMS source modules and notebooks were not changed. The existing plan edits were preserved.

## Implemented

| Area | Files and behavior | Evidence / limits |
|---|---|---|
| M0: package, config and paths | `src/NOVO/`; exact requested models/conditions; repository-root path resolution; separate prepared/generated/results destinations; offline dependency lock | Offline import/config tests. Existing NCEMS defaults remain intact. Live SDK/encoder environments still require pinned installation and validation. |
| M1: input audit | Archive inventory, immutable source hashes, retained assessment versions, explicit selection policies, checked call packets, sanitized dated personas and balanced focus assignments | Real archive reconciled; synthetic tests check version selection and activity separation. Scientific eligibility, rubric/stage and family/split decisions remain unresolved. |
| M2: durable execution | SQLite coordinator; immutable attempts; first technically valid selection; dependencies, locking, bounded retries, unknown-outcome holds, token/time/submission caps, recovery and exports | Crash tests cover pre-dispatch, dispatched/unknown, response-before-commit and post-commit states. A detached-process test survives launcher exit. No monetary-price engine. |
| M3: generation | Versioned prompts, P01/P02/P03 and P08/P09/P13, native N_c/R_ci schedules, full-history P03, lazy exact-model provider adapters, no expansion or scientific reroll | All six conditions exercised through mock APIs with variable call and panel sizes; SDK/account availability is not established by mocks. |
| M4: measurement infrastructure | P05/P06/P07/P10/P12 jobs, exact quotes/offsets, evidence/aim links, explicit missing components, external-validation packets/import, pinned encoder bridge and immutable caches | Synthetic source/caching/token-coverage tests. Actual encoder weights/revisions, external scientific validation and a bounded live pilot remain pending. |
| M5: analysis interfaces | Native-size proposal and review panels; separate presence/attention; common-support contrasts; equal-target/call aggregation; spread/Vendi; family bootstrap, joint component contrasts and Holm/BH; NCEMS pure-metric bridge; disjoint omission; assessment-only AUC; coded idea counts/scaling; blinded quality tasks; result/figure artifacts | Synthetic arithmetic and NCEMS metric regression checks. Reviewer-aware sensitivity, rater-aware quality inference and some advanced outcome/edge extensions still need implementation after their validated specification/data. Quality summaries are descriptive. |
| M6: confirmation | Frozen source/schedule/prompt/code/environment identities, development-only pilot, explicit readiness and full-chain context checks | Infrastructure exists; no confirmation run is frozen or launched. Scientific policies and validation are not invented. |
| M7: handoff | Twelve thin notebooks, executable CLI, package README, this status file and test suite | All notebook code cells execute offline with default empty/unresolved inputs. Production scientific figures/results remain pending actual validated data. |

The analysis plan remains the scientific authority. This table does not mark the entire study or all milestone acceptance criteria complete.

## Actual archive reconciliation

The input inventory at `data/NOVO-data/prepared/inventory-e59bf3af89fd10a9/ingest_report.json` reports:

| Quantity | Observed count |
|---|---:|
| Calls | 57 |
| Proposals / candidate main scientific text | 2,112 |
| Distinct proposal–assessor groups | 6,721 |
| Assessment versions retained | 6,753 |
| Groups with multiple versions | 32 |
| Recommendation records, separate from assessments | 2,072 |
| Distinct reviewers | 132 |

The inventory reports zero **verified** scientifically eligible proposals and review targets because the scientific eligibility and assessment-stage policies are unresolved. This does not mean the archive has no usable science. Dry-run planning schedules zero paid jobs with the supplied unresolved configuration and reports the missing run/config choices.

## Verification

**74 tests passed; all 12 notebooks executed offline.** Machine-readable evidence and the test log are saved under `results-NOVO/implementation_2026-11-19/audits/`.

The integrated suite uses an isolated environment and synthetic/provider-mock inputs. Its checked behaviors include:

- Native-size schedules across all models/conditions; identical assignments across models; source-label/outcome leakage checks; unchanged full sequential history.
- One complete mock study, interrupted after seven accepted jobs, reopened from disk and completed with exactly one accepted output per scheduled job; repeated resume makes no new requests.
- Technical retries, permanent errors, uncertain outcomes, selected-artifact corruption, concurrent coordinator locks, full-chain context limits and cumulative token reservations.
- Exact evidence quotes and source offsets; absent hypotheses; independent expert-validation status; unchanged artifact hashes after validation.
- Token coverage once across overlapping chunks, preservation of source special-token IDs, special/padding exclusion, cache invalidation and mixed-provenance rejection.
- Known Vendi examples (identical, orthogonal and repeated directions), numerical agreement with `src/diversity_facets.py`, correct ratio direction, unsupported cells, common-support component contrasts and family inference.
- Expert-gated literal idea incidence, chronological P03 accumulation, finite-budget noncrossing, blinded quality linkage and source/result path separation.
- All twelve notebooks execute their default code cells from `notebooks-NOVO/` without API calls; no outputs are saved into notebooks.

Run the complete suite from the repository root:

```sh
PYTHONPATH=src python3 -m unittest discover -s tests/novo -v
```

Use the offline dependency lock and the same environment for planning and execution. The local implementation test environment is `/private/tmp/novo-implementation-venv`; it is temporary and is not a portable project installation.

## Notebook and worker contract

Generation notebooks inspect the shared services/store and display commands. `python -m NOVO start --run RUN_ID --live` launches a detached, bounded worker. `status`, `reconcile`, `resume`, and `export` use the same immutable run identity and SQLite state. Closing a notebook does not stop that worker. A sleeping or shut-down host cannot continue work; resume handles recovery when the host is available again.

CLI syntax is now documented in [the package README](../../src/NOVO/README.md). It is the executable interface where the earlier implementation plan used illustrative arguments: measurement uses `--config/--input/--stage`, analysis uses explicit saved `--input/--output/--endpoint`, and embeddings/external-validation interchange have separate offline commands. No command silently translates a missing analysis ID into “latest” files.

## Required before live or confirmatory execution

1. Freeze scientific-text eligibility, assessment version/stage selection, call families and development/confirmation splits. Confirm the resulting N_c and R_ci memberships.
2. Supply and check complete call packets, admissible dossiers, scientific sections/lengths, native rubrics/direction, permitted background, persona evidence/assignments and applicable focus catalogs.
3. Choose run IDs, replicate counts, exact provider settings, timeout/retry/budget policies and verified context limits. Install/pin SDKs, run bounded development access pilots and record evidence for all requested exact models. No fallback model is allowed.
4. Select/pin/cache the encoder and tokenizer, validate the chunk/representation policy on development material, and complete the planned scientific extraction/matching validation. Freeze thresholds/support policies before confirmation contrasts.
5. Supply expert idea codebooks/incidence, recognition opportunities and human quality ratings. Finalize and implement reviewer-aware dependence sensitivity and rater-aware quality inference before making those claims. Advanced outcome aggregation/ranking and calibrated peripherality models need their frozen specifications and validation too.
6. Run the bounded live pilot, audit yield/usage/errors and fidelity, then freeze a separate confirmation run. Missing judgments/results remain explicit; this implementation report is not empirical evidence of compression.

## Revised-prompt comparison pilot (2026-11-19)

The user-approved [prompt revision](pilot_prompt_revision_NOVO.md) is implemented in `prompts/novo/v2` and the separate `pilot_5816366_nonpersona_v3.yaml` configuration. The v1 baseline artifacts remain intact. The rerun used the same call, human review target, scientific input sections, focus assignments and per-model settings for the 18 previously successful Gemini/Claude logical slots.

Seventeen outputs were accepted: three independent Gemini proposals, two sequential Gemini proposals, and twelve reviews (six Gemini, six Claude). The final sequential request timed out; no response/interaction ID was saved and offline reconciliation could not recover it. It remains held with unknown provider outcome/usage, without automatic resubmission. No worker is active. OpenAI and Claude proposal cells remain excluded for the previously documented access/refusal reasons.

Matched scientific-text inspection found credential/identity availability disclaimers in 5/5 baseline proposals versus 0/5 revised proposals, and 6/12 baseline review narratives versus 0/12 revised narratives. Both review comparisons use only `assessment_text`, excluding criterion metadata. This is a descriptive formatting/scope diagnostic, not evidence of increased scientific diversity. All 81 existing tests and final frozen-run integrity checks passed.

[Comparison report](../../results-NOVO/pilot_5816366_prompt_revision/comparison_report.md) · [Revised proposals](../../data/NOVO-data/generated/exports/pilot_5816366_prompt_revision/generated_proposals.md) · [Revised reviews](../../data/NOVO-data/generated/exports/pilot_5816366_prompt_revision/generated_reviews.md). The report links full before/after views and execution audits.

## OpenAI credit recovery, Opus reviews, and analysis exports (2026-11-19)

The user requested renewed OpenAI generation after adding credit and a Claude model change. Official Anthropic documentation identifies `claude-opus-5-5` as the latest Opus model. The registry now supports this exact ID, and config validation accepts either the historical Fable panel or the explicit Opus panel, never an accidental pooled four-model panel. Historical model IDs remain intact.

Run `novo_5816366_openai_opus_reviews_v4` completed **18/18** submissions: six OpenAI proposals, six OpenAI reviews, and six Opus reviews, all with prompt v2 and no personas. The transport timeout was raised to 600 seconds; model settings otherwise remain frozen. Opus proposals were not dispatched as a way around prior Fable safety refusals. The earlier Fable proposal refusals were not repeated in v3; they do not establish that all biomedical requests are refused. The older Gemini sequential timeout remains unresolved and is not replaced by a reroll.

The current-panel export explicitly selects v3 Gemini and v4 OpenAI/Opus-review outputs: **11 proposals and 18 reviews**, with missing cells recorded in panel coverage. It does not pool Fable reviews, prompt-v1 outputs, failed attempts, or duplicate slots. See [the current index](../../data/NOVO-data/generated/exports/pilot_5816366_current/README.md), [the storage/analysis guide](NOVO_output_storage.md), and [the token-reliability audit](../../results-NOVO/pilot_5816366_current/token_reliability.md).

`generation_exports.py` separates scientific sections/assessment_text from administrative metadata and preserves model/call/condition/target/replicate/slot/attempt provenance. Its proposal measurement inputs passed an offline P05 planning check for 11 AI plus 28 human proposals. Review-claim inputs correctly remain pending the target proposal component record. No scientific extraction, embeddings or inferential analyses were executed. **84 tests passed**, final frozen-run preflight passed, and no worker remains active.


**P05 technical correction during full-call execution (2026-11-20):** The initial P05 v3 human batch encountered repeated-citation location failures and was stopped. P05 v4 requires a unique surrounding source passage for citation evidence, retaining the literal marker separately. All 28 human proposals and all accepted generated proposals use v4 for the final measurement; v3 attempts remain archived and are not pooled. The generation run keeps its original v3 bundle and is unchanged. Human extraction run: `novo_5816366_full_human_components_v2`; subsequent AI/P10 measurements use the corresponding v2 run IDs in `scripts/novo/full_5816366_workflow.py`.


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



**Flash Batch verification:** 93 offline tests passed, including out-of-order response mapping, duplicate submission protection, uncertain creation, refusal/truncation handling, budgets and the synchronous-dispatch guard. Five generation/extraction/preparation notebooks executed offline with the current default configuration; all 12 active interface notebooks point to defaults_v2. The revised medium-thinking P05 v6 Batch pilot is pending provider completion; bulk extraction has not started. The low-thinking Flash pilot is excluded after failed source checks. Current helper default selects the Flash Batch branch; archived Astra analysis requires NOVO_MEASUREMENT_BRANCH=astra explicitly.

**Batch extension verification (November 20, 2026):** The full NOVO offline suite passed 100 tests. After adding explicit generation pilot-filter enforcement, the affected Batch/CLI suites passed 19 tests. All NOVO notebook schemas and Python cell syntax were checked. No paid dispatch or historical run mutation occurred.

**Historical cap20/v8 verification (superseded design):** 106 offline tests passed, including generation cap/history/card checks and seeded analysis membership/missingness. Remaining-source readiness was recomputed for 56 calls. No live v8 schema/fidelity validation or multi-call launch has occurred.

**Current random-memory/v9 verification:** 109 offline tests passed. New policy schedules native-size sequential sets and forwards a deterministic uniform sample of at most 20 earlier compact cards. Tests cover native-size counts, sampled context bounds, missing-predecessor blocking, provenance, old v8 compatibility and uncapped default analysis. No live generation was launched; see [current specification](NOVO_random_memory20_implementation.md).


## 2026-11-22: bulk return and extraction audit

All 288 submitted Gemini batches have returned; the pipeline is not fully terminal because one standard sequential request in call 5888264 needs reconciliation. Human P05: 1,094/2,084 accepted; human P10: 2,778/3,489 submitted accepted, with 3,149 additional reviews not submitted owing to missing accepted P05. Every human proposal in this bulk run has exactly one P05 attempt. The [November 22 audit](NOVO_batch_extraction_audit_20261122.md) documents failures, reuse, candidate local recovery and dependency problems. Its recommendations are not implemented changes; no paid retries or acceptance-rule changes were made by the audit. Do not treat provider batch completion as complete scientific analysis.


## 2026-11-22: measurement recovery v2 implemented

Implemented unique-exact offset repair, separate P05 component/abstract validity and basic P10/optional mapping validity. Local recovery retained 3,192 previously rejected records with usable components or basic review claims, with no regressions among accepted records. New completion schedule has 9,473 previously unattempted sources (3,149 human P10, 6,312 AI P10, 12 AI P05), zero human P05 reruns. All 115 completion Batch jobs returned: 9,455 accepted and 18 failed requests. The cumulative recovery registry contains 21,932 usable component/basic-review records and 1,908 unusable records across 23,840 source-stage records; no pending extractions remain. Valid P05 abstracts remain a smaller subset: 1,094 human and 851 AI. See [final counts](NOVO_measurement_recovery_results_20261122.md). 128 unit tests passed. Plans and notebooks now load the versioned recovery registry. See [recovery implementation and live status](NOVO_measurement_recovery_v2.md); this supersedes the earlier audit’s “not implemented” recommendation status.


## 2026-11-22: user-authorized accept-all measurement policy

Implemented `accept_all_returned_v1`: P05/P10 validation issues are warnings, not exclusions; original responses and earlier v2 outcomes remain preserved. Local JSON syntax repair retains complete scientific-text/quotation values and records every repair. Default downstream loaders prefer the v3 registry, and component/abstract/review preparation supports accepted-unverified records. No paid API requests are needed. See [accept-all implementation/status](NOVO_accept_all_measurements.md).


Current completed snapshot (2026-11-22 CST): the local accept-all conversion retains all 23,840 returned P05/P10 records, with 109 JSON syntax repairs, zero validation exclusions, zero duplicate source IDs, and zero new API requests. The P00–P14 table in `analysis_plan_NOVO.md` now includes dated, stage-specific counts for the 56-call bulk run; blocked/unsubmitted generation slots and missing representations remain explicit. Current registry: `measurement_index_v3.json`; historical v2 registries and original ledgers remain unchanged.


## Proposal JSON recovery completed — November 23, 2026

All 333 malformed G-independent JSON responses now have valid local repaired artifacts. The existing full proposal checks pass for 327, now selected in their original runtime ledgers and included in normal per-call tables/readable exports. Six retain five memory-quote mismatches and one empty-extra-section issue; these remain explicit. G-independent totals: **2,049 accepted / 35 remaining failed**. Total accepted AI proposals: **2,181**; **327 newly recovered sources await P05** and have dedicated per-call input files. No new API requests or generation attempts were created. Original requests/responses are hash-verified unchanged; affected ledgers are backed up and historical failure events/attempt error messages retained.

Future Batch and standard proposal validation share the local syntax fallback in `generation_json.py`; generation `response.json` is immutable and successful parsed output includes the repair audit. The local recovery script is idempotent. Validation: **147 NOVO tests passed**; all 333 repaired artifacts and normal exports checked against their source hashes. See [recovery report](NOVO_proposal_json_recovery_20261123.md).
