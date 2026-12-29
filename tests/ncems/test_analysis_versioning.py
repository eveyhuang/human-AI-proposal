import copy
import json
from pathlib import Path
import tempfile
import unittest
from NCEMS.cli import analysis_config
from NCEMS.config import load_config

ROOT=Path(__file__).resolve().parents[2]

class AnalysisVersionTests(unittest.TestCase):
    def test_changed_analysis_requires_new_version_without_new_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            config=load_config(ROOT/'configs/ncems/defaults_v1.yaml')
            config.update(project_root=tmp,results_root=str(Path(tmp)/'results'),generated_root=str(Path(tmp)/'generated'))
            first=analysis_config(config,'TEST_ONLY','v1')
            override=Path(tmp)/'settings.json'
            override.write_text(json.dumps({'analysis':{'coverage':{'threshold':0.8,'threshold_provenance':'TEST_ONLY'}}}))
            with self.assertRaisesRegex(ValueError,'new --analysis version'):
                analysis_config(config,'TEST_ONLY','v1',override)
            second=analysis_config(config,'TEST_ONLY','v2',override)
            self.assertEqual(second['analysis']['coverage']['threshold'],0.8)
            self.assertEqual(first['models'],second['models'])
            restored=analysis_config(config,'TEST_ONLY','v2')
            self.assertEqual(second['analysis_config_hash'],restored['analysis_config_hash'])
    def test_generation_override_and_measurement_registry_drift_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            config=load_config(ROOT/'configs/ncems/defaults_v1.yaml')
            config.update(project_root=tmp,results_root=str(Path(tmp)/'results'),generated_root=str(Path(tmp)/'generated'))
            override=Path(tmp)/'settings.json';override.write_text(json.dumps({'analysis':{},'models':['unexpected']}))
            with self.assertRaisesRegex(ValueError,'only change'):
                analysis_config(config,'TEST_ONLY','v1',override)
            analysis_config(config,'TEST_ONLY','v1')
            registry=Path(tmp)/'generated/TEST_ONLY/measurements/registry.json'
            registry.parent.mkdir(parents=True);registry.write_text('{}')
            with self.assertRaisesRegex(ValueError,'measurement selection changed'):
                analysis_config(config,'TEST_ONLY','v1')

if __name__=='__main__':unittest.main()
