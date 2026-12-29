"""Versioned NCEMS result synthesis; no implicit legacy fallback."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from collections import defaultdict
from .inference import evaluate, support_hash


def _clean(value):
    if isinstance(value, dict): return {str(k): _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)): return [_clean(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value): return None
    if hasattr(value, "item"): return _clean(value.item())
    return value


def _write_json(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(_clean(value), indent=2, sort_keys=True, allow_nan=False) + "\n")
    tmp.replace(path)


def encoder_robustness(rows, support_registry):
    groups = defaultdict(dict)
    for row in rows:
        if row.get("target_uid"): continue
        key = tuple(row.get(k) for k in ("task", "model", "condition", "replicate", "representation", "component", "stance", "metric", "support_mode"))
        if row.get("encoder_key") in groups[key]: raise ValueError("Duplicate encoder metric result")
        groups[key][row.get("encoder_key")] = row
    result = []
    for key, group in sorted(groups.items(), key=lambda x: str(x[0])):
        primary, robust = group.get("biolinkbert"), group.get("specter2")
        row = dict(zip(("task", "model", "condition", "replicate", "representation", "component", "stance", "metric", "support_mode"), key))
        row.update(primary_effect=primary.get("effect") if primary else None,
                   robustness_effect=robust.get("effect") if robust else None,
                   status="pending_encoder_branch" if not primary or not robust else "unsupported")
        if primary and robust:
            p, r = support_registry.get(primary.get("support_hash")), support_registry.get(robust.get("support_hash"))
            row["same_support"] = p is not None and r is not None and p == r
            row["primary_support_hash"] = primary.get("support_hash")
            row["robustness_support_hash"] = robust.get("support_hash")
            if primary.get("effect") is not None and robust.get("effect") is not None:
                row["status"] = "supported_same_support" if row["same_support"] else "support_differs"
                row["direction_agrees"] = (primary["effect"] > 0) == (robust["effect"] > 0) and (primary["effect"] < 0) == (robust["effect"] < 0)
        result.append(row)
    return result


def analyze_secondary(prepared_reports, bundle, config):
    """Run configured geometric coverage and independently retained score data.

``config.analysis.coverage`` needs calibration_n/reference_n/threshold and
threshold_provenance. ``config.scoring_policy`` needs source_reference,
favorable_direction and overall_allowed_values. Missing declarations yield
explicit pending rows; no thresholds or favorable direction are inferred.
"""
    from .coverage import geometric_omission, calibrate_threshold
    from .outcomes import analyze as analyze_outcomes
    from .facets import normalize_records
    reports = prepared_reports if isinstance(prepared_reports, list) else [prepared_reports]
    embeddings = [row for report in reports for row in report.get("embeddings", [])]
    normalized = normalize_records(embeddings)
    groups = defaultdict(list)
    for row in normalized:
        if row["task"] == "proposals":
            groups[tuple(row[k] for k in ("encoder_key", "representation", "component", "stance"))].append(row)
    policy = config.get("analysis", {}).get("coverage", config.get("coverage", {}))
    required = ("calibration_n", "reference_n", "threshold", "threshold_provenance")
    coverage_rows = []
    for view, rows in sorted(groups.items(), key=str):
        human = [r for r in rows if r["origin"] == "human"]
        view_policy = dict(policy)
        if policy.get('threshold_rule') == 'human_calibration_to_reference_nn_q90_v1':
            calibrated = calibrate_threshold(human, calibration_n=policy['calibration_n'],
                reference_n=policy['reference_n'], quantile=policy.get('quantile',0.9), seed=policy.get('seed',20261120))
            if calibrated:
                view_policy.update(calibrated)
        ai = defaultdict(list)
        for row in rows:
            if row["origin"] == "ai": ai[tuple(row[k] for k in ("model", "condition", "replicate"))].append(row)
        for cell, candidates in sorted(ai.items(), key=str):
            metadata = {**dict(zip(("encoder_key", "representation", "component", "stance"), view)),
                        **dict(zip(("model", "condition", "replicate"), cell))}
            if any(view_policy.get(k) is None for k in required):
                reason = 'insufficient_human_calibration_support' if policy.get('threshold_rule') else 'frozen_coverage_partition_threshold_policy_required'
                coverage_rows.append({**metadata, "status": "unsupported" if policy.get('threshold_rule') else "pending", "reason": reason})
                continue
            result = geometric_omission(human, candidates, **{k: view_policy[k] for k in required}, seed=policy.get("seed", 20261120))
            if result["status"] != "supported": coverage_rows.append({**metadata, **result})
            else:
                for row in result["rows"]:
                    coverage_rows.append({**metadata, **row, "status": "supported", "partition": result["partition"],
                                          "support_hash": result["support_hash"], "threshold": result["threshold"],
                                          "threshold_provenance": result["threshold_provenance"]})
    scoring = config.get("scoring_policy", {})
    scores = {}
    for row in bundle.get("reviews", []) + [row for report in reports if report.get("task") == "reviews" for row in report.get("masters", [])]:
        if row.get("score_eligible") is False: continue
        uid = row.get("review_uid", row.get("sample_uid", row.get("source_uid", row.get("record_id"))))
        if not uid: continue
        if uid not in scores: scores[uid] = {**row, "review_uid": uid}
    funding = {row["proposal_uid"]: row.get("funded") for row in bundle.get("outcomes", [])}
    if not scoring.get("source_reference") or not scoring.get("overall_allowed_values") or scoring.get("favorable_direction") not in {"higher", "lower"}:
        outcome = {"score_panels": [], "outcome_summary": [{"status": "pending", "reason": "verified_overall_score_anchors_and_direction_required"}]}
    else:
        outcome = analyze_outcomes(list(scores.values()), funding, favorable_direction=scoring["favorable_direction"],
                                   allowed_values=scoring["overall_allowed_values"], seed=config.get("analysis", {}).get("seed", 20261120))
        if not outcome["outcome_summary"]:
            outcome["outcome_summary"] = [{"status": "pending", "reason": "matched_ai_score_panels_unavailable"}]
    return {"coverage": coverage_rows, **outcome}


def build(analysis_results, output_dir, *, metadata=None, inference_policy="descriptive_v1"):
    """Combine explicit result objects/files into JSON/CSV tables + manifest.

