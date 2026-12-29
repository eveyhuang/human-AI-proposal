"""Regression checks from the November 23 rendered-request review. Offline only."""
import copy
from types import SimpleNamespace
import unittest
from runtime_fixtures import config,bundle,proposal_output
from NCEMS.generation import plan,build_request
from NCEMS.batch import build_payload
from NCEMS.call_packet import _length_policy
from NOVO.provider_adapters.google import generate

class RequestReviewTests(unittest.TestCase):
    def setUp(self):
        self.config=config('TEST_ONLY_REQUEST_REVIEW')
        self.bundle=bundle()
        self.bundle['call_packet']['background']='TEST_ONLY central mesoscale scientific background.'
        for i,p in enumerate(self.bundle['proposals']):p['title']=f'TEST_ONLY target scientific title {i}.'
        self.report=plan(self.config,self.bundle)

    def test_background_reaches_every_condition_once_without_target_leakage(self):
        background=self.bundle['call_packet']['background']
        targets={p['proposal_uid']:p for p in self.bundle['proposals']}
        for job in self.report['jobs']:
            prompt=job['request']['prompt']
            self.assertEqual(prompt.count(background),1)
            if job['task']=='proposal':self.assertNotIn('target scientific title',prompt)
            else:
                self.assertIn(targets[job['target_id']]['title'],prompt)
                self.assertNotIn(job['target_id'],prompt)

    def test_complete_one_pass_base_inherited_and_condition_context_separate(self):
        jobs=self.report['jobs']
        for model in self.config['models']:
            p=next(j for j in jobs if j['model']==model and j['condition']=='G-independent')
            persona=next(j for j in jobs if j['model']==model and j['condition']=='G-persona')
            seed=next(j for j in jobs if j['model']==model and j['condition']=='G-sequential-different')
            self.assertTrue(persona['request']['prompt'].startswith(p['request']['prompt']))
            self.assertEqual(seed['request']['prompt'],p['request']['prompt'])
            self.assertNotEqual(seed['job_id'],p['job_id'])
            self.assertEqual(seed['execution_route'],'standard')
            self.assertEqual(persona['execution_route'],'batch')
            self.assertIn('one complete',p['request']['prompt'])
            self.assertIn('memory_summary',p['request']['prompt'])
            for job in jobs:
                if job['model']!=model or job['task']!='review':continue
                self.assertEqual(job['execution_route'],'standard' if job['condition']=='R-focus-diverse' else 'batch')
                payload=job['request']['_payload']
                self.assertEqual('SANITIZED_REVIEWER_PROFILE' in payload,job['condition']=='R-persona')
                self.assertNotIn('FOCUS_NAME_AND_OPERATIONAL_DEFINITION',payload)
                self.assertEqual('ORDERED_PREVIOUS_REVIEWS' in payload,job['condition']=='R-focus-diverse' and job['slot_index']>1)
                self.assertNotIn('ORDERED_PREVIOUS_PROPOSALS',payload)

    def test_gemini_sequential_and_batch_match_explicit_json_control(self):
        job=next(j for j in self.report['jobs'] if j['model']=='gemini-4-carbon' and j['condition']=='G-sequential-different' and j['slot_index']==2)
        request=build_request(job,{job['dependencies'][0]:proposal_output()})
        captured={}
        def create(**kwargs):
            captured.update(kwargs)
            return {'status':'completed','model':job['model'],'output_text':'{}','usage':{}}
        generate(request,client=SimpleNamespace(interactions=SimpleNamespace(create=create)))
        baseline=next(j for j in self.report['jobs'] if j['model']==job['model'] and j['condition']=='G-independent')
        wire=build_payload(baseline['request'],'TEST_ONLY')
        self.assertEqual(captured['response_format']['mime_type'],wire['config']['response_mime_type'])
        self.assertEqual(captured['response_format'],{'type':'text','mime_type':'application/json'})
        self.assertNotIn('response_mime_type',captured)
        self.assertEqual(captured['generation_config']['max_output_tokens'],wire['config']['max_output_tokens'])
        self.assertEqual(captured['generation_config']['thinking_level'],wire['config']['thinking_config']['thinking_level'])
        legacy=copy.deepcopy(request);legacy.pop('response_mime_type');captured.clear()
        generate(legacy,client=SimpleNamespace(interactions=SimpleNamespace(create=create)))
        self.assertNotIn('response_format',captured)

    def test_soft_lengths_use_pooled_main_text_and_score_free_narratives(self):
        proposals=[{'raw_record':{'full_draft':' '.join(['word']*n),'abstract':'do not double count'}} for n in [100,200,300]]
        policy=_length_policy(proposals,'proposal')
        self.assertEqual((policy['target_words'],policy['soft_min_words'],policy['soft_max_words']),(200,160,240))
        self.assertFalse(policy['hard_limit'])
        reviews=[{'review_sections':[{'text':'one two'},{'text':'three four'}],'overall_score':5}]
        self.assertEqual(_length_policy(reviews,'review')['target_words'],4)

if __name__=='__main__':unittest.main()
