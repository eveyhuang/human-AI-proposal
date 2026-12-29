import copy
import math
import unittest

from NCEMS.facets import compute, normalize_records
from analysis_fixtures import records


class FacetsTests(unittest.TestCase):
    def settings(self, **extra):
        return {"metrics": ["spread", "vendi_q1", "ripley_excess", "coverage", "wasserstein"],
                "matching_draws": 3, "reference_draws": 4, **extra}

    def test_known_spread_and_vendi(self):
        source = []
        for origin, vectors in (("human", [[1, 0], [0, 1]]), ("ai", [[1, 0], [1, 0]])):
            for i, vector in enumerate(vectors):
                source.append({"sample_uid": origin + str(i), "origin": origin, "task": "proposals", "encoder_key": "biolinkbert",
                               "representation": "scientific_abstract_v1", "component": "whole", "stance": "whole",
                               "model": "gpt-5.6-sol", "condition": "G-independent", "vector": vector})
        result = compute(source, config=self.settings())
        rows = {r["metric"]: r for r in result["metric_rows"]}
        self.assertEqual(rows["spread"]["human_value"], 1)
        self.assertEqual(rows["spread"]["ai_value"], 0)
        self.assertIsNone(rows["spread"]["effect"])
        self.assertEqual(rows["spread"]["difference_sensitivity"], -1)
        self.assertAlmostEqual(rows["vendi_q1"]["effect"], -math.log(2))
        self.assertEqual(rows["coverage"]["reason"], "insufficient_support")
        self.assertAlmostEqual(rows["wasserstein"]["effect"], .5)
        self.assertIn("integrated_neighbor_excess", rows["ripley_excess"]["formula_version"])
        self.assertNotIn("slope", rows["ripley_excess"]["formula_version"])

    def test_panels_presence_and_common_support(self):
        result = compute(records(), config=self.settings())
        missing = [r for r in result["presence"] if r["task"] == "proposals" and r["component"] == "datasets"]
        self.assertTrue(missing)
        self.assertTrue(all(r["absent"] == 1 and r["present"] == 3 for r in missing))
        panels = [r for r in result["metric_rows"] if r["task"] == "reviews" and r["target_uid"] and r["metric"] == "spread"]
        self.assertEqual({r["matched_n"] for r in panels}, {2, 3})
        aggregate = [r for r in result["metric_rows"] if r["task"] == "reviews" and not r["target_uid"] and r["metric"] == "spread"]
        self.assertTrue(all(r["target_n"] == 2 for r in aggregate))
        self.assertTrue(all(r["aggregation"] == "equal_supported_target_weight" for r in aggregate))
        component = [r for r in result["contrasts"] if r["contrast_axis"] == "component" and r["metric"] == "spread"]
        self.assertTrue(component)
        self.assertTrue(all(r["matched_n"] == 3 for r in component))
        stances = [r for r in result["contrasts"] if r["contrast_axis"] == "stance" and r["metric"] == "spread"]
        self.assertTrue(stances)
        self.assertTrue(all(r["left_view"][2] == "weakness" and r["right_view"][2] == "strength" for r in stances))
        aggregate_stances = [r for r in stances if not r["target_uid"]]
        self.assertTrue(all(r["target_n"] == 2 for r in aggregate_stances))
        self.assertTrue(all(len(r["supported_target_ids"]) == len(set(r["supported_target_ids"])) for r in aggregate_stances))
        for support in result["support_registry"].values():
            for draw in support.get("draws", []):
                self.assertEqual(len(draw["human"]), len(set(draw["human"])))
                self.assertEqual(len(draw["ai"]), len(set(draw["ai"])))

    def test_duplicate_claims_and_mixed_dimension_rejected(self):
        data = records()
        with self.assertRaisesRegex(ValueError, "Duplicate source/view"):
            normalize_records(data + [data[0]])
        changed = copy.deepcopy(data); changed[0]["vector"] = [1, 0, 0]
        with self.assertRaisesRegex(ValueError, "Inconsistent dimensions"):
            normalize_records(changed)
        changed = copy.deepcopy(data); changed[0]["vector"] = [0, 0]
        with self.assertRaisesRegex(ValueError, "nonzero"):
            normalize_records(changed)

    def test_missing_row_is_unresolved_not_absent(self):
        data = records()
        data = [r for r in data if not (r["sample_uid"] == "fixture:h:1" and r["component"] == "methods")]
        result = compute(data, config=self.settings(metrics=["spread"]))
        counts = next(r for r in result["presence"] if r["task"] == "proposals" and r["origin"] == "human" and r["component"] == "methods")
        self.assertEqual(counts["unresolved"], 1)
        self.assertEqual(counts["absent"], 0)

    def test_literature_metrics_need_compatible_map(self):
        result = compute(records(), config=self.settings(metrics=["simpson_categorical", "region_coverage", "mesh_coverage"]))
        self.assertTrue(all(r["effect"] is None for r in result["metric_rows"]))
        self.assertTrue(any(r["reason"] == "compatible_literature_mapping_unavailable" for r in result["metric_rows"]))

    def test_unreturned_scheduled_slot_remains_in_denominator(self):
        expected = [{"sample_uid": "fixture:missing", "task": "proposals", "origin": "ai", "model": "gpt-5.6-sol",
                     "condition": "G-independent", "replicate": 1, "slot": 5}]
        result = compute(records(), config=self.settings(metrics=["spread"]), expected_members=expected)
        row = next(r for r in result["presence"] if r["task"] == "proposals" and r["condition"] == "G-independent" and r["component"] == "whole")
        self.assertEqual(row["native_n"], 5)
        self.assertEqual(row["unresolved"], 1)
        self.assertEqual(row["present_fraction_eligible"], .8)
        self.assertEqual(row["denominator_status"], "declared_eligible")

    def test_nine_primary_cells_preserve_unreturned_models(self):
        additional = []
        source = records()
        for row in source:
            if row["origin"] != "ai" or row["encoder_key"] != "biolinkbert" or row["component"] != "whole" or row["stance"] != "whole": continue
            for model in ("claude-opus-5-5", "gemini-4-carbon"):
                additional.append({k: v for k, v in dict(row, sample_uid=row["sample_uid"] + model, model=model).items() if k not in {"vector", "presence_state", "representation", "component", "stance", "encoder_key"}})
        result = compute(source, config=self.settings(metrics=["spread", "vendi_q1"]), expected_members=additional)
        primary = [r for r in result["metric_rows"] if r["primary"] and not r["target_uid"]]
        self.assertEqual(len(primary), 9)
        self.assertEqual(sum(r["status"] == "unsupported" for r in primary), 6)


if __name__ == "__main__": unittest.main()
