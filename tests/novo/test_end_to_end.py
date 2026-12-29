"""Offline six-condition rehearsal: variable call/panel sizes, durable stop/resume."""
import json
import tempfile
import unittest
from collections import Counter
from test_generation import fixture, output
from NOVO.ai_models_interface import validate_response
from NOVO.proposal_generation import plan_generation_jobs, build_request
from NOVO.job_store import JobStore
from NOVO.runner import Runner


class OfflineStudy(unittest.TestCase):
    def test_full_variable_size_study_resume(self):
        config,bundle=fixture();jobs=plan_generation_jobs(config,bundle);requests=[]
        def simulated(request):
            requests.append(request)
            if request['task']=='proposal':result=output('Synthetic science; intentionally repeated, retained.')
            else:
                result={'assessment_text':'Synthetic assessment; no empirical judgment.',
                        'criterion_scores':[{'criterion_id':c,'score':None,'rationale':'Synthetic test.'} for c in request['criterion_ids']],
                        'overall_score':None,'score_unavailable_reason':'Synthetic test.','dossier_limitations':[]}
            return {'raw_response':json.dumps(result),'returned_model':request['model'],
                    'finish_reason':'completed','usage':{'input_tokens':10,'output_tokens':10}}
        with tempfile.TemporaryDirectory() as directory:
            store=JobStore(directory,{'run_id':config['run_id'],'test_only':True});store.add_jobs(jobs)
            first=Runner(store,simulated,request_builder=build_request,validator=validate_response)
            first.run(max_jobs=7,max_submissions=7,token_budget=10_000_000)
            self.assertEqual(len(store.selected_outputs()),7);store.close()
            # Reopen from disk as a fresh process would. Prior selections cannot be regenerated.
            store=JobStore(directory)
            Runner(store,simulated,request_builder=build_request,validator=validate_response).run(token_budget=10_000_000)
            selected=store.selected_outputs();self.assertEqual(len(selected),len(jobs));self.assertEqual(len(requests),len(jobs))
            sizes=Counter((j['task'],j['call_id'],j['condition'],j['model'],j['target_id']) for j in jobs if j['job_id'] in selected)
            for job in jobs:
                expected=next(c['N_c'] for c in bundle['calls'] if c['call_id']==job['call_id']) if job['task']=='proposal' else next(t['R_ci'] for t in bundle['proposals'] if t['proposal_uid']==job['target_id'])
                self.assertEqual(sizes[(job['task'],job['call_id'],job['condition'],job['model'],job['target_id'])],expected)
            final=[r for r in requests if len(r.get('history_hashes',[]))==2]
            self.assertEqual(len(final),3) # One completed length-three chain per model.
            self.assertTrue(all('Synthetic science' in r['prompt'] for r in final))
            before=len(requests)
            Runner(store,simulated,request_builder=build_request,validator=validate_response).run()
            self.assertEqual(len(requests),before)
            store.export();store.close()


if __name__=='__main__':unittest.main()
