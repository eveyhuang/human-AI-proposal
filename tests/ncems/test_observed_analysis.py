import json
import tempfile
import unittest
from pathlib import Path
import numpy as np
from NCEMS.coverage import calibrate_threshold
from NCEMS.literature import attach
from NOVO.core_edge_analysis import partitions


class ObservedAnalysisTests(unittest.TestCase):
    def test_calibration_does_not_use_held_out_vectors(self):
        rows = [{'sample_uid':str(i),'vector':[1,i/20]} for i in range(23)]
        policy = dict(calibration_n=6,reference_n=8,seed=20261120)
        first = calibrate_threshold(rows,**policy)
        held_out = set(partitions([r['sample_uid'] for r in rows],**policy)['T'])
        changed = [dict(r,vector=[-1,100]) if r['sample_uid'] in held_out else r for r in rows]
        self.assertEqual(first,calibrate_threshold(changed,**policy))
        self.assertIsNone(calibrate_threshold(rows[:14],**policy))

    def test_literature_assignment_and_report_agree(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            np.save(root/'vectors.npy',np.asarray([[1,0],[0,1],[-1,0]],dtype=np.float32))
            np.save(root/'regions.npy',np.array([2,1,0]))
            (root/'index.json').write_text(json.dumps([{'pmid':str(i),'mesh_terms':['m'+str(i)]} for i in range(3)]))
            manifest={'encoder_key':'test','corpus_hash':'corpus','map_hash':'map','n_regions_total':3,'policy':{},
                      'files':{n:str(root/n) for n in ('vectors.npy','regions.npy')},'article_index':str(root/'index.json')}
            (root/'manifest.json').write_text(json.dumps(manifest))
            report={'encoder_key':'test','embeddings':[{'vector':[0,1]},{'vector':None}]}
            attach(report,root/'manifest.json',root/'output')
            self.assertEqual(report['embeddings'][0]['region_id'],1)
            self.assertEqual(report['embeddings'][0]['literature_nearest_pmids'][0],'1')
            self.assertNotIn('region_id',report['embeddings'][1])
            saved=json.loads((root/'output/preparation.json').read_text())
            self.assertEqual(saved['embeddings'],json.loads((root/'output/embeddings.json').read_text()))
            with self.assertRaisesRegex(ValueError,'encoders must match'):
                attach({'encoder_key':'wrong'},root/'manifest.json',root/'output')

    def test_preparation_finalizes_mapping_before_immutable_write(self):
        from fixtures.synthetic import fixture_bundle,FixtureEncoder
        from NCEMS.prepare import proposals
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            np.save(root/'vectors.npy',np.eye(4,dtype=np.float32))
            np.save(root/'regions.npy',np.arange(4))
            (root/'index.json').write_text(json.dumps([{'pmid':str(i),'mesh_terms':['m'+str(i)]} for i in range(4)]))
            manifest={'encoder_key':'biolinkbert','corpus_hash':'test','map_hash':'test','n_regions_total':4,'policy':{},
                      'files':{n:str(root/n) for n in ('vectors.npy','regions.npy')},'article_index':str(root/'index.json')}
            path=root/'manifest.json';path.write_text(json.dumps(manifest))
            sources=fixture_bundle()['proposal_measurements'][:2]
            report=proposals(sources,FixtureEncoder(),root/'cache',output_dir=root/'out',literature_manifest=path)
            saved=json.loads((root/'out/embeddings.json').read_text())
            self.assertEqual(saved,report['embeddings'])
            self.assertTrue(all('region_id' in row for row in saved if row['vector'] is not None))
            repeated=proposals(sources,FixtureEncoder(),root/'cache',output_dir=root/'out',literature_manifest=path)
            self.assertEqual(repeated['manifest_hash'],report['manifest_hash'])
