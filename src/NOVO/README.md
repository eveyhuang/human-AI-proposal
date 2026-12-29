# NOVO pipeline

**Approved v9 generation:** Gemini Carbon primary, N_c independent and N_c sequential proposals. Each sequential request sees all earlier compact summaries up to 20; beyond that it sees a uniform seeded sample of 20. Selected IDs/hashes and seeds are saved. Sequential requests use standard transport; independent requests use Batch. `NOVO analyze --endpoint sequential-comparison` defaults to native-size matching; explicit `cap=20` is historical compatibility only. See [implementation](../../docs/plans/NOVO_random_memory20_implementation.md). `python scripts/novo/prepare_remaining_calls.py` creates a new v9 readiness inventory and excludes retained call 5816366.

**Current independent Gemini routing (November 20, 2026):** New configurations based on `configs/novo/defaults_v2.yaml` freeze Google Batch for Carbon independent/persona proposals and independent/persona/focus-diverse reviews. P05/P10 remain Flash Batch. Use `python scripts/novo/run_gemini_batch.py submit --run RUN_ID --max-jobs N --live`, then `poll --run RUN_ID --live`; `status` is local-only. Each batch contains independent requests for one exact model and obeys frozen budgets and pilot filters. Standard CLI generation excludes these jobs, so no synchronous fallback occurs. Sequential seeds and successors remain standard requests. Existing frozen configurations are unchanged. Expert ratings/P14 are no longer in the active study; notebook 04b is inactive. Balanced total-N/R allocation is documented as a proposal and is **not** implemented in the scheduler; see [scope and design options](../../docs/plans/NOVO_balanced_pool_and_batch.md).

The notebooks in `notebooks-NOVO/` are interactive interfaces. Bulk generation
runs in a separate Python process, using the same package and durable SQLite
store. Source data are read-only. Prepared data and caches go under
`data/NOVO-data/prepared/`; generated attempts go under
`data/NOVO-data/generated/{call_id}/{run_id}/runtime/`; analysis artifacts go under
`results-NOVO/{analysis_version}/`.

See [implementation status](../../docs/plans/implementation_status_NOVO.md) for
what has been tested and which scientific inputs remain unresolved. No empirical
NOVO AI results or external expert judgments were created during implementation.

## Environment and offline checks

Use a separate Python environment. The tested offline package versions are in
`configs/novo/requirements-offline.lock.txt` (CPython 3.13.2, macOS arm64).
The orchestration, prompts and most tests use the standard library; numerical
analysis needs NumPy/SciPy, archive ingestion needs pandas/pyarrow, and figure
production needs matplotlib. Provider SDKs and encoder weights are optional,
lazy imports and are not part of that offline lock.

From the repository root:

```sh
python3 -m venv env/novo
env/novo/bin/python -m pip install -r configs/novo/requirements-offline.lock.txt
PYTHONPATH=src env/novo/bin/python -m unittest discover -s tests/novo -v
PYTHONPATH=src env/novo/bin/python -m NOVO validate-config --config configs/novo/defaults_v2.yaml
PYTHONPATH=src env/novo/bin/python -m NOVO ingest --config configs/novo/defaults_v2.yaml
```

The supplied configuration leaves scientific choices null. Configuration can
be valid for offline inspection while explicitly unready for live work. Ingest
reports versioned output paths; use the reported prepared directory below.

```sh
PYTHONPATH=src python3 -m NOVO prepare-inputs --config configs/novo/defaults_v2.yaml --manifest PREPARED_DIRECTORY --offline
PYTHONPATH=src python3 -m NOVO plan --config configs/novo/defaults_v2.yaml --manifest PREPARED_DIRECTORY --dry-run
```

These commands perform no paid generation. A dry run reports jobs and blocked
cells. Removing `--dry-run` freezes an eligible schedule, exact prompts, source
hashes, code hashes, and Python/package versions. Run it in the same pinned
environment you will use for execution. Changing the config, inputs, prompts,
code or environment requires a new frozen run; resume does not adopt editable
YAML changes.

## Generation and notebook independence

`proposal_generation` and `review_generation` schedule the three requested exact
models separately, at each call's N_c and each target's R_ci. P03 retains every
earlier selected full proposal from its own chain, including repetitive or weak
proposals. It never summarizes history or retries to improve scientific quality.
Persona and focus assignments are frozen across models. No expansion stage or
fourth review condition is scheduled.

