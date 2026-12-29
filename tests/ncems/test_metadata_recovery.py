import copy,json,tempfile,unittest
from runtime_fixtures import config,bundle,proposal_output
from NCEMS.generation import plan,validate_response
from NCEMS.recovery import recover_metadata
from NCEMS.runtime import create_store
from NOVO.artifacts import atomic_json,file_digest

class MetadataRecoveryTests(unittest.TestCase):
 def setUp(self):
  self.cfg=config();self.jobs=[j for j in plan(self.cfg,bundle(2,[2,2]))['jobs'] if j['condition']=='G-sequential-different' and j['model']=='gpt-5.6-sol']
  self.request=self.jobs[0]['request']
 def response(self,output):return {'raw_response':json.dumps(output),'returned_model':self.request['model'],'finish_reason':'completed','usage':{'total_tokens':10}}
 def test_anchor_count_and_punctuation_repairs_preserve_science(self):
  for quote in ('These eight opening words describe our synthetic proposal. Additional','These eight opening words describe our synthetic proposal'):
   original=proposal_output();original['memory_summary']['source_quotes'][0]['quote']=quote
   parsed=validate_response(self.request,self.response(original))
   self.assertEqual(parsed['sections'],original['sections']);self.assertEqual(parsed['memory_summary']['text'],original['memory_summary']['text'])
   self.assertEqual(parsed['memory_summary']['source_quotes'][0]['quote'],'These eight opening words describe our synthetic proposal.')
   self.assertEqual(parsed['metadata_repairs']['changes'][0]['kind'],'opening_eight_word_anchor')
 def test_no_arbitrary_quote_reconstruction(self):
  for quote in ('These eight opening words describe our synthetic proposa','Additional scientific text.'):
   output=proposal_output();output['memory_summary']['source_quotes'][0]['quote']=quote
   with self.assertRaisesRegex(ValueError,'first eight words'):validate_response(self.request,self.response(output))
 def test_only_supplied_publication_pmids_are_registered(self):
  request=copy.deepcopy(self.request)
  request['_payload']['SANITIZED_PERSONA_PROFILE']={'members':[{'publication_evidence':[{'pmid':'12345678','title':'A title mentioning 99999999'}]}]}
  original=proposal_output();original['cited_source_ids']=['PMID:12345678','12345678']
  self.assertEqual(validate_response(request,self.response(original))['cited_source_ids'],original['cited_source_ids'])
  self.assertEqual(request.get('allowed_source_ids'),[])
  original['cited_source_ids']=['99999999']
  with self.assertRaisesRegex(ValueError,'Unregistered cited source ID'):validate_response(request,self.response(original))
 def test_saved_response_recovery_is_idempotent_and_unblocks_chain(self):
  with tempfile.TemporaryDirectory() as tmp:
   store=create_store(self.cfg,self.jobs,tmp);job=self.jobs[0]
   attempt=store.claim(job['job_id'],self.request,owner='test',reserve_tokens=100)
   store.mark_dispatched(attempt['attempt_id'])
   output=proposal_output();output['memory_summary']['source_quotes'][0]['quote']+=' Additional'
   response=self.response(output);path=store.attempt_path(job['job_id'],attempt['attempt_id'])/'response.json'
   raw_hash=atomic_json(path,response);store.attach_response(attempt['attempt_id'],path,raw_hash)
   store.fail(attempt['attempt_id'],'TechnicalResponseError','Memory requires the first eight words of the first scientific section');store.refresh_ready()
   self.assertEqual(store.get_job(self.jobs[1]['job_id'])['status'],'blocked_dependency')
   self.assertEqual(recover_metadata(store)['recoverable'],1)
   self.assertEqual(store.get_job(job['job_id'])['status'],'failed_terminal')
   report=recover_metadata(store,apply=True);self.assertEqual(report['recoverable'],1)
   self.assertEqual(file_digest(path),raw_hash)
   self.assertEqual(store.status()['attempts'],1)
   self.assertEqual(store.get_job(self.jobs[1]['job_id'])['status'],'ready')
   self.assertEqual(store.selected_outputs()[job['job_id']]['sections'],output['sections'])
   self.assertEqual(recover_metadata(store,apply=True)['recoverable'],0)
   store.close()

if __name__=='__main__':unittest.main()
