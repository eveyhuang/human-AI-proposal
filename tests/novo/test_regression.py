import json
from pathlib import Path
import tempfile
import unittest


class RegressionTests(unittest.TestCase):
    def test_legacy_metric_agreement(self):
        import numpy as np
        import diversity_facets as legacy
        from NOVO.diversity_inference import set_metrics
        rng=np.random.default_rng(1701)
        for n in (2,5,23):
            x=rng.normal(size=(n,32))
            actual=set_metrics(x)
            self.assertAlmostEqual(actual['spread'],legacy.mean_pairwise(x),places=12)
            self.assertAlmostEqual(actual['vendi_q1'],legacy.vendi_scores(x)[1],places=10)

    def test_strata_cannot_be_silently_pooled(self):
        from NOVO.novo_synthesis import average_replicates
        rows=[{'call_id':'c','family_id':'f','effect':1,'model':'a'},
              {'call_id':'c','family_id':'f','effect':2,'model':'b'}]
        with self.assertRaisesRegex(ValueError,'Stratify model'):average_replicates(rows)

    def test_secondary_support_and_reference(self):
        from NOVO.secondary_facets import secondary_facets
        h=[[1,0],[0,1]]
        result=secondary_facets(h,h,support_policy={'geometric_coverage':4,'vendi_profile':2})
        self.assertEqual(result['metrics']['geometric_coverage']['status'],'insufficient_support')
        with self.assertRaises(ValueError):secondary_facets(h,h,support_policy={'evenness_excess':2})

    def test_notebooks_are_valid_offline_interfaces(self):
        root=Path(__file__).resolve().parents[2]
        notebooks=sorted((root/'notebooks-NOVO').glob('*.ipynb'))
        # Template interfaces stay output-free; executed pilot reports are separate.
        templates={'00_ingest_validate.ipynb','00a_gen_proposals.ipynb','00b_gen_reviews.ipynb',
                   '00c_extract_rephrase.ipynb','01a_prepare_proposals.ipynb','01b_prepare_reviews.ipynb',
                   '02_facets_proposals.ipynb','03_facets_reviews.ipynb','04_synthesis.ipynb',
                   '04a_idea_counts_scaling.ipynb','04b_proposal_quality.ipynb','05_build_production_figures.ipynb'}
        self.assertTrue(templates<={p.name for p in notebooks})
        for path in notebooks:
            nb=json.loads(path.read_text())
            self.assertEqual(nb['nbformat'],4)
            for index,cell in enumerate(nb['cells']):
                if cell['cell_type']=='code':compile(''.join(cell['source']),f'{path.name}:{index}','exec')
            if path.name in templates:
                self.assertFalse(any(cell.get('outputs') for cell in nb['cells']))
            else:
                self.assertFalse(any(output.get('output_type')=='error' for cell in nb['cells'] for output in cell.get('outputs',[])))

    def test_production_figures_preserve_validation_and_path(self):
        from NOVO.production_figures import build_call_effects
        root=Path(__file__).resolve().parents[2]
        rows=[{'call_id':'synthetic-a','effect':-.3},{'call_id':'synthetic-b','effect':None}]
        with self.assertRaises(ValueError):
            build_call_effects(rows,analysis_version='test',endpoint='log ratio',output_root='/tmp',scientific_validation='validated')
        with tempfile.TemporaryDirectory(prefix='test-',dir=root/'results-NOVO') as directory:
            provisional=build_call_effects(rows,analysis_version='provisional',endpoint='log ratio',output_root=directory,scientific_validation='pending')
            self.assertEqual(provisional['scientific_validation'],'pending')
            result=build_call_effects(rows,analysis_version='test',endpoint='log ratio',output_root=directory,
                                      scientific_validation='synthetic',allow_development=True)
            self.assertEqual(result['supported_calls'],1)
            self.assertTrue(Path(result['figure']).read_bytes().startswith(b'%PDF'))


if __name__=='__main__':unittest.main()
