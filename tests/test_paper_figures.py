"""Check manuscript figure provenance and color conventions using saved analysis data."""
import base64
import hashlib
import json
from pathlib import Path
import unittest

from paper_figures import BLUES, HUMAN, ORDER, EXTRA, row_style

ROOT = Path(__file__).resolve().parents[1]
NOVO = ROOT / "results-NOVO/novo_56calls_20261130_v1"
JOINT = NOVO / "manuscript_figures_20261215"
NCEMS = ROOT / "results-NCEMS/figures/production/manuscript_20261215"


class FigureConventions(unittest.TestCase):
    def test_conditions_keep_colors_and_markers_across_studies(self):
        for name, color in zip(("Human", "Independent", "Sequential", "Persona"), (HUMAN, *BLUES)):
            rows = [row_style("neighbors", name, 0, i) for i in (0, 1)]
            self.assertEqual(rows[0], rows[1])
            self.assertEqual(rows[0][0], color)
        marks = {row_style("groups", c, i)[1] for i, c in
                 enumerate(("Human", "Independent", "Sequential", "Persona"))}
        self.assertEqual(len(marks), 4)


@unittest.skipUnless((JOINT / "figure_manifest.json").is_file(), "Run the joint notebook first")
class FigureProvenance(unittest.TestCase):
    def test_no_change_in_effects_or_inference(self):
        for filename in ("panels.json", "exploratory_tests.json"):
            old = NOVO / "comparison_slides_20261214" / filename
            self.assertEqual(json.loads(old.read_text()), json.loads((JOINT / filename).read_text()))

    def test_saved_outputs_per_study(self):
        sets = []
        for directory in (JOINT, NCEMS, JOINT / "NOVO"):
            manifest = json.loads((directory / "figure_manifest.json").read_text())
            sets.append(set(manifest["files"]))
            self.assertTrue((directory / "manuscript_figures.pdf").is_file())
            for key, item in manifest["files"].items():
                for suffix in (".png", ".pdf", ".svg"):
                    self.assertGreater((directory / (key + suffix)).stat().st_size, 1000)
                digest = hashlib.sha256((directory / (key + ".png")).read_bytes()).hexdigest()
                self.assertEqual(digest, item["png_sha256"])
            if directory != JOINT / "NOVO":
                execution = json.loads((directory / "notebook_execution.json").read_text())
                self.assertEqual(execution["status"], "completed")
                notebook = json.loads((ROOT / execution["notebook"]).read_text())
                embedded = {hashlib.sha256(base64.b64decode(o["data"]["image/png"])).hexdigest()
                            for c in notebook["cells"] for o in c.get("outputs", [])
                            if "image/png" in o.get("data", {})}
                self.assertSetEqual(embedded, {m["png_sha256"] for m in manifest["files"].values()})
        self.assertSetEqual(sets[0], set(ORDER + EXTRA))
        self.assertSetEqual(sets[0], sets[1] | sets[2])
