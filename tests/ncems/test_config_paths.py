import copy
from pathlib import Path
import tempfile
import unittest
from NCEMS.config import load_config, validate_config
from NCEMS.paths import find_project_root, resolve_path, PathPolicyError

ROOT=Path(__file__).resolve().parents[2]

class ConfigPathsTests(unittest.TestCase):
    def setUp(self): self.config=load_config(ROOT/'configs/ncems/defaults_v1.yaml')
    def test_complete_design_offline(self):
        report=validate_config(self.config)
        self.assertTrue(report['valid']);self.assertFalse(report['ready'])
        self.assertFalse(validate_config(self.config,'live')['valid'])
    def test_scope_cannot_silently_shrink(self):
        for key in ['models','enabled_proposal_conditions','enabled_review_conditions']:
            c=copy.deepcopy(self.config);c[key]=c[key][:1]
            self.assertFalse(validate_config(c)['valid'])
    def test_batch_sequential_rejected(self):
        self.config['execution']['sequential_proposals']='provider_batch'
        self.assertFalse(validate_config(self.config)['valid'])
    def test_root_and_traversal(self):
        self.assertEqual(find_project_root(ROOT/'notebooks-NCEMS'),ROOT)
        with self.assertRaises(PathPolicyError): resolve_path(ROOT,'../escape')
        with self.assertRaises(PathPolicyError): resolve_path(ROOT,'results-NOVO',within=ROOT/'results/NCEMS')
    def test_symlink_escape(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'link').symlink_to('/tmp')
            with self.assertRaises(PathPolicyError): resolve_path(root,'link/elsewhere')

if __name__=='__main__': unittest.main()