Before live work, supply checked packets, eligibility, assessment-stage policy,
rubrics, profiles/assignments, settings and explicit limits. See
[provider contracts](provider_adapters/README.md). Install and pin compatible
`openai`, `anthropic` and `google-genai` versions in the execution environment;
mock tests do not establish account/model availability. SDK keys use environment
variables and are not written into scientific configuration.

`runtime.budget_policy` requires positive `max_jobs`, `max_submissions`,
`token_budget`, and `timeout_seconds`. `runtime` also needs
`max_attempts_per_job` and `per_attempt_timeout_seconds`. CLI bounds cannot exceed
frozen caps. `provider_readiness[MODEL]` needs a verified context capacity, and
P03 needs a conservative `max_serialized_proposal_bytes` bound for complete
history objects. Preflight checks feasibility of the entire native-size chain;
dispatch also checks the actual full history. It blocks overflow without
trimming or rerolling.

```sh
PYTHONPATH=src python3 -m NOVO preflight --run RUN_ID --offline
# Explicitly bounded development-only account pilot:
PYTHONPATH=src python3 -m NOVO preflight --run PILOT_RUN_ID --live --max-jobs 3 --max-submissions 3 --token-budget 100000 --timeout-seconds 600
```

The numbers above illustrate command syntax; appropriate limits must be frozen
for the actual requests. The pilot writes observations, never changes readiness
or promotes outputs into confirmation. Record verified account evidence in a
new configuration/run before bulk execution.

```sh
# Detached from the notebook/terminal; uses the frozen runtime budget:
PYTHONPATH=src python3 -m NOVO start --run RUN_ID --live
PYTHONPATH=src python3 -m NOVO status --run RUN_ID
PYTHONPATH=src python3 -m NOVO reconcile --run RUN_ID --offline
PYTHONPATH=src python3 -m NOVO resume --run RUN_ID --live
PYTHONPATH=src python3 -m NOVO export --run RUN_ID
```

`start` returns a PID and `worker.log` path. It launches `run` in a new session;
closing the notebook does not terminate it. The host must remain running: sleep
or shutdown interrupts local progress. An institutional scheduler can invoke
`run` directly. `status` reports panel/chain completion, failures, uncertain
attempts and usage. `export` produces selected generation records and audit
tables. A single coordinator lock prevents two workers from owning one run.

SIGINT/SIGTERM stops new dispatch and allows in-flight requests to finish under
transport timeouts. A hard interruption is recovered from stored attempts.
Unknown provider outcomes remain `needs_reconciliation`; they are not silently
resubmitted. `JobStore.resolve_uncertain()` requires an explicit resolution and
reason after inspecting provider evidence. Exactly-once API execution is not
promised. Tokens include conservative outstanding/uncertain reservations;
time limits stop new dispatch and can be exceeded by bounded in-flight work.
Dollar caps are not implemented; actual prices/costs must remain unknown until
a verified pricing policy is added.

## Extraction, validation and embeddings

P05/P07/P10/P12 measurement jobs use the same runner. Each stage has an
explicit `measurement_models` entry and immutable source sections; no generation
model is silently reused as a measurement model.

```sh
PYTHONPATH=src python3 -m NOVO measure --config CONFIG --stage extract-components --input RECORDS.json --dry-run
```

Remove `--dry-run` to freeze a measurement run; execute using the normal bounded
run commands. API output passes schema and exact-quote checks, not automatic
scientific certification. `validation-export` creates blinded expert packets and
a separate linkage file; `validation-import` binds external decisions to the
unchanged artifact hash. Source sections, links, absent hypotheses and unresolved
content are retained. Whole neutral prose needs its own coverage verification.

`embed --config CONFIG --input RECORDS.json --output PREPARED_MANIFEST.json
--offline` uses already-cached weights. Configuration must specify
`embedding.model_id`, exact 40-character encoder/tokenizer revisions and the
frozen chunk policy. Default development chunks are 448 content tokens with
64 overlap. Every source position contributes once; special tokens and overlap
are excluded from duplicate weighting. Cache identity includes source, text,
representation, component, extraction, model revisions and pooling policy.
Absent components are null vectors, not embedded sentinel strings. No encoder
was downloaded or scientifically validated during implementation.

