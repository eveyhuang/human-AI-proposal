# NCEMS rerun workflow

The nine notebooks in `notebooks-NCEMS/` now use `NCEMS.*`. The scientific design is in [the NCEMS plan](../../docs/plans/analysis_plan_NCEMS.md); the implementation checklist is in [the migration plan](../../docs/plans/implementation_plan_NCEMS.md). This code implements the new workflow. Live generation was subsequently authorized and launched under `ncems_20261123_full_seqreviews_v2`; inspect that run ledger for current counts.

One analytical call contains 23 human proposals. Every generation replicate schedules 207 proposals across three models and three proposal conditions. With all 85 eligible human reviews, it schedules 765 reviews across three models and three review conditions. Generated reviews target human proposals. All model requests return one complete proposal or one review.

The call packet includes NCEMS background and pooled human-median soft length guidance: currently 2,305 words for the proposal narrative and 349 words for all review rationales plus overall assessment, each with ±20% guidance. Memory cards and numeric ratings are excluded from those respective totals. These are shared study-defined targets, not hard acceptance limits. See the [request review](../../docs/plans/NCEMS_request_review_20261123.md).

Independent/persona proposals and independent/persona reviews use the provider's Batch service. Sequential proposals and R-focus-diverse reviews use standard requests, including their first requests. Each focus-diverse chain starts with a fresh review, then supplies all preceding reviews of the same target/model/replicate and asks for a distinct scientific evaluation focus. The scored form stays the same; agreement is allowed. Active prompts are versioned under `prompts/ncems/v2_sequential_reviews`. P05/P10 use Gemini Flash Batch. No provider request runs on import, dry-run, preflight, or notebook Run All. Scientific audit approval is not required for embedding or diversity analysis; accepted/unverified status remains explicit.

## Environment and offline checks

Run from the repository root. The installed `.venv` uses Python 3.9 and supports the local numerical tests, but its provider SDKs are too old for the new live workflow. Use a separately prepared modern Python environment for provider work; do not infer readiness merely from a successful import. Tested dependency versions and limitations are recorded in `configs/ncems/requirements.lock.txt` and [implementation status](../../docs/plans/implementation_status_NCEMS.md). No scientific model weights are bundled.

```bash
PYTHONPATH=src .venv/bin/python -m NCEMS preflight --config configs/ncems/defaults_v1.yaml --offline
PYTHONPATH=src .venv/bin/python -m NCEMS plan --config configs/ncems/defaults_v1.yaml --dry-run
PYTHONPATH=src .venv/bin/python scripts/ncems/check_contracts.py
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests/ncems -v
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests/embeddings -v
PYTHONPATH=src .venv/bin/python scripts/ncems/smoke_notebooks.py --fixtures
```

The smoke test executes actual services through all nine notebooks from both working directories. It uses explicitly synthetic texts and arithmetic test encoders, produces nonempty tables/figures in a temporary directory, and makes no provider requests. To retain its artifacts, add `--output /tmp/ncems-smoke`. Test encoder outputs are not scientific BioLinkBERT or SPECTER2 results.

## Freeze inputs before dispatch

Copy `configs/ncems/defaults_v1.yaml` to a new run config. Keep all models and conditions enabled; use dispatch limits to run a bounded pilot. The pilot config limits each dispatch to three jobs without shrinking the scientific schedule.

Resolve the reported live inputs in that config:

- `runtime.per_attempt_timeout_seconds` and `runtime.budget_policy` with positive `max_jobs`, `max_submissions`, `token_budget` and an explicit optional `wall_time_seconds` limit. These are not an estimated dollar budget.
- Per-model `provider_readiness` with account access, Batch/standard compatibility and checked context capacity. Merely changing flags is not a compatibility check.
- `scoring_policy` now carries the existing NCEMS AI-review formula: mean subcriteria within each category, then an equal-weight mean of four categories, rounded to one decimal; higher is favorable. This is not an assertion about how historical human reviewers calculated their scores.
- Supported persona expertise, distinct reviewer assignments and target-team self-review exclusion. NCEMS uses `persona_temporal_policy: no_cutoff`: dates and cohort deadlines are not required, and later publications are retained. Reviewer personas remain synthetic expertise perspectives; no historical pre-deadline knowledge claim is made.
- Immutable 40-character base/tokenizer revisions for both encoders and adapter revision for SPECTER2. `encoder_revision` is canonical; `model_revision` is an input alias. Prepare compatible weights locally. Missing revisions/weights block only encoding.
- Optional coverage partition sizes, similarity threshold and its provenance in `analysis.coverage`; missing calibration settings yield an explicit pending endpoint. No external scientific audit is required to run ordinary diversity.

