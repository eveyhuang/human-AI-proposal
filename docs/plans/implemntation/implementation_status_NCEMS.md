# NCEMS implementation status

## November 24, 2026 — Actual analysis execution complete

All nine `notebooks-NCEMS` notebooks completed under `ncems_20261124_complete_v3`, using 201 measured proposals and 731 measured reviews, including all 23 recovered Gemini sequential proposals. Both pinned scientific encoders ran; 15 figure groups were exported as PNG/PDF. The [analysis plan](analysis_plan_NCEMS.md) now contains actual results and compact tables. [Artifact checks](../../results/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/artifact_validation.json) verified all nine saved notebooks, source counts, both encoder branches, finite descriptive effects, exported figures and 19,152 review-contrast aggregates with unique target support. The NCEMS suite ran 83 tests successfully, with four optional checks skipped.

Execution fixes include explicit mapping of recovered proposals to their original slots, canonical plural aliases in derived review views, indexed panel lookup, and component/stance-specific review-condition aggregation. Raw generations and extractions remain preserved and scientifically unverified. Only the declared five primary components plus whole views enter direct paired contrasts; supplemental labels remain in presence and single-view facet tables. Generation remains incomplete in other cells (29 proposal slots and 119 review slots); no unrequested refill was performed.

The earlier implementation checkpoint below is retained as historical context. Its pending encoder/analysis statements are superseded by this dated execution update.

**November 23, 2026 — implementation verified; the user subsequently authorized live generation, now launched as `ncems_20261123_full_seqreviews_v2`.** Three implementation agents handled runtime/Batch, measurement/embeddings, and analysis, with the coordinating agent handling sources, configuration, CLI, notebooks and integration. Follow the [runbook](../../src/NCEMS/README.md) and [implementation specification](implementation_plan_NCEMS.md).

**Subsequent request review:** [Rendered proposal/review request review](NCEMS_request_review_20261123.md) corrected omitted NCEMS background, missing review-dossier titles, Gemini standard/Batch JSON-control mismatch, and absent NOVO-style pooled soft length guidance. Updated requests require new frozen identities. Actual source-policy blockers remain unchanged; no paid submissions were made.

**Subsequent persona policy change:** The user removed NCEMS publication-date/call-deadline cutoffs. All 23 current profiles and 108 persona assignments pass the revised checks; supported evidence, distinct reviewer profiles and target-team self-review exclusion remain required. NOVO is unchanged.

**Subsequent review-condition change:** R-focus-diverse now uses standard sequential requests: a fresh P08 seed, then P13 with all preceding complete reviews in the same target/model/replicate and a distinct-focus instruction. Scores and rationales remain in the context; verdict disagreement is not required. The active prompt bundle is `v2_sequential_reviews`; old v1 prompts remain available. No paid requests were made.

**Live submission receipt:** [NCEMS generation run](NCEMS_generation_run_20261123.md) records all three accepted Batch submissions, standard execution, and the subsequently corrected Gemini Interactions JSON-format mapping. Its rejected proposal seed and descendants remain failed/blocked; no automatic replacement was generated. See the live ledger for changing success/refusal/schema-failure counts.

**November 24 recovery:** All 11 metadata-validation failures were recovered from saved responses without new model requests; 801 outputs are accepted. The separate uncertain Gemini connection outcome still holds the driver. [Recovery and required Gemini actions](NCEMS_recovery_20261124.md). Full NCEMS suite: 75 tests passed.

## Delivered