## Analysis interfaces

`panel_analysis` compares explicit frozen cohorts, preserves native whole-set
sizes and component-presence denominators, and aggregates review targets equally
within call before replicates. It rejects mixed embedding provenance. Run
`analyze --help` for the saved-artifact interface. `secondary_facets` reuses
existing NCEMS pure metric functions with explicit support/reference policies;
it does not reuse a fixed NCEMS domain map.

`diversity_inference` implements spread, Vendi q=1, positive-metric log ratios,
family-cluster bootstrap and fixed-family multiplicity correction. Unsupported
or zero-denominator cells stay flagged. `novo_synthesis` rejects mixed strata.
`core_edge_analysis` enforces disjoint calibration/reference/test samples and
validated scientific matches. `decision_outcome` separates assessments from
recommendations, requires a checked score direction and computes within-call AUC.

`idea_census` requires expert-coded incidence, not clusters in a projection.
`generation_scaling` preserves P03 chronology and reports finite-budget
noncrossing. `proposal_quality` exports blinded packets and imports explicit
human ratings; its current weighted summaries are descriptive. Rater-aware
quality inference and repeated-reviewer uncertainty sensitivity remain to be
specified and tested before those claims. `production_figures` writes tables,
PDFs and hash-linked audits under results-NOVO and clearly labels development
output. None of these helpers turn missing scientific validation into results.

## Call 5816366 live development pilot

The [pilot report](../../results-NOVO/pilot_5816366_2026-11-19/pilot_report.md)
records the first live non-persona smoke test and its model-specific failures.
Configurations `pilot_5816366_nonpersona_v1.yaml` and `v2.yaml` retain the native
666-job schedule; their explicit `pilot_dispatch` selections limit execution.
`enabled_proposal_conditions` and `enabled_review_conditions` select development
conditions without changing the study's full condition catalog. `source_files`
selects the exact source call without copying or editing the archive.

The pilot continuation includes Gemini reasoning tokens in the usage budget,
respects the call's character limit, treats provider refusals and exhausted
credit as permanent failures, and preserves accepted outputs across run versions.
The versioned configurations are historical run records, not a ready-made full
experiment. Do not remove filters and rerun them as confirmation.

P06 is retired by user decision (2026-11-20); historical prompt bundles and run files are retained, not executable current stages. P05 deterministic source/schema checks remain. P07 is optional and has not run in the 5816366 pilot. A P05-derived scientific abstract is only a proposed alternative; see the analysis plan before changing representation or primary-analysis settings.


## Current measurement defaults (2026-11-20)

Use `configs/novo/defaults_v2.yaml` as the starting configuration for future runs. Generation uses GPT-5.6 Sol, Gemini Carbon and Opus 5.5; historical runs keep exact original labels. P05/P10 use Gemini 3.8 Flash medium thinking through Google Batch, P05 v6, with no synchronous fallback. P06 is retired and P07 unscheduled. See the analysis/implementation plans for pricing, provenance and pilot requirements.

After resolving source/run fields and freezing the measurement schedule:

```sh
PYTHONPATH=src python -m NOVO measure --config CONFIG --stage extract-components --input RECORDS
python scripts/novo/run_gemini_batch.py submit --run RUN_ID --max-jobs 2 --live
python scripts/novo/run_gemini_batch.py poll --run RUN_ID --live
python scripts/novo/run_gemini_batch.py status --run RUN_ID
```

Inspect a pilot before scaling. For P10 use `--stage extract-review-claims` with accepted target components. Batches save provider IDs and one response per stable attempt key. Closing the notebook does not cancel a provider batch. Poll saved batches instead of synchronous resume/reconcile; uncertain creation is held, never automatically duplicated. Analytical tables/figures remain in results-NOVO; extracted/generated text stays in data/NOVO-data.

Call-first storage: see [the storage guide](../../docs/plans/NOVO_output_storage.md). Freeze one call per run; use `storage_trial_id` for measurement jobs belonging to an existing trial. Old run IDs resolve through their retained manifests.

Call-specific results use `results-NOVO/{call_id}/{trial_id}/analyses/{measurement_version}/`; trial-level audit receipts go under `audits/`. The current retained trial is `5816366/full_nonpersona_v2`.