`preflight` reports planned and blocked counts, source problems and exact output roots. `plan` preserves every scheduled slot even when persona/rubric inputs are unavailable. Fix inputs before freezing a live run; immutable blocked jobs are not silently rewritten after freeze.

```bash
PYTHONPATH=src python -m NCEMS ingest --config configs/ncems/RUN_CONFIG.yaml --analysis ANALYSIS_ID
PYTHONPATH=src python -m NCEMS freeze --config configs/ncems/RUN_CONFIG.yaml --run RUN_ID
PYTHONPATH=src python -m NCEMS status --run RUN_ID
```

Replace uppercase placeholders. All relative paths resolve from the repository root. Run artifacts go under `data/NCEMS-data/generated/RUN_ID/`; prepared records and new result tables never overwrite historical outputs or NOVO runs. A changed scientific input, assignment, prompt, model or setting requires a new run or measurement version.

## Provider execution and recovery

Using the prepared provider environment:

```bash
PYTHONPATH=src python -m NCEMS batch submit --run RUN_ID --provider openai --max-jobs 3 --live
PYTHONPATH=src python -m NCEMS batch submit --run RUN_ID --provider anthropic --max-jobs 3 --live
PYTHONPATH=src python -m NCEMS batch submit --run RUN_ID --provider google --max-jobs 3 --live
PYTHONPATH=src python -m NCEMS batch poll --run RUN_ID --provider all --live
PYTHONPATH=src python -m NCEMS run-standard --run RUN_ID --condition G-sequential-different --max-jobs 3 --live
PYTHONPATH=src python -m NCEMS run-standard --run RUN_ID --condition R-focus-diverse --max-jobs 3 --live
PYTHONPATH=src python -m NCEMS status --run RUN_ID
PYTHONPATH=src python -m NCEMS export --run RUN_ID
```

The frozen run determines models/settings, and each job has one attempt. There is no automatic standard-price fallback. Requests/results are keyed independently of batch order. Failed sequential ancestors block descendants. Polling does not create another model attempt. Successful items from partially failed/expired batches remain available.

Uncertain submission outcomes stay `needs_reconciliation`. Inspect local intent and provider evidence before attaching a known handle:

```bash
PYTHONPATH=src python -m NCEMS reconcile --run RUN_ID --batch-id BATCH_ID \
  --provider-handle '{"id":"KNOWN_PROVIDER_BATCH_ID"}' --reason 'Provider lookup matched the saved request identity'
```

Use the provider's actual handle object (`id` for OpenAI/Claude, `name` for Google). `--confirmed-not-submitted --reason ...` is only for affirmative evidence that no remote job was submitted. Running `reconcile` without a batch ID reconciles standard attempts and does not reopen pending batch jobs. No exactly-once remote submission guarantee is claimed.

## Measurement and analysis

`measure` builds each P05/P10 source once per frozen identity and uses only accepted generated outputs. Human measurement sources are shared across conditions. It retains all criterion rationales and overall assessment text for P10; numerical ratings remain separately available. Actual absent text stays missing, and automatic warnings do not become external scientific approval.

```bash
PYTHONPATH=src python -m NCEMS measure --run RUN_ID --stage P05 --dry-run
PYTHONPATH=src python -m NCEMS measure --run RUN_ID --stage P05 --freeze
PYTHONPATH=src python -m NCEMS measure --run RUN_ID --stage P10 --freeze
# Each command prints RUN_ID/measurements/SUBRUN_ID. Dispatch that explicit subrun:
PYTHONPATH=src python -m NCEMS batch submit --run RUN_ID/measurements/SUBRUN_ID --provider google --max-jobs 3 --live
PYTHONPATH=src python -m NCEMS batch poll --run RUN_ID/measurements/SUBRUN_ID --provider google --live
```