Accept one facets.compute result or a list (e.g. both encoder branches). Optional
score_panels/outcome_summary/coverage/yield tables are carried through. Inputs
are hashed. Unsupported/new-run cells remain explicit, never legacy-filled.
"""
    sources = analysis_results if isinstance(analysis_results, list) else [analysis_results]
    tables, registry, inputs = defaultdict(list), {}, []
    metadata = dict(metadata or {})
    for source in sources:
        if isinstance(source, (str, Path)):
            path = Path(source)
            source = json.loads(path.read_text())
            inputs.append({"path": str(path.resolve()), "hash": support_hash(source)})
        else: inputs.append({"hash": support_hash(source)})
        if not isinstance(source, dict): raise ValueError("Analysis source must be an object")
        if source.get("fixture_only") or source.get("manifest", {}).get("metadata", {}).get("fixture_only"):
            metadata["fixture_only"] = True
        for key, value in source.get("support_registry", {}).items():
            if key in registry and registry[key] != value: raise ValueError("Support hash collision")
            registry[key] = value
        for name in ("metric_rows", "presence", "attention", "contrasts", "score_panels", "outcome_summary", "coverage", "yield"):
            value = source.get(name, [])
            if isinstance(value, dict): value = value.get("rows", [value])
            if not isinstance(value, list): raise ValueError("Expected result table: " + name)
            tables[name].extend(value)
    tables["metric_rows"] = evaluate(tables["metric_rows"], inference_policy, registry)
    tables["contrasts"] = evaluate(tables["contrasts"], inference_policy, registry)
    # Scores are numeric source data, invariant to encoder. Separate per-encoder
    # analysis files must not duplicate them when combined into a synthesis.
    for name in ("score_panels", "outcome_summary"):
        unique = {}
        for row in tables[name]:
            key = tuple(row.get(k) for k in ("target_uid", "model", "condition", "replicate"))
            if key in unique and unique[key] != row:
                raise ValueError("Encoder branches disagree on numeric score table: " + name)
            unique[key] = row
        tables[name] = list(unique.values())
    if any(r.get('model') for r in tables['outcome_summary']):
        tables['outcome_summary']=[r for r in tables['outcome_summary'] if r.get('model') or r.get('reason')!='matched_ai_score_panels_unavailable']
    tables["encoder_robustness"] = encoder_robustness(tables["metric_rows"], registry)
    # Presence of unsupported geometric/domain cells is not a reason to invent values.
    supported = sum(r.get("status") == "supported" for r in tables["metric_rows"])
    unsupported = sum(r.get("status") != "supported" for r in tables["metric_rows"])
    manifest = {"schema_version": "ncems_synthesis_v1", "dataset": "NCEMS", "call_id": "ncems_pooled",
                "status": "interim" if unsupported or not supported else "complete_for_supplied_inputs",
                "supported_metric_cells": supported, "unsupported_metric_cells": unsupported,
                "input_hashes": inputs, "metadata": metadata,
                "scientific_validation": "unverified", "external_scientific_audit_required": False,
                "tables": {name: {"rows": len(rows), "hash": support_hash(rows), "json": name + ".json", "csv": name + ".csv"} for name, rows in tables.items()}}
    result = {"manifest": manifest, **dict(tables), "support_registry": registry}
    out = Path(output_dir); out.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        _write_json(out / (name + ".json"), rows)
        fields = sorted({key for row in rows for key in row})
        with (out / (name + ".csv")).open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for row in rows:
                writer.writerow({k: json.dumps(_clean(v), sort_keys=True) if isinstance(v, (dict, list, tuple)) else _clean(v) for k, v in row.items()})
    _write_json(out / "support_registry.json", registry)
    _write_json(out / "synthesis.json", result)
    _write_json(out / "result_manifest.json", manifest)
    return result
