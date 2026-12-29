#!/bin/sh
# No provider dispatch; local scientific weights must already be cached.
set -eu
cd "$(dirname "$0")/../.."
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONPATH="data/NOVO-data/prepared/novo_12calls_20261128_v1/runtime_deps:src"
NOVO_PYTHON="${NOVO_PYTHON:-.venv/bin/python}"
"$NOVO_PYTHON" scripts/novo/analyze_12_calls.py prepare
"$NOVO_PYTHON" scripts/novo/analyze_12_calls.py embed --encoder biolinkbert
"$NOVO_PYTHON" scripts/novo/analyze_12_calls.py embed --encoder specter2
"$NOVO_PYTHON" scripts/novo/analyze_12_calls.py analyze
"$NOVO_PYTHON" scripts/novo/analyze_12_calls.py figures
"$NOVO_PYTHON" scripts/novo/analyze_12_calls.py report
"$NOVO_PYTHON" scripts/novo/analyze_12_calls.py verify
"$NOVO_PYTHON" scripts/novo/execute_12_call_notebooks.py
