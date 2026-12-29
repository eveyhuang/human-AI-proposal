import copy
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'ncems'))
from fixtures.synthetic import FixtureEncoder,fixture_bundle
from NCEMS.measurement import build_views
from NOVO.measurement_pipeline import embed_records
from NOVO.panel_analysis import validate_embedding_records
from study_embeddings.factory import create_encoder


class DescriptorTests(unittest.TestCase):
    def test_no_weights_load_and_pins_required(self):
        with self.assertRaises(ValueError):create_encoder({'encoder_key':'specter2'})
        obj=create_encoder({'encoder_key':'specter2','encoder_revision':'a'*40,
            'tokenizer_revision':'b'*40,'adapter_revision':'c'*40})
        self.assertIsNone(obj._model)
        self.assertEqual(obj.descriptor()['adapter_id'],'allenai/specter2')

    def test_adapter_pooling_input_policy_isolate_cache(self):
        record=build_views(fixture_bundle()['proposal_measurements'])[0]
        with tempfile.TemporaryDirectory() as tmp:
            enc=FixtureEncoder('specter2');base=enc.descriptor()
            first=embed_records([record],enc,tmp)['records'][0]
            again=embed_records([record],enc,tmp)['records'][0]
            self.assertEqual(first['cache_key'],again['cache_key']);self.assertEqual(enc.calls,1)
            for field,value in [('adapter_revision','d'*40),('pooling','alternative'),('input_policy','alternative')]:
                changed=copy.deepcopy(base);changed[field]=value
                enc.descriptor=lambda:changed
                other=embed_records([record],enc,tmp)['records'][0]
                self.assertNotEqual(first['cache_key'],other['cache_key'])
            self.assertEqual(len(list(Path(tmp).rglob('*.json'))),4)

    def test_mixed_branches_do_not_enter_panel(self):
        record=build_views(fixture_bundle()['proposal_measurements'])[0]
        with tempfile.TemporaryDirectory() as tmp:
            a=embed_records([record],FixtureEncoder('biolinkbert'),tmp)['records']
            b=embed_records([record],FixtureEncoder('specter2'),tmp)['records']
            validate_embedding_records(a);validate_embedding_records(b)
            with self.assertRaises(ValueError):validate_embedding_records(a+b)


if __name__=='__main__':unittest.main()