To measure existing sources under a different frozen protocol, use `measure --measurement-config configs/ncems/NEW_MEASUREMENT_CONFIG.yaml --freeze`. The measurement version includes source, prompt, schema, model/settings and mapping identities; the original proposal generation run is preserved. The stage registry selects the explicit most recently requested measurement version, and older subruns remain intact.

```bash
PYTHONPATH=src python -m NCEMS prepare --run RUN_ID --analysis ANALYSIS_ID --task proposals --encoder biolinkbert
PYTHONPATH=src python -m NCEMS prepare --run RUN_ID --analysis ANALYSIS_ID --task proposals --encoder specter2
PYTHONPATH=src python -m NCEMS prepare --run RUN_ID --analysis ANALYSIS_ID --task reviews --encoder biolinkbert
PYTHONPATH=src python -m NCEMS prepare --run RUN_ID --analysis ANALYSIS_ID --task reviews --encoder specter2
PYTHONPATH=src python -m NCEMS analyze --run RUN_ID --analysis ANALYSIS_ID --task all --encoder all
PYTHONPATH=src python -m NCEMS synthesize --run RUN_ID --analysis ANALYSIS_ID
PYTHONPATH=src python -m NCEMS figures --run RUN_ID --analysis ANALYSIS_ID
PYTHONPATH=src python scripts/ncems/check_contracts.py --run RUN_ID --analysis ANALYSIS_ID
```

Both encoders use the same source fields, complete-content chunks and separate descriptor-keyed caches. SPECTER2 uses its proximity adapter and CLS vectors; weighted aggregation over long-text chunks is a labeled study extension. It is not BioLinkBERT token-mean pooling. Preparation carries every scheduled member so missing outputs cannot disappear from denominator reporting.

Analysis exports component presence, review attention, conditional diversity, the retained facet registry, direct matched contrasts, supported score/outcome comparisons, geometric coverage and encoder robustness. Optional literature/MeSH endpoints need explicit compatible inputs. Default inference is descriptive, with null p-values and honest matching-sensitivity ranges. A single sequential chain is not treated as independent proposal replicates. Unsupported endpoints retain reasons.

New figures are under `results-NCEMS/NCEMS/RUN_ID/ANALYSIS_ID/figures/`. Notebook parameters `RUN_ID`, `ANALYSIS_VERSION`, and `EXECUTE_LOCAL=True` invoke these same local services. They never dispatch providers or download weights.

Downstream settings are frozen independently in each analysis directory's `analysis_config.json`. Use `--analysis-config configs/ncems/analysis_v1.yaml` with a new `--analysis` ID to change analysis settings without regenerating texts. An override may contain `analysis`, `encoders`, and `scoring_policy` mappings; it cannot change generation. Subsequent commands read the saved settings. Changed settings or measurement-subrun selections require a new analysis ID, preventing mixed versions.

## NOVO shared changes

Accepted, unverified records now pass ordinary NOVO embedding/panel/figure paths. Historical strict-policy switches remain explicit; skipped audits are not recorded as passed. NOVO's new encoder branch can be created with `scripts/novo/embed_representation_branch.py --help` or the explicit `NOVO embed` encoder options. Historical cached vectors and completed outputs are not relabeled or rewritten.

The flat legacy modules, `src/run_condition.py`, and `configs/pipeline_conditions.json` retain their historical role. The new notebooks do not import that workflow.

## Authorized generation driver

`python scripts/ncems/run_generation.py --run ncems_20261123_full_seqreviews_v2 --live` resumes the frozen generation-only run. It submits independent/persona Batch jobs, advances both standard sequential conditions, polls, and exports results. It stops for uncertain provider outcomes and never dispatches extraction. Credentials are loaded locally from environment or `.env`; `GOOGLE_API_KEY` can supply `GEMINI_API_KEY`. Use the tested modern provider environment. Do not start a second driver while the first is running.

## Saved-response metadata recovery

