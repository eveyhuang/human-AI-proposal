import copy,json,tempfile,unittest
from test_generation import fixture,output
from test_runtime import job,response
import test_inputs
from NOVO.proposal_generation import plan_generation_jobs
from NOVO.ai_models_interface import validate_response,ResponseValidationError
from NOVO.job_store import JobStore
from NOVO.runner import Runner
from NOVO.config import validate_config

class PilotTests(unittest.TestCase):
 def test_native_schedule_without_personas(self):
  cfg,bundle=fixture();cfg['enabled_proposal_conditions']=['G-independent','G-sequential-different'];cfg['enabled_review_conditions']=['R-independent','R-focus-diverse']
  cfg['persona_profiles']={};cfg['persona_assignments']=[]
  jobs=plan_generation_jobs(cfg,bundle)
  self.assertEqual(len([j for j in jobs if j['task']=='proposal']),5*3*2)
  self.assertFalse(any('persona' in j['condition'] for j in jobs))
 def test_dispatch_subset_retains_native_pending_and_dependencies(self):
  with tempfile.TemporaryDirectory() as tmp:
   store=JobStore(tmp);store.add_jobs([job('a'),job('b',['a']),job('unselected')])
   with self.assertRaises(ValueError):Runner(store,response).run(job_ids=['b'])
   result=Runner(store,response).run(job_ids=['a','b'])
   self.assertFalse(result['complete']);self.assertEqual(len(store.selected_outputs()),2)
   self.assertEqual(store.get_job('unselected')['status'],'ready')
   self.assertEqual(Runner(store,response).run(job_ids=['a','b'])['new_submissions'],0);store.close()
 def test_call_character_limit(self):
  cfg,b=fixture();request=plan_generation_jobs(cfg,b)[0]['request'];request['expected_sections'][0]['max_characters']=10
  with self.assertRaises(ResponseValidationError):validate_response(request,{'raw_response':json.dumps(output('x'*11))})
 def test_single_source_selection(self):
  case=test_inputs.InputsTests();case.setUp()
  try:
   from NOVO.novo_ingest import ingest
   case.config['source_files']=['data/NOVO-data/selected/1.json']
   self.assertEqual(ingest(case.config)['counts']['calls'],1)
   case.config['source_files']=['../outside.json']
   with self.assertRaises(ValueError):ingest(case.config)
  finally:case.doCleanups()
 def test_refusal_is_not_retried(self):
  with tempfile.TemporaryDirectory() as tmp:
   store=JobStore(tmp);store.add_jobs([job('a')]);calls=[]
   def adapter(request):
    calls.append(request);return {'raw_response':'','finish_reason':'refusal'}
   Runner(store,adapter,max_attempts=3).run()
   self.assertEqual(len(calls),1);self.assertEqual(store.get_job('a')['status'],'failed_terminal');store.close()
 def test_exhausted_credit_is_permanent(self):
  from NOVO.provider_adapters.common import normalize_error
  error=type('QuotaError',(Exception,),{'status_code':429,'body':{'code':'credit_balance_exhausted'}})()
  normalized=normalize_error(error);self.assertFalse(normalized.retryable)
  with tempfile.TemporaryDirectory() as tmp:
   store=JobStore(tmp);store.add_jobs([job('a')]);calls=[]
   def adapter(request):calls.append(request);raise normalized
   Runner(store,adapter,max_attempts=3).run();self.assertEqual(len(calls),1);store.close()
 def test_google_thought_tokens_count_in_budget(self):
  from types import SimpleNamespace
  from NOVO.provider_adapters.google import generate
  c=SimpleNamespace(interactions=SimpleNamespace(create=lambda **kw:{'status':'incomplete','model':'gemini-4-carbon','output_text':'','usage':{'total_input_tokens':100,'total_output_tokens':3,'total_thought_tokens':8189,'total_tokens':8292}}))
  r=generate({'model':'gemini-4-carbon','prompt':'test','settings':{'max_output_tokens':8192}},client=c)
  self.assertEqual(r['usage']['output_tokens'],8192);self.assertEqual(r['usage']['total_tokens'],8292)
if __name__=='__main__':unittest.main()
