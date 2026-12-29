import unittest,tempfile,json
from pathlib import Path
from types import SimpleNamespace
from NOVO.gemini_batch import submit,poll,normalize,uses_batch
from NOVO.job_store import JobStore
from NOVO.measurement_jobs import planning_report
from test_generation import fixture
from test_generation_measurement import components

class BatchTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  cfg,_=fixture();cfg['measurement_models']={'extract-components':'gemini-3.8-flash'}
  cfg['measurement_provider_settings']={'gemini-3.8-flash':{'max_output_tokens':32768,'thinking_level':'low'}}
  cfg['measurement_execution']={'mode':'google_batch'}
  cfg['provider_readiness']={'gemini-3.8-flash':{'context_window_tokens':1048576}}
  cfg['runtime']={'max_attempts_per_job':2,'budget_policy':{'max_jobs':2,'max_submissions':4,'token_budget':1000000}}
  rows=[{'record_id':str(i),'sections':[{'section_id':'s','text':'Research question.'}]} for i in range(2)]
  report=planning_report(cfg,'extract-components',rows);self.assertEqual(report['blocked'],[])
  self.store=JobStore(Path(self.tmp.name)/'run',{'run_id':'test','config':cfg});self.addCleanup(self.store.close);self.store.add_jobs(report['jobs']);self.calls=[];self.output={}
  def create(**kw):self.calls.append(kw);return {'name':'batches/test','state':'JOB_STATE_PENDING'}
  self.client=SimpleNamespace(batches=SimpleNamespace(create=create,get=lambda **kw:self.output))
 def result(self,key,finish='STOP'):
  return {'metadata':{'key':key},'response':{'model_version':'gemini-3.8-flash','candidates':[{'finish_reason':finish,'content':{'parts':[{'text':json.dumps(components())}]}}],
   'usage_metadata':{'prompt_token_count':10,'candidates_token_count':20,'thoughts_token_count':5,'total_token_count':35}}}
 def test_out_of_order_results_resume_and_cost_usage(self):
  submit(self.store,self.client,max_jobs=2);keys=[r['metadata']['key'] for r in self.calls[0]['src']]
  with self.assertRaises(ValueError):submit(self.store,self.client,max_jobs=2)
  self.output={'state':'JOB_STATE_SUCCEEDED','dest':{'inlined_responses':[self.result(k) for k in reversed(keys)]}}
  self.assertEqual(poll(self.store,self.client)['counts'],{'succeeded':2});poll(self.store,self.client)
  self.assertEqual(submit(self.store,self.client,max_jobs=2),{'submitted':0});self.assertEqual(len(self.calls),1)
  self.assertEqual(normalize(self.result('x')['response'])['usage']['output_tokens'],25)
 def test_unknown_creation_never_resubmits(self):
  def broken(**kw):raise TimeoutError('unknown remote outcome')
  self.client.batches.create=broken
  with self.assertRaises(TimeoutError):submit(self.store,self.client,max_jobs=2)
  with self.assertRaises(ValueError):submit(self.store,self.client,max_jobs=2)
  self.assertEqual(self.store.status()['counts'],{'needs_reconciliation':2})
 def test_no_order_fallback_or_duplicate_keys(self):
  submit(self.store,self.client,max_jobs=2);key=self.calls[0]['src'][0]['metadata']['key']
  self.output={'state':'JOB_STATE_SUCCEEDED','dest':{'inlined_responses':[self.result(key),self.result(key)]}}
  with self.assertRaises(ValueError):poll(self.store,self.client)
  self.assertEqual(self.store.status()['counts'],{'running':2})
 def test_truncation_can_retry_but_refusal_cannot(self):
  submit(self.store,self.client,max_jobs=2);keys=[r['metadata']['key'] for r in self.calls[0]['src']]
  self.output={'state':'JOB_STATE_SUCCEEDED','dest':{'inlined_responses':[self.result(keys[0],'MAX_TOKENS'),self.result(keys[1],'SAFETY')]}}
  self.assertEqual(poll(self.store,self.client)['counts'],{'failed_terminal':1,'ready':1})
 def test_synchronous_dispatch_cannot_bypass_batch_policy(self):
  from NOVO.cli import execute
  with self.assertRaisesRegex(ValueError,'synchronous extraction is disabled'):
   execute(self.store,SimpleNamespace(live=True),pilot=True)
 def test_budget_prevents_any_submission(self):
  self.store.manifest['config']['runtime']['budget_policy']['token_budget']=1
  with self.assertRaises(ValueError):submit(self.store,self.client,max_jobs=2)
  self.assertFalse(self.calls);self.assertFalse(list(self.store.connection.execute('select * from attempts')))
 def test_extraction_context_limit_checked_before_claiming(self):
  self.store.manifest['config']['provider_readiness']['gemini-3.8-flash']['context_window_tokens']=1
  with self.assertRaisesRegex(ValueError,'context capacity'):submit(self.store,self.client,max_jobs=2)
  self.assertFalse(self.calls);self.assertFalse(list(self.store.connection.execute('select * from attempts')))
 def test_extraction_missing_capacity_rejected(self):
  self.store.manifest['config']['provider_readiness']={}
  with self.assertRaisesRegex(ValueError,'context capacity'):submit(self.store,self.client,max_jobs=2)
  self.assertFalse(self.calls)
 def test_p10_wire_uses_batch_with_merged_text_and_actual_component_contract(self):
  from google.genai import types
  cfg=dict(self.store.manifest['config']);cfg['measurement_models']={'extract-review-claims':'gemini-3.8-flash'}
  merged_text='Earlier assessment.\n\nAdditional later assessment.'
  report=planning_report(cfg,'extract-review-claims',[{'record_id':'merged-review',
   'review_sections':[{'section_id':'assessment_text','text':merged_text}],
   'proposal_sections':[{'section_id':'s','text':'Research question.'}],
   'component_record':components()}])
  self.assertEqual(report['blocked'],[])
  store=JobStore(Path(self.tmp.name)/'p10',{'run_id':'p10','config':cfg});self.addCleanup(store.close)
  store.add_jobs(report['jobs']);self.assertEqual(submit(store,self.client,max_jobs=1)['submitted'],1)
  wire=self.calls[0]['src'][0];types.InlinedRequest.model_validate(wire)
  self.assertIn('Additional later assessment.',wire['contents'][0]['parts'][0]['text'])
 def generation_store(self):
  from NOVO.proposal_generation import planning_report
  cfg,bundle=fixture();cfg['models']=['gemini-4-carbon'];cfg['proposal_conditions']=['G-independent','G-sequential-different']
  cfg['provider_settings']={'gemini-4-carbon':{'max_output_tokens':32768,'thinking_level':'medium'}}
  cfg['provider_readiness']={'gemini-4-carbon':{'context_window_tokens':1000000}}
  cfg['generation_execution']={'gemini-4-carbon':{'mode':'google_batch','conditions':['G-independent']}}
  cfg['runtime']={'max_attempts_per_job':1,'budget_policy':{'max_jobs':20,'max_submissions':20,'token_budget':1000000}}
  report=planning_report(cfg,bundle);self.assertEqual(report['blocked'],[])
  store=JobStore(Path(self.tmp.name)/'generation',{'run_id':'generation','config':cfg});self.addCleanup(store.close);store.add_jobs(report['jobs'])
  return store
 def test_generation_round_trip_leaves_sequential_seed_unsubmitted(self):
  from test_generation import output
  store=self.generation_store();result=submit(store,self.client,max_jobs=20)
  self.assertEqual(result['submitted'],5)
  self.assertTrue(all(j['condition']=='G-independent' for j in store.jobs('running')))
  rows=[]
  for wire in self.calls[0]['src']:
   row=self.result(wire['metadata']['key']);row['response']['model_version']='gemini-4-carbon'
   row['response']['candidates'][0]['content']['parts']=[{'text':json.dumps(output())}];rows.append(row)
  self.output={'state':'JOB_STATE_SUCCEEDED','dest':{'inlined_responses':rows}}
  poll(store,self.client)
  self.assertEqual(len(store.jobs('succeeded')),5)
  self.assertEqual(submit(store,self.client,max_jobs=20),{'submitted':0})
  seeds=[j for j in store.jobs() if j['condition']=='G-sequential-different' and j['slot_index']==1]
  self.assertTrue(all(j['request']['prompt_id']=='P01' and not uses_batch(store.manifest['config'],j) for j in seeds))
 def test_generation_context_check_before_any_charge(self):
  store=self.generation_store();store.manifest['config']['provider_readiness']['gemini-4-carbon']['context_window_tokens']=1
  with self.assertRaisesRegex(ValueError,'context capacity'):submit(store,self.client,max_jobs=20)
  self.assertFalse(self.calls)
  self.assertFalse(list(store.connection.execute('select * from attempts')))
 def test_generation_respects_pilot_slot_selection(self):
  store=self.generation_store();cfg=store.manifest['config'];cfg['phase']='development'
  cfg['pilot_dispatch']={'proposal_slot_cap':1,'review_target_ids':[]}
  self.assertEqual(submit(store,self.client,max_jobs=20)['submitted'],2)
  self.assertTrue(all(j['slot_index']==1 for j in store.jobs('running')))
 def test_all_independent_review_conditions_route_to_batch(self):
  cfg={'generation_execution':{'gemini-4-carbon':{'mode':'google_batch','conditions':['R-independent','R-persona','R-focus-diverse']}}}
  for condition in ['R-independent','R-persona','R-focus-diverse']:
   self.assertTrue(uses_batch(cfg,{'model':'gemini-4-carbon','task':'review','condition':condition}))
   self.assertFalse(uses_batch(cfg,{'model':'claude-opus-5-5','task':'review','condition':condition}))
if __name__=='__main__':unittest.main()
