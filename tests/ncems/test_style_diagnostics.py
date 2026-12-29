"""Checks for leakage-prone adjustment and exact legacy/panel compatibility."""
import ast
from pathlib import Path
import re

import numpy as np
import pandas as pd

from NCEMS.style_diagnostics import CONDITIONS, adjusted_vectors, panel_ratios, surface_features


def test_legacy_surface_definition_is_exact():
    tree = ast.parse((Path(__file__).resolve().parents[2] / "src/proposal_comparison.py").read_text())
    function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "simple_style_features")
    namespace = {"pd": pd, "re": re}
    exec(compile(ast.Module(body=[function], type_ignores=[]), "legacy", "exec"), namespace)
    texts = ["", "RNA-seq: 3 targets, 7 datasets. Why?", "Mixed CASE\nline; αβ 25%. No endpoint"]
    expected = namespace["simple_style_features"](pd.Series(texts))
    pd.testing.assert_frame_equal(pd.DataFrame([surface_features(t) for t in texts]), expected)


def test_constant_features_leave_vectors_unchanged():
    rng = np.random.default_rng(12)
    e = rng.normal(size=(50, 12)); e /= np.linalg.norm(e, axis=1)[:, None]
    adjusted, folds, r2 = adjusted_vectors(np.ones((50, 8)), e, np.repeat([0, 1], 25))
    np.testing.assert_allclose(adjusted, e, atol=1e-14)
    assert set(folds) == set(range(5))
    assert abs(r2) < 1e-12


def test_adjustment_reduces_known_surface_association():
    rng = np.random.default_rng(22)
    x = rng.normal(size=(100, 1))
    e = np.column_stack([np.ones(100)*5, x[:, 0], rng.normal(0, .05, size=(100, 5))])
    e /= np.linalg.norm(e, axis=1)[:, None]
    adjusted, _, r2 = adjusted_vectors(x, e, np.repeat([0, 1], 50), alpha=1)
    assert r2 > .9
    assert adjusted[:, 1].std() < e[:, 1].std() * .15
    np.testing.assert_allclose(np.linalg.norm(adjusted, axis=1), 1)


def test_same_vectors_and_panels_give_unit_diversity_ratios():
    e = np.eye(3); vectors = np.vstack([e, e]); ids = list("abcdef")
    registry = {f"proposal|{c}|whole": {"human_ids": ids[:3], "ai_pool_ids": ids[3:],
                "ai_panel_indices": [[0, 1, 2], [2, 0, 1]]} for c in CONDITIONS}
    for ratios in panel_ratios(vectors, ids, registry).values():
        np.testing.assert_allclose(ratios, 1)
