import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]

class NotebookIntegrationTests(unittest.TestCase):
    def test_nine_notebooks_execute_real_services_offline(self):
        spec=importlib.util.spec_from_file_location('ncems_smoke',ROOT/'scripts/ncems/smoke_notebooks.py')
        smoke=importlib.util.module_from_spec(spec);spec.loader.exec_module(smoke)
        with tempfile.TemporaryDirectory(prefix='ncems-e2e-') as tmp:
            report=smoke.execute(Path(tmp),cwd=ROOT/'notebooks-NCEMS')
            self.assertEqual(report['notebooks'],9);self.assertEqual(report['stages'],9)
            self.assertGreater(report['figures'],0)
            saved=json.loads((Path(tmp)/'synthesis/synthesis.json').read_text())
            self.assertTrue(saved['metric_rows'])
            self.assertTrue(any(r.get('effect') is not None for r in saved['metric_rows']))
            self.assertTrue(all(r.get('p_value') is None for r in saved['metric_rows']))
    def test_valid_cells_and_no_failed_saved_outputs(self):
        for path in (ROOT/'notebooks-NCEMS').glob('*.ipynb'):
            notebook=json.loads(path.read_text())
            for cell in notebook['cells']:
                if cell['cell_type']=='code':
                    text=''.join(cell['source']);compile(text,str(path),'exec')
                    self.assertFalse(any(o.get('output_type')=='error' for o in cell['outputs']))
                    if cell['outputs']:
                        self.assertIsInstance(cell['execution_count'],int)
                    self.assertNotIn('run_proposal_expansion',text)
                    self.assertNotIn('from rephrase',text)

if __name__=='__main__':unittest.main()
