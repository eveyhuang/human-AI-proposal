"""Offline CLI integration with explicit synthetic sources/provider doubles."""
import contextlib,copy,io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from runtime_fixtures import config,bundle,proposal_output
from NCEMS.cli import main,measurement_sources,collected_measurements
from NCEMS.runtime import open_run,create_store,freeze
from NCEMS.generation import plan,validate_response
from NCEMS.batch import submit,poll
from NCEMS.exports import export_run
from fixtures.synthetic import p05_payload

class FakeGoogle:
 def submit_batch(self,payloads,identity):self.wire=payloads;return {'name':'batches/test-only'}
 def retrieve_batch(self,handle):return {'state':'JOB_STATE_SUCCEEDED'}
 def read_results(self,handle,status):
  return [{'metadata':{'key':r['metadata']['key']},'response':{'model_version':'gemini-3.8-flash','candidates':[{'finish_reason':'STOP','content':{'parts':[{'text':json.dumps(p05_payload('Synthetic text only.'))}]}}]}} for r in reversed(self.wire)]

class CLIIntegrationTests(unittest.TestCase):
 def fixture(self,tmp):
  cfg=config('TEST_ONLY_CLI');cfg.update(generated_root=str(Path(tmp)/'generated'),prepared_root=str(Path(tmp)/'prepared'))
  cfg['provider_settings']['gemini-3.8-flash']={'max_output_tokens':32768,'thinking_level':'medium'}
  data=bundle(2,[2,3]);data.update(errors=[],reviews=[],source_manifest={'fixture_only':True})
  for proposal in data['proposals']:
   proposal.update(origin='human',source_sections=proposal['admissible_dossier']['sections'])
  return cfg,data
 def test_cli_freeze_measure_fake_batch_export(self):
  with tempfile.TemporaryDirectory() as tmp:
   cfg,data=self.fixture(tmp)
   with patch('NCEMS.cli._config',return_value=cfg),patch('NCEMS.cli._bundle',return_value=data),contextlib.redirect_stdout(io.StringIO()):
    self.assertEqual(main(['freeze','--run',cfg['run_id']]),0)
    self.assertEqual(main(['measure','--run',cfg['run_id'],'--stage','P05','--freeze']),0)
   root=Path(cfg['generated_root'])/cfg['run_id'];store=open_run(root)
   registry=json.loads((root/'measurements/registry.json').read_text());sub=open_run(root/registry['P05']['relative_path'])
   adapter=FakeGoogle();self.assertEqual(submit(sub,'google',max_jobs=2,adapter=adapter)['submitted'],2)
   poll(sub,'google',adapter=adapter);self.assertEqual(len(sub.jobs('succeeded')),2)
   result=export_run(sub);self.assertTrue(Path(result['selected_records']).exists());sub.close()
   measurements=collected_measurements(store,'P05');self.assertEqual(len(measurements),2);self.assertTrue(all(r['measurement_status']=='accepted_unverified' for r in measurements));store.close()
 def test_ai_review_export_keeps_all_narrative_without_rating_headings(self):
  with tempfile.TemporaryDirectory() as tmp:
   cfg,data=self.fixture(tmp);report=plan(cfg,data);job=next(j for j in report['jobs'] if j['task']=='review')
   store=create_store(cfg,[job],tmp)
   output={'assessment_text':'Overall scientific assessment with 20 samples.','criterion_scores':[{'criterion_id':'merit','score':4,'rationale':'The design studies 20 samples.'}], 'overall_score':3,'score_unavailable_reason':None,'dossier_limitations':[]}
   response={'raw_response':json.dumps(output),'returned_model':job['model'],'finish_reason':'completed'}
   a=store.claim(job['job_id'],job['request'],owner='test-only');store.mark_dispatched(a['attempt_id']);store.record_response(a['attempt_id'],response);store.succeed(a['attempt_id'],validate_response(job['request'],response),response)
   path=export_run(store)['selected_records'];row=json.loads(Path(path).read_text())[0]
   self.assertEqual(row['overall_score'],3);self.assertEqual(len(row['review_sections']),2)
   self.assertIn('20 samples',row['review_sections'][0]['text']);self.assertNotIn('Score:',json.dumps(row['review_sections']));store.close()
if __name__=='__main__':unittest.main()
