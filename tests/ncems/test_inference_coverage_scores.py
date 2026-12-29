import tempfile
import unittest
from pathlib import Path

from NCEMS.inference import evaluate, validate_policy
from NCEMS.coverage import geometric_omission, linked_match
from NCEMS.outcomes import analyze
from NCEMS.facets import compute
from NCEMS.synthesis import build, analyze_secondary
from NCEMS.figures import build as build_figures
from analysis_fixtures import records


class InferenceCoverageScoresTests(unittest.TestCase):
    def test_descriptive_and_family(self):
        rows = [{"effect": -.2, "primary": True, "task": "proposals", "condition": "G-independent", "draw_effects": [-.1, -.3]},
                {"effect": -.3, "primary": False, "task": "proposals", "condition": "G-sequential-different"}]
        result = evaluate(rows)
        self.assertIsNone(result[0]["p_value"])
        self.assertIsNone(result[0]["p_adjusted"])
        self.assertEqual(result[0]["family_size"], 9)
        self.assertEqual(result[0]["interval_type"], "matched_without_replacement_sensitivity_range")
        self.assertEqual(result[1]["between_chain_variance_status"], "between_chain_variance_unavailable")
        with self.assertRaisesRegex(ValueError, "exchangeability"):
            validate_policy("paired_sign_flip_v1")

    def test_signflip_requires_independent_units(self):
        policy = {"name": "paired_sign_flip_v1", "exchangeability": "Independent unit effects symmetric under null",
                  "unit": "independent_target", "reviewer_dependence": "Synthetic independent reviewers", "estimand": "mean paired difference", "null": "zero", "draws": 99}
        row = {"effect": -.4, "primary": True, "task": "reviews", "condition": "R-independent", "independent_unit_effects": [{"unit_id": str(i), "effect": -.4} for i in range(6)]}
        output = evaluate([row], policy)[0]
        self.assertLess(output["p_value"], .1)
        self.assertGreaterEqual(output["p_adjusted"], output["p_value"])
        sequential = dict(row, task="proposals", condition="G-sequential-different")
        self.assertIsNone(evaluate([sequential], policy)[0]["p_value"])
        self.assertEqual(evaluate([sequential], policy)[0]["inference_status"], "unsupported_sequential_unit")

    def test_geometric_partitions_and_linked_evidence(self):
        h = [{"sample_uid": "h" + str(i), "vector": [1, i / 10]} for i in range(8)]
        a = [{"sample_uid": "a" + str(i), "vector": [0, 1]} for i in range(3)]
        output = geometric_omission(h, a, calibration_n=2, reference_n=3, threshold=.1, threshold_provenance="synthetic frozen threshold")
        part = output["partition"]
        self.assertFalse(set(part["C"]) & set(part["H"]))
        self.assertFalse(set(part["T"]) & set(part["H"]))
        self.assertEqual(len(part["A"]), len(part["H"]))
        self.assertEqual(output["matching_status"], "geometric_screening_unvalidated")
        self.assertTrue(all(r["excess_omission"] == 1 for r in output["rows"]))
        missing = geometric_omission(h, [{"sample_uid": "missing", "vector": None}], calibration_n=2, reference_n=3, threshold=.1, threshold_provenance="fixture")
        self.assertEqual(missing["status"], "unsupported")
        self.assertEqual(missing["rows"], [])
        self.assertIsNone(linked_match(["rq-method", "method-data"], {"a": ["rq-method"]})["match"])
        linked = linked_match(["rq-method", "method-data"], {"a": ["rq-method"], "b": ["method-data"]}, scientific_validation="validated")
        self.assertFalse(linked["match"])

    def test_scores_matched_and_direction(self):
        source = []
        for origin in ("human", "ai"):
            for target, base in (("t1", 1), ("t2", 4)):
                for i in range(2 if origin == "human" else 3):
                    source.append({"review_uid": origin + target + str(i), "proposal_uid": target, "origin": origin,
                                   "model": "gpt-5.6-sol", "condition": "R-independent", "score": base})
        result = analyze(source, {"t1": 1, "t2": 0}, favorable_direction="lower", allowed_values=[1, 2, 3, 4, 5])
        self.assertEqual(result["outcome_summary"][0]["human_auc"], 1)
        self.assertEqual(result["outcome_summary"][0]["ai_auc"], 1)
        self.assertTrue(all(p["matched_n"] == 2 for p in result["score_panels"]))
        oneclass = analyze(source, {"t1": 1, "t2": 1}, favorable_direction="higher", allowed_values=[1, 2, 3, 4, 5])
        self.assertEqual(oneclass["outcome_summary"][0]["reason"], "both_outcome_classes_required")
        with self.assertRaisesRegex(ValueError, "direction"):
            analyze(source, {}, favorable_direction=None, allowed_values=[1, 2, 3, 4, 5])

    def test_synthesis_and_figures(self):
        result = compute(records(), config={"metrics": ["spread", "vendi_q1"], "matching_draws": 2, "reference_draws": 2})
        with tempfile.TemporaryDirectory(prefix="ncems-analysis-fixture-") as directory:
            out = build(result, Path(directory) / "tables", metadata={"fixture_only": True})
            self.assertTrue((Path(directory) / "tables" / "result_manifest.json").exists())
            self.assertTrue(any(r["status"] == "supported_same_support" for r in out["encoder_robustness"]))
            figures = build_figures(Path(directory) / "tables", Path(directory) / "figures")
            self.assertGreaterEqual(len(figures["artifacts"]), 8)
            self.assertTrue(all(Path(p).stat().st_size > 1000 for a in figures["artifacts"] for p in a["files"]))
            self.assertTrue(all(r["p_value"] is None for r in out["metric_rows"]))
            self.assertTrue(all("SYNTHETIC FIXTURE" in a["caption"] for a in figures["artifacts"]))

    def test_secondary_pipeline_requires_frozen_policy(self):
        prepared = {"task": "proposals", "embeddings": [r for r in records() if r["task"] == "proposals"], "masters": []}
        pending = analyze_secondary(prepared, {"reviews": [], "outcomes": []}, {})
        self.assertTrue(all(r["status"] == "pending" for r in pending["coverage"]))
        self.assertEqual(pending["outcome_summary"][0]["status"], "pending")
        configured = analyze_secondary(prepared, {"reviews": [], "outcomes": []}, {"analysis": {"coverage": {
            "calibration_n": 2, "reference_n": 1, "threshold": .2, "threshold_provenance": "synthetic predeclared"}}})
        self.assertTrue(any(r["status"] == "supported" for r in configured["coverage"]))
        # Missing datasets leave too few disjoint human sources and stay unsupported.
        self.assertTrue(any(r["status"] == "unsupported" for r in configured["coverage"]))

    def test_cli_analysis_preparation_integration(self):
        import json
        from fixtures.synthetic import fixture_bundle, FixtureEncoder
        from NCEMS import prepare
        from NCEMS.cli import do_analyze, do_synthesize, prepared_path
        from NCEMS.contracts import write_json
        data = fixture_bundle()
        with tempfile.TemporaryDirectory(prefix="ncems-analysis-cli-fixture-") as directory:
            root = Path(directory)
            config = {"prepared_root": str(root / "prepared"), "generated_root": str(root / "generated"), "results_root": str(root / "results"),
                      "analysis": {"inference_policy": "descriptive_v1", "metrics": ["spread", "vendi_q1"], "reference_draws": 2,
                                   "matching_draws": 2, "coverage": {"calibration_n": 2, "reference_n": 1, "threshold": .2,
                                                                      "threshold_provenance": "synthetic frozen threshold"}},
                      "scoring_policy": {"source_reference": "TEST_ONLY", "favorable_direction": "higher", "overall_allowed_values": [2, 3]}}
            human = [r for r in data["sources"]["P10"] if r["origin"] == "human"]
            targets = sorted({r["proposal_uid"] for r in human})
            write_json(root / "generated" / "TEST_ONLY" / "inputs.json", {"reviews": human, "outcomes": [{"proposal_uid": t, "funded": i % 2} for i, t in enumerate(targets)]})
            for encoder in ("biolinkbert", "specter2"):
                for task in ("proposals", "reviews"):
                    measurements = data["proposal_measurements" if task == "proposals" else "review_measurements"]
                    getattr(prepare, task)(measurements, FixtureEncoder(encoder), root / "cache" / encoder,
                                          output_dir=prepared_path(config, "TEST_ONLY", "TEST_ONLY", task, encoder))
            analyzed = do_analyze(config, "TEST_ONLY", "TEST_ONLY", "all", "all")
            self.assertEqual(len(analyzed["reports"]), 2)
            report = json.loads(Path(analyzed["reports"]["biolinkbert"]).read_text())
            self.assertTrue(any(r["status"] == "supported" for r in report["coverage"]))
            self.assertTrue(report["score_panels"])
            self.assertEqual(report["outcome_summary"][0]["human_auc"], .5)
            saved = do_synthesize(config, "TEST_ONLY", "TEST_ONLY")
            self.assertTrue(saved["manifest"]["metadata"]["fixture_only"])
            self.assertEqual(len(saved["outcome_summary"]), 1)  # numeric scores not duplicated per encoder


if __name__ == "__main__": unittest.main()
