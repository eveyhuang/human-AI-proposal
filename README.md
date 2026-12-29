# Human–AI proposal analysis

This repository contains the NCEMS and NOVO proposal-generation, review and diversity studies.

## Study results

Start with the [combined manuscript figures](results-NOVO/novo_56calls_20261130_v1/manuscript_figures_20261215/README.md), the [results summary](docs/novo-ncems-results-summary.md) or the [56-call NOVO figure guide](results-NOVO/novo_56calls_20261130_v1/figure_guide_20261201.md). This branch includes selected analysis outputs. Reproducing the full runs requires additional local data and intermediate files.

## NCEMS rerun

The active NCEMS workflow is in [notebooks-NCEMS](notebooks-NCEMS/) and [src/NCEMS](src/NCEMS/). Start with the [runbook](src/NCEMS/README.md), [analysis plan](docs/plans/analysis_plan_NCEMS.md), [implementation plan](docs/plans/implemntation/implementation_plan_NCEMS.md) and [implementation status](docs/plans/implemntation/implementation_status_NCEMS.md).

```bash
PYTHONPATH=src .venv/bin/python -m NCEMS preflight --offline
PYTHONPATH=src .venv/bin/python -m NCEMS plan --dry-run
PYTHONPATH=src .venv/bin/python scripts/ncems/smoke_notebooks.py --fixtures
```

NCEMS pools the 23 applicant proposals into one analytical call. All three selected model families and all three proposal/review conditions are retained. Independent/persona proposals and reviews plus extraction use provider Batch APIs; sequential proposals and focus-diverse review chains use standard requests. Focus-diverse requests receive preceding reviews and ask for a distinct scientific evaluation focus. NCEMS scores remain part of the review form. Scientific audit approval is not required for ordinary measurement and diversity analysis.

Notebook Run All is read-only unless local analysis is explicitly enabled. Provider calls require a frozen run, checked inputs/bounds and a CLI `--live` action. See the runbook for the modern provider environment; the existing Python 3.9 `.venv` is insufficient for the newest Google request settings. Synthetic smoke results are not study findings.

## NOVO

NOVO retains its own configuration, source population and execution scope. See [notebooks-NOVO](notebooks-NOVO/), [analysis plan](docs/plans/analysis_plan_NOVO.md) and [implementation status](docs/plans/implemntation/implementation_status_NOVO.md). SPECTER2 is an explicit additional encoder branch for both studies; historical outputs remain separate.

## Historical workflow

[Analysis plan v2](docs/plans/analysis_plan_v2.md), the flat `src/*.py` orchestration, `src/run_condition.py` and `configs/pipeline_conditions.json` describe the earlier NCEMS workflow. They are preserved for historical reproduction and are not the entry point for the new experiment. Legacy generation/measurement artifacts remain under their existing archive paths; new NCEMS outputs use `data/NCEMS-data/generated`, `prepared`, `embeddings`, and `results/NCEMS` with explicit run/analysis versions.
