import json,tempfile,unittest
from pathlib import Path
from runtime_fixtures import config,bundle,proposal_output
from NCEMS.generation import plan
from NCEMS.runtime import create_store,run_standard
from NCEMS.batch import submit,poll,reconcile,build_payload
from NOVO.artifacts import canonical_json
class FakeBatch:
 def __init__(self,uncertain=False,missing=False):self.uncertain=uncertain;self.missing=missing
 def submit_batch(self,payloads,identity):
  self.wire=payloads
  if self.uncertain:raise TimeoutError('unknown')
  return {'id':'synthetic-batch'}
 def retrieve_batch(self,handle):return {'status':'completed'}
 def read_results(self,handle,status):
  rows=[{'custom_id':p['custom_id'],'response':{'status_code':200,'body':{'model':p['body']['model'],'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(proposal_output())}]}]}}} for p in self.wire]
  return list(reversed(rows[1:] if self.missing else rows))
class RecoveryTests(unittest.TestCase):
 def test_bounded_concurrency_uses_distinct_reserved_jobs(self):
  class Multiple(FakeBatch):
   def __init__(self):super().__init__();self.wires={}
   def submit_batch(self,payloads,identity):
    key=identity['batch_id'];self.wires[key]=payloads;return {'id':key}
   def read_results(self,handle,status):
    self.wire=self.wires[handle['id']];return super().read_results(handle,status)
  with tempfile.TemporaryDirectory() as tmp:
   store=self.make(tmp);adapter=Multiple()
   submit(store,'openai',max_jobs=1,adapter=adapter,max_inflight_batches=2)
   submit(store,'openai',max_jobs=1,adapter=adapter,max_inflight_batches=2)
   self.assertEqual(len(store.jobs('running')),2)
   self.assertEqual(len({p['custom_id'] for wire in adapter.wires.values() for p in wire}),2)
   with self.assertRaisesRegex(ValueError,'in-flight limit'):
    submit(store,'openai',max_jobs=1,adapter=adapter,max_inflight_batches=2)
   poll(store,'openai',adapter=adapter);poll(store,'openai',adapter=adapter)
   self.assertEqual(len(store.jobs('succeeded')),2);self.assertEqual(store.status()['attempts'],2);store.close()
 def make(self,tmp):
  cfg=config();jobs=plan(cfg,bundle(2,[2,3]))['jobs'];jobs=[j for j in jobs if j['task']=='proposal'];return create_store(cfg,jobs,tmp)
 def test_out_of_order_partial_idempotent(self):
  with tempfile.TemporaryDirectory() as tmp:
   store=self.make(tmp);adapter=FakeBatch(missing=True);result=submit(store,'openai',max_jobs=3,adapter=adapter)
   self.assertEqual(result['submitted'],3)
   self.assertTrue(all(j['condition']!='G-sequential-different' for j in store.jobs('running')))
   with self.assertRaises(ValueError):submit(store,'openai',max_jobs=1,adapter=adapter)
   poll(store,'openai',adapter=adapter);self.assertEqual(len(store.jobs('succeeded')),2);self.assertEqual(len(store.jobs('failed_terminal')),1)
   count=store.status()['attempts'];poll(store,'openai',adapter=adapter);self.assertEqual(store.status()['attempts'],count);store.close()
 def test_uncertain_creation_never_resubmits(self):
  with tempfile.TemporaryDirectory() as tmp:
   store=self.make(tmp);adapter=FakeBatch(uncertain=True)
   with self.assertRaises(TimeoutError):submit(store,'openai',max_jobs=2,adapter=adapter)
   self.assertEqual(len(store.jobs('needs_reconciliation')),2)
   with self.assertRaises(ValueError):submit(store,'openai',max_jobs=2,adapter=adapter)
   with self.assertRaisesRegex(ValueError,'uncertain creation'):submit(store,'openai',max_jobs=2,adapter=adapter,max_inflight_batches=2)
   batch_id=next((Path(tmp)/'batches').iterdir()).name
   reconcile(store,batch_id,handle={'id':'synthetic-batch'},reason='located provider batch')
   poll(store,'openai',adapter=adapter);self.assertEqual(len(store.jobs('succeeded')),2);store.close()
 def test_byte_limit_partitions_without_truncating_sources(self):
  cfg=config();jobs=[j for j in plan(cfg,bundle(2,[2,3]))['jobs'] if j['condition']=='G-independent' and j['model']=='gpt-5.6-sol']
  cfg['runtime']['batch_max_bytes']=max(len(canonical_json([build_payload(j['request'],'k'*32)]).encode()) for j in jobs)
  with tempfile.TemporaryDirectory() as tmp:
   store=create_store(cfg,jobs,tmp);adapter=FakeBatch()
   result=submit(store,'openai',max_jobs=2,adapter=adapter)
   self.assertEqual(result['submitted'],1);self.assertEqual(result['remaining_ready'],1);self.assertEqual(result['remaining_ready_for_model'],1)
   self.assertEqual(len(store.jobs('ready')),1);self.assertLessEqual(result['wire_bytes'],cfg['runtime']['batch_max_bytes'])
   running=store.jobs('running')[0]
   self.assertEqual(adapter.wire[0]['body']['input'],running['request']['prompt'])
   poll(store,'openai',adapter=adapter)
   result=submit(store,'openai',max_jobs=2,adapter=adapter)
   self.assertEqual(result['submitted'],1);self.assertEqual(result['remaining_ready'],0);store.close()
 def test_oversized_first_request_reserves_nothing(self):
  cfg=config();cfg['runtime']['batch_max_bytes']=1
  jobs=[j for j in plan(cfg,bundle(1,[2]))['jobs'] if j['condition']=='G-independent' and j['model']=='gpt-5.6-sol']
  with tempfile.TemporaryDirectory() as tmp:
   store=create_store(cfg,jobs,tmp)
   with self.assertRaisesRegex(ValueError,'First ready request exceeds'):submit(store,'openai',max_jobs=1,adapter=FakeBatch())
   self.assertEqual(store.status()['attempts'],0);self.assertEqual(len(store.jobs('ready')),1)
   self.assertFalse((Path(tmp)/'batches').exists());store.close()
if __name__=='__main__':unittest.main()
