"""Sequential-focus reviews must never share histories across target/model/replicate."""
import json
import tempfile
import unittest
from runtime_fixtures import config,bundle
from NCEMS.generation import plan,build_request,validate_response
from NCEMS.batch import uses_batch
from NCEMS.runtime import create_store,run_standard
from NCEMS.ingest import build_review_sections

def review_output(label='methods'):
    return {'assessment_text':'TEST_ONLY appraisal '+label,'criterion_scores':[{'criterion_id':'merit','score':3,'rationale':'TEST_ONLY rationale '+label}],
            'overall_score':3,'score_unavailable_reason':None,'dossier_limitations':[], 'evaluation_focus':label}

class SequentialReviewTests(unittest.TestCase):
    def test_dependencies_routes_and_isolation(self):
        cfg=config();cfg['replicate_count']=2
        data=bundle(2,[2,3]);data['review_focus_assignments']=[]
        report=plan(cfg,data);self.assertFalse(report['blocked'])
        jobs={j['job_id']:j for j in report['jobs']}
        for job in jobs.values():
            if job['condition']!='R-focus-diverse':continue
            self.assertFalse(uses_batch(cfg,job));self.assertEqual(job['execution_route'],'standard')
            self.assertEqual(len(job['dependencies']),job['slot_index']-1)
            for uid in job['dependencies']:
                parent=jobs[uid]
                for field in ('model','target_id','replicate_id','chain_id'):self.assertEqual(parent[field],job[field])
            if job['slot_index']==1:
                self.assertEqual(job['request']['prompt_id'],'P08')
                baseline=next(j for j in jobs.values() if j['condition']=='R-independent' and j['model']==job['model'] and j['target_id']==job['target_id'] and j['replicate_id']==job['replicate_id'] and j['slot_index']==1)
                self.assertEqual(job['request']['prompt'],baseline['request']['prompt'])
                self.assertNotEqual(job['job_id'],baseline['job_id'])
            else:
                selected={uid:review_output('focus '+str(i)) for i,uid in enumerate(job['dependencies'])}
                request=build_request(job,selected)
                self.assertEqual(request['_payload']['ORDERED_PREVIOUS_REVIEWS'],list(selected.values()))
                self.assertEqual(len(request['history_hashes']),job['slot_index']-1)
                self.assertNotIn('FOCUS_NAME_AND_OPERATIONAL_DEFINITION',request['_payload'])
                self.assertNotIn(job['target_id'],request['prompt'])
                self.assertTrue(all(uid not in request['prompt'] for uid in job['dependencies']))
                self.assertEqual(request,build_request(job,selected))
                with self.assertRaisesRegex(ValueError,'predecessor not selected'):build_request(job,{})

    def test_standard_execution_and_focus_metadata(self):
        cfg=config();jobs=[j for j in plan(cfg,bundle(1,[3]))['jobs'] if j['condition']=='R-focus-diverse' and j['model']==cfg['models'][0]]
        calls=[]
        def adapter(request):
            calls.append(request)
            return {'raw_response':json.dumps(review_output('focus '+str(len(calls)))),'returned_model':request['model'],'finish_reason':'completed'}
        with tempfile.TemporaryDirectory() as tmp:
            store=create_store(cfg,jobs,tmp)
            result=run_standard(store,condition='R-focus-diverse',max_jobs=3,adapter=adapter)
            self.assertEqual(result['new_submissions'],3);self.assertEqual(len(store.jobs('succeeded')),3)
            self.assertEqual(result['panel_summary']['expected_sequential_chains'],1)
            self.assertEqual(result['panel_summary']['completed_review_chains'],1)
            self.assertEqual([len(r.get('history_hashes',[])) for r in calls],[0,1,2])
            self.assertEqual(calls[2]['_payload']['ORDERED_PREVIOUS_REVIEWS'][0]['evaluation_focus'],'focus 1')
            row=review_output();row.pop('evaluation_focus')
            with self.assertRaisesRegex(ValueError,'stated scientific evaluation focus'):
                validate_response(calls[1],{'raw_response':json.dumps(row),'returned_model':calls[1]['model'],'finish_reason':'completed'})
            self.assertNotIn('evaluation_focus',str(build_review_sections(review_output())))
            store.close()

    def test_failed_review_blocks_remaining_chain(self):
        cfg=config();jobs=[j for j in plan(cfg,bundle(1,[3]))['jobs'] if j['condition']=='R-focus-diverse' and j['model']==cfg['models'][0]]
        with tempfile.TemporaryDirectory() as tmp:
            store=create_store(cfg,jobs,tmp)
            run_standard(store,condition='R-focus-diverse',max_jobs=3,adapter=lambda r:{'raw_response':'invalid','returned_model':r['model'],'finish_reason':'completed'})
            self.assertEqual(len(store.jobs('failed_terminal')),1);self.assertEqual(len(store.jobs('blocked_dependency')),2)
            store.close()

if __name__=='__main__':unittest.main()