| Milestone | Implemented behavior | Verification |
|---|---|---|
| M0: package/configuration | Explicit `NCEMS` package, root/path isolation, exact model/condition registry, CLI, defaults/pilot/analysis/source configs | Scope, traversal/symlink and both-working-directory checks |
| M1: sources/scored form | Pooled-call JSON/workbook ingestion; namespaced IDs; source hashes; conserved review rows; score-free substantive sections with separate numeric fields | Real 23-proposal/85-review inventory; collision, duplicate, missing-target and symmetric human/AI form tests |
| M2: prompts/personas | One-pass P01/P02/P03; NCEMS scored P08/P09/P13; P05/P10 bundle; allowlisted expertise; no temporal cutoff; deterministic persona assignments and model-chosen sequential review focuses | Leakage, date precision, target-self exclusion, distinct reviewer profiles and separate category/overall scales |
| M3: standard runtime | Immutable schedule/store; one attempt; all-predecessor dependencies with seeded sampled memory; standard proposal/review chain seeds and later slots; restart integrity | 207/765 complete-size fixture; dependency failure, 20-history sampling, manifest mismatch and rendered-context tests |
| M4: Batch | OpenAI Responses Batch, Claude Message Batches, Google generateContent Batch; keyed results; durable intent; byte-limited partitions; uncertain-outcome reconciliation | Partial/out-of-order imports, no duplicate dispatch, pending batch protected from standard reconciliation, oversized requests, real SDK serialization without network |
| M5: measurement/no audits | Deduplicated P05/P10, optional review mapping, provisional imports and representation availability; required scientific-audit gates removed across both studies | Unverified records reach embeddings/panels; missing text remains missing; criterion/overall scores preserved; source/request provenance checks |
| M6: encoders/preparation | Complete-content BioLinkBERT primary; SPECTER2 proximity adapter/CLS robustness; encoder descriptors and isolated caches; explicit NOVO branches | Arithmetic/cache tests plus actual adapter-library smoke using tiny local random checkpoints; scientific pretrained weights not executed |
| M7: facets/panels | Full retained facet registry, presence/attention, conditional diversity, native/available support and direct matched contrasts | Known metrics, missing-source/model denominators, all nine primary cells, common support, per-condition target pairing |
| M8: inference/coverage/scores | Descriptive default; optional justified independent-unit inference; disjoint geometric coverage; matched scores/ranks/funding outcomes | No sequential-slot pseudoreplication, nine-cell family accounting, disjoint partitions, score direction and matched AUC |
| M9: notebooks/figures | All nine NCEMS notebooks migrated to service calls; NOVO encoder selectors; current tables and support-aware figures | Both-directory fixture Run All, nonempty outputs, visible synthetic labels and visual inspection |
| M10: integration/handoff | CLI generation→measurement-subrun→fake Batch→export→measurement import; preparation→analysis→synthesis; independent analysis-version manifests; runbook/locks | Scoped suites, SDK/adapter checks, notebook smoke and clean diff whitespace checks |

The old two-pass and flat-module workflows remain historical. New notebook code does not invoke them. Existing archived data moves and unrelated dirty NOVO work were preserved; no historical experiment outputs were rewritten.

## Verification results

Provider/numerical tests used an isolated temporary **CPython 3.13.2** environment, leaving the existing `.venv` unchanged. Its complete package versions are pinned in [requirements.lock.txt](../../configs/ncems/requirements.lock.txt).

| Check | Result |
|---|---|
| `NCEMS_TEST_PROVIDER_SDKS=1 PYTHONPATH=src /tmp/ncems-sdk-venv/bin/python -m unittest discover -s tests/ncems -v` | **71 passed after live wire-format correction** |
| `PYTHONPATH=src /tmp/ncems-sdk-venv/bin/python -m unittest discover -s tests/novo -v` | **156 passed** |
| `PYTHONPATH=src /tmp/ncems-sdk-venv/bin/python -m unittest discover -s tests/embeddings -v` | **7 passed; 1 opt-in actual-library test skipped in this environment** |
| Opt-in `NCEMS_LOCAL_ADAPTER_SMOKE=1`, `tests/embeddings/test_local_adapter_smoke.py`, with isolated adapter dependencies and existing torch | **Passed separately**: actual local adapter checkpoint load, active proximity adapter, first-token vectors, full 40-token chunk coverage and normalized 24-dimensional output |
| `scripts/ncems/smoke_notebooks.py --fixtures` from repository root and notebook directory | **9/9 notebooks, 9/9 stages and 9 figure groups in each directory**; no skipped pipeline stages or provider calls |
| `scripts/ncems/check_contracts.py` against actual source inventory | **No source join/integrity errors**; unresolved live inputs reported |
| `git diff --check` | Passed |

SDK serialization tests used real SDKs with in-memory HTTP transports: OpenAI 3.58.0, Anthropic 2.13.0 and google-genai 3.6.1. They validate request serialization, not actual account/model access or provider acceptance. Older google-genai 1.47.0 rejects the required thinking-level field; the new pre-dispatch compatibility checks report this before reserving/submitting work.

