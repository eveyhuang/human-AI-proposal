import contextlib,importlib.util,io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from runtime_fixtures import ROOT,config,bundle,proposal_output
from test_sequential_reviews import review_output
from test_batch_recovery import FakeBatch
from NCEMS.generation import plan
from NCEMS.runtime import create_store,open_run,run_standard
from NCEMS.batch import submit,poll

spec=importlib.util.spec_from_file_location('generation_driver',ROOT/'scripts/ncems/run_generation.py')
driver=importlib.util.module_from_spec(spec);spec.loader.exec_module(driver)
class GenerationBatch(FakeBatch):
 def read_results(self,handle,status):
  result=[]
  for p in self.wire:
   output=review_output() if 'COMPLETE SCIENTIFIC PROPOSAL DOSSIER:' in p['body']['input'] else proposal_output()
   result.append({'custom_id':p['custom_id'],'response':{'status_code':200,'body':{'model':p['body']['model'],'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':json.dumps(output)}]}]}}})
  return result
class GenerationDriverTests(unittest.TestCase):
 def test_full_cycle_and_resume_do_not_duplicate_requests(self):
  cfg=config();cfg['runtime']['budget_policy']['wall_time_seconds']=30
  jobs=[j for j in plan(cfg,bundle(1,[2]))['jobs'] if j['model']=='gpt-5.6-sol']
  fake=GenerationBatch()
  def standard(s,**kw):
   return run_standard(s,max_jobs=kw['max_jobs'],condition=kw['condition'],adapter=lambda r:{'raw_response':json.dumps(review_output() if r['task']=='review' else proposal_output()),'returned_model':r['model'],'finish_reason':'completed'})
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'data/NCEMS-data/generated'/cfg['run_id'];create_store(cfg,jobs,path).close()
   with patch.object(driver,'ROOT',Path(tmp)),patch.object(driver,'load_credentials'),patch.object(driver,'submit',side_effect=lambda s,p,**kw:submit(s,p,max_jobs=kw['max_jobs'],adapter=fake)),patch.object(driver,'poll',side_effect=lambda s,**kw:poll(s,'openai',adapter=fake)),patch.object(driver,'run_standard',side_effect=standard),patch.object(driver.time,'sleep'),contextlib.redirect_stdout(io.StringIO()):
    self.assertEqual(driver.main(['--run',cfg['run_id'],'--live']),0)
    self.assertEqual(driver.main(['--run',cfg['run_id'],'--live']),0)
   s=open_run(path)
   self.assertEqual(s.status()['attempts'],9);self.assertEqual(s.status()['counts'],{'succeeded':9});s.close()
 def test_missing_live_flag_never_loads_credentials(self):
  with patch.object(driver,'load_credentials') as loader,contextlib.redirect_stderr(io.StringIO()):
   with self.assertRaises(SystemExit):driver.main(['--run','TEST_ONLY'])
   loader.assert_not_called()
if __name__=='__main__':unittest.main()