`python scripts/ncems/recover_metadata.py --run RUN_ID` previews locally recoverable proposal metadata failures. Add `--apply` to preserve the original request/response, record repairs, accept the validated parsed result and refresh chain dependencies/exports. It never calls a model or changes scientific text. See [the November 24 recovery record](../../docs/plans/NCEMS_recovery_20261124.md).


## Manuscript figures from notebook 05

`notebooks-NCEMS/05_build_production_figures.ipynb` now includes a separate manuscript-export cell calling `NCEMS.manuscript_figures.build(result_dir)`. It reads the selected run's frozen synthesis exports, prepared proposal representations/vectors, saved matching draws, and literature PCA. It does not submit provider requests or rerun measurements.

The export creates updated draft Figures 1–4, Figure 5 (component compression and conditional review attention), parallel SPECTER2 figures, the existing six-panel projection, and quantitative projection diagnostics. Files are written to `RESULT_DIR/manuscript_figures/` as PNG, PDF, and editable SVG, with a combined PDF, captions/methods, plotted metric rows, conditional-attention denominators, lexical/region diagnostics, and provenance manifest.

The new attention denominator differs deliberately from the existing all-scheduled-slot figure: it conditions on the component being present in the human proposal and on a resolved applicable review, then averages targets equally. Scheduled counts and missing support remain available in the exported table. This is component discussion, not validated item recognition. The lexical panel is an exploratory fixed-128-token diagnostic of P05 scientific abstracts, using the exact saved size-matching draws. It is not the legacy raw-prose analysis.

The November 24 export uses `ncems_20261124_complete_v3`, including all 23 recovered Gemini sequential proposals. Notebook setup and the new export cell were executed directly as Python cells; the already-completed standard figure cell was preserved. Eleven figure groups were visually inspected. The Word draft was used as a layout reference and was not modified.


## Pooled main figures

The main paper now uses `NCEMS.pooled_figures.build(result_dir)`, executed in the final cell of `05_build_production_figures.ipynb`. Outputs are under `RESULT_DIR/main_figures_pooled/`, with separate five-page BioLinkBERT and SPECTER2 PDFs plus individual PNG/PDF/SVG files. The earlier `manuscript_figures/` model-separated export remains a supplement.

Pool available outputs uniformly within condition; do not average model-specific metric values. Proposal metrics use 1,000 no-replacement draws at human size, with seed 42 and recorded draw IDs. Components match the component-present human count. Reviews enumerate every same-size panel within target/condition/component/stance, then average target-level log ratios equally. Whole-review plots have all 23 targets. The sampling registry is checked for identical membership across encoders. Intervals are subsampling ranges, not population confidence intervals. Pool model shares are reported because generation availability differs by condition.

Coverage retains the frozen human-only C/H/T split and threshold and draws 1,000 size-eight AI references. Scores use 2,000 joint matched-score-panel draws on the same human-scored targets, preserving mathematical ties in panel means to 12 decimals solely to remove floating-point summation noise. Original scores and rubric rounding are unchanged. `pooled_results.json`, `sampling_registry.json`, `pool_composition.csv`, captions, and the figure manifest reproduce every plotted quantity. No provider calls are made.


## Central NCEMS output layout (December 8, 2026)

Use `results-NCEMS/figures/README.md` as the figure entry point. Current figure families live in `production`, `model_comparison`, `analysis`, `idea_inventory_20261201`, and `style_diagnostics_20261130`. The run's `main_figures_pooled`, `manuscript_figures`, and `figures` paths link to the centralized directories; per-file links preserve the mixed style/inventory analysis outputs. Existing builders therefore continue to write to the centralized locations for this frozen run. The `results/NCEMS` compatibility link resolves the configuration boundary to `results-NCEMS/NCEMS`; runtime configuration is still validated against that study-specific boundary. Do not rewrite frozen protocol hashes merely to alter recorded paths.

Older tables and outputs live in `results-NCEMS/archive`. The one-time relocation script and receipt (`scripts/ncems/organize_results_20261208.py`, `results-NCEMS/archive/organization_20261208.json`) retain the mapping, file identity checks and figure hashes. No provider requests or analysis reruns are part of relocation.