The adapter smoke used **CPython 3.9.6, torch 2.6.0, transformers 4.51.3 and adapters 1.2.0**, with [separate embedding environment pins](../../configs/ncems/requirements-embeddings.lock.txt). It validates the implemented library path using randomly initialized local checkpoints. It is not a scientific SPECTER2/BioLinkBERT validation or an execution of their pretrained weights.

Visual checks covered proposal and review spread plots, captions, component labels, encoder labels, explicit unsupported cells and a conspicuous synthetic-fixture banner. Fixture figures/tables were written to temporary directories, not the real experiment's results namespace.

Two integration defects found and fixed during verification were cross-condition pooling in review contrasts and use of NumPy's removed `trapz` name in the shared Ripley integrator. The latter now uses equivalent `trapezoid` integration with compatibility for older NumPy.

## Actual-source readiness

The current read-only inventory is:

| Item | Observed |
|---|---:|
| Human proposals | 23: 12 y1 + 11 y2; one analytical call |
| Raw/substantive eligible human reviews | 85 / 85 |
| Reviews with usable overall numeric scores | 44 |
| Scheduled generated proposals per replicate | 207 |
| Scheduled generated reviews per replicate | 765 |
| Total generation slots retained by planner | 972 |
| Slots with unresolved source/policy inputs after scoring migration | 0 |

All 972 generation slots pass source-input checks. The existing AI-review prompt aggregation rule is now explicit in configuration: category means followed by an equal-weight four-category overall mean, rounded to one decimal. Authenticated model metadata and local SDK contracts were checked for all three providers. The live run freezes one replicate, 972 maximum submissions, no retries/refills, standard sequential chains and provider Batch for independent/persona conditions. Current provider results are tracked in the run ledger and `generation_progress.json`; planned counts are not completed-output counts.

Generation readiness and remaining downstream inputs:

1. **Scored-form aggregation policy resolved.** `ncems_legacy_category_mean_v1` carries forward the existing NCEMS AI-review prompt rule and archived 1–5 anchors. It is a generated-review rule; historical human scores remain as recorded, with no claim that every human reviewer used this formula.
2. **Persona expertise is available; no temporal prerequisite remains.** All 23 current cards and 108 assignments pass persona checks. Missing dates and later publications do not exclude them. Supported expertise and target-team self-review exclusion remain enforced; dates are not a live-run blocker.
3. **Provider access and run limits configured.** Authenticated model metadata succeeded for GPT, Claude and Gemini; the live run has a 900-second per-attempt timeout, at most 972 submissions and a 12-hour driver window. The conservative 200-million-token reservation ceiling counts input bytes as a token upper bound; it is not an estimated bill. Provider billing/quota errors remain possible and are retained without retries.
4. **Scientific encoder setup.** Pin actual immutable base/tokenizer/adapter commits and prepare the compatible pretrained weights locally. No pretrained weights were downloaded or embedded in this implementation turn.
5. **Optional scientific-analysis inputs.** Geometric coverage needs a frozen partition/threshold policy; literature-region/MeSH metrics need encoder-compatible reference inputs. Their unavailable status does not block ordinary diversity analysis. Independent scientific correctness/quality endpoints remain unavailable without reference judgments and are not an audit prerequisite.

These are execution inputs or explicitly unsupported scientific endpoints, not requests to reconfirm the settled models, conditions, Batch policy, NCEMS scores or no-audit decision.

## Versioning and operational limits

Generation freezes source/assignment/request/prompt/config identities. Measurement subruns also include source, prompt, schema, model/settings and mapping identity. `measure --measurement-config ...` creates a separate measurement version without regenerating proposals. Analysis configuration and selected measurement registry are frozen separately by analysis ID; `--analysis-config` can change downstream settings under a new analysis ID without changing generation.

Standard execution owns sequential jobs only. Batch execution owns independent/persona proposals and reviews plus measurement. Standard execution owns both sequential proposals and R-focus-diverse reviews. Batch request sets are automatically partitioned by a frozen byte bound; no individual source is truncated to fit. Unknown remote outcomes require evidence-based reconciliation, not automatic resubmission. Provider execution is always an explicit `--live` CLI action.

No claim of live provider correctness, scientific encoder equivalence or new study findings follows from these fixture tests. Generation is now live under explicit user authorization. Scientific encoding and downstream analysis still require the documented inputs; this does not dispatch extraction or analysis.
