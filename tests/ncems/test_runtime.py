import json,tempfile,unittest
from pathlib import Path
from runtime_fixtures import config,bundle,proposal_output
from NCEMS.generation import plan
from NCEMS.runtime import create_store,open_run,run_standard
from NOVO.job_store import IntegrityError
class RuntimeTests(unittest.TestCase):
 def test_routes_resume_and_manifest(self):
  cfg=config();jobs=plan(cfg,bundle(2,[2,3]))['jobs'];calls=[]
  def adapter(req):calls.append(req);return {'raw_response':json.dumps(proposal_output()),'returned_model':req['model'],'finish_reason':'completed','usage':{'total_tokens':10}}
  with tempfile.TemporaryDirectory() as tmp:
   store=create_store(cfg,jobs,tmp);result=run_standard(store,max_jobs=2,adapter=adapter)
   self.assertEqual(result['new_submissions'],2);self.assertEqual(len(calls),2)
   self.assertTrue(all(j['condition']=='G-sequential-different' for j in store.jobs('succeeded')))
   with self.assertRaises(ValueError):run_standard(store,max_jobs=1)
   store.close();store=open_run(tmp);self.assertEqual(len(store.selected_outputs()),2)
   with self.assertRaises(IntegrityError):create_store({**cfg,'replicate_count':2},jobs,tmp)
   store.close()
 def test_pending_batch_survives_standard_reconcile(self):
  cfg=config();jobs=plan(cfg,bundle(1,[2]))['jobs']
  with tempfile.TemporaryDirectory() as tmp:
   store=create_store(cfg,jobs,tmp);j=next(x for x in store.jobs('ready') if x['condition']=='G-independent')
   a=store.claim(j['job_id'],j['request'],owner='ncems-batch:test');store.mark_dispatched(a['attempt_id'])
   report=store.reconcile();self.assertIn(j['job_id'],report['batch_pending']);self.assertEqual(store.get_job(j['job_id'])['status'],'running');store.close()
 def test_failed_predecessor_blocks_chain(self):
  cfg=config();jobs=plan(cfg,bundle(3,[2]))['jobs']
  with tempfile.TemporaryDirectory() as tmp:
   store=create_store(cfg,jobs,tmp)
   def fail(req):return {'raw_response':'bad','returned_model':req['model'],'finish_reason':'completed'}
   run_standard(store,max_jobs=3,adapter=fail)
   self.assertEqual(len(store.jobs('failed_terminal')),3);self.assertEqual(len(store.jobs('blocked_dependency')),6);store.close()
 def test_live_bounds_include_rendered_sequential_history(self):
  from NOVO.runner import reservation_tokens
  cfg=config();data=bundle(2,[2,3]);jobs=plan(cfg,data)['jobs']
  cfg['provider_readiness']={}
  for model in cfg['models']:
   first=next(j for j in jobs if j['model']==model and j['condition']=='G-sequential-different' and j['slot_index']==1)
   cfg['provider_readiness'][model]={'account_access_verified':True,'standard_compatible':True,'context_window_tokens':reservation_tokens(first['request'])+1}
  calls=[]
  def adapter(req):calls.append(req);return {'raw_response':json.dumps(proposal_output()),'returned_model':req['model'],'finish_reason':'completed'}
  with tempfile.TemporaryDirectory() as tmp:
   store=create_store(cfg,jobs,tmp)
   run_standard(store,max_jobs=6,live=True,adapter=adapter)
   self.assertEqual(len(calls),3)
   self.assertEqual(len(store.jobs('blocked_input')),3)
   self.assertTrue(all('context capacity' in j['last_error'] for j in store.jobs('blocked_input')))
   store.close()
if __name__=='__main__':unittest.main()
