import copy
import tempfile
import unittest
from fixtures.synthetic import fixture_bundle,FixtureEncoder,p05_payload
from NCEMS.measurement import plan_sources,import_results,build_views
from NCEMS.prepare import proposals,reviews
from NOVO.panel_analysis import validate_embedding_records


class MeasurementTests(unittest.TestCase):
    def test_batch_planner_uses_frozen_measurement_contract(self):
        from NCEMS.config import load_config
        from NCEMS.measurement import plan_jobs
        from pathlib import Path
        cfg=load_config(Path(__file__).resolve().parents[2]/'configs/ncems/defaults_v1.yaml')
        cfg['run_id']='TEST_ONLY_MEASURE_PLAN'
        b=fixture_bundle()
        for stage in ('P05','P10'):
            report=plan_jobs(cfg,stage,b['sources'][stage])
            self.assertFalse(report['blocked'])
            self.assertEqual(len(report['jobs']),len(b['sources'][stage]))
            for job in report['jobs']:
                self.assertTrue(job['job_id'].startswith('ncems-'))
                self.assertEqual(job['provider'],'google')
                self.assertEqual(job['execution_route'],'batch')
                self.assertEqual(job['request']['model'],'gemini-3.8-flash')
                self.assertNotIn('overall_score',job['request']['prompt'])
                self.assertNotIn('criterion_scores',job['request']['prompt'])

    def test_human_deduplication_and_conflicts(self):
        b=fixture_bundle();p=b['proposals'][0]
        self.assertEqual(len(plan_sources([p,p])['P05']),1)
        q=copy.deepcopy(p);q['source_sections'][0]['text']='Changed science'
        with self.assertRaises(ValueError):plan_sources([p,q])

    def test_p10_without_p05_scores_retained_separately(self):
        b=fixture_bundle();row=b['review_measurements'][0]
        self.assertEqual(row['overall_score'],2)
        self.assertIn('10 samples',row['source_sections'][0]['text'])
        self.assertNotIn('Score:',row['source_sections'][0]['text'])
        self.assertEqual(row['measurement']['verification']['scientific_validation'],'unverified')
        with tempfile.TemporaryDirectory() as tmp:
            report=reviews(b['review_measurements'],FixtureEncoder(),tmp)
            self.assertFalse(report['blocked'])
            self.assertEqual(report['masters'][0]['overall_score'],2)
            self.assertEqual(len(report['panels']),8)
            validate_embedding_records(report['embeddings'])

    def test_unverified_components_and_missing_abstract_independent(self):
        b=fixture_bundle();source=b['sources']['P05'][0]
        payload=p05_payload(source['source_sections'][0]['text']);payload.pop('scientific_abstract')
        measured=import_results([source],{source['record_id']:payload},'P05')
        with tempfile.TemporaryDirectory() as tmp:
            report=proposals(measured,FixtureEncoder(),tmp)
            self.assertFalse(report['blocked'])
            abstract=next(r for r in report['embeddings'] if r['component']=='whole')
            methods=next(r for r in report['embeddings'] if r['component']=='methods')
            self.assertIsNone(abstract['vector']);self.assertEqual(abstract['presence_status'],'unresolved')
            self.assertIsNotNone(methods['vector']);self.assertFalse(methods['audited'])
            validate_embedding_records(report['embeddings'])

    def test_unknown_duplicate_and_missing_results(self):
        b=fixture_bundle();sources=b['sources']['P05'][:1]
        with self.assertRaises(ValueError):import_results(sources,{'wrong':{}},'P05')
        with self.assertRaises(ValueError):import_results(sources,[{'source_uid':sources[0]['record_id'],'payload':{}}]*2,'P05')
        with self.assertRaises(ValueError):import_results(sources,[{'source_uid':sources[0]['record_id'],'payload':{},
            'request':{'task':'component_extraction','source_sections':[{'section_id':'science','text':'wrong source'}]}}],'P05')
        measured=import_results(sources,{},'P05')
        with tempfile.TemporaryDirectory() as tmp:
            enc=FixtureEncoder();report=proposals(measured,enc,tmp)
            self.assertEqual(enc.calls,0)
            self.assertTrue(all(r['presence_status']=='failure' for r in report['embeddings']))

    def test_one_claim_one_whole_view_multicomponent(self):
        b=fixture_bundle();rows=build_views(b['review_measurements'][:1])
        whole=next(r for r in rows if r['component']=='whole' and r['stance']=='whole')
        self.assertEqual(whole['text'].count('Synthetic'),1)
        self.assertTrue(next(r for r in rows if r['component']=='methods' and r['stance']=='whole')['text'])
        self.assertTrue(next(r for r in rows if r['component']=='datasets' and r['stance']=='whole')['text'])


if __name__=='__main__':unittest.main()
