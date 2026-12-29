import copy,json,unittest
from pathlib import Path
from test_generation import fixture,output
from test_inputs_panels import embedding
from NOVO.proposal_generation import planning_report,build_request
from NOVO.proposal_memory import POLICY,LEGACY_POLICY,validate_memory,select_history
from NOVO.cli import context_report
from types import SimpleNamespace
from NOVO.ai_models_interface import validate_response,ResponseValidationError
from NOVO.config import load_config,validate_config
from NOVO.sequential_analysis import compare_sequential


def card():
 p=output('Source scientific aim. FULL_CONTENT_SHOULD_NOT_BE_FORWARDED')
 p['memory_summary']={'text':'Investigate the stated scientific aim with the proposed method.',
                      'source_quotes':[{'section_id':'science','quote':'Source scientific aim.'}]}
 return p

class CompactTests(unittest.TestCase):
 def jobs(self):
  cfg,bundle=fixture();cfg['models']=['gemini-4-carbon'];cfg['proposal_conditions']=['G-independent','G-sequential-different']
  cfg['prompt_root']='prompts/novo/v9';cfg['proposal_memory_policy']=copy.deepcopy(POLICY)
  bundle['calls'][0]['N_c']=25
  result=planning_report(cfg,bundle);self.assertEqual(result['blocked'],[])
  return result['jobs']
 def test_native_count_and_reproducible_sampled_history(self):
  jobs=self.jobs();chain=[j for j in jobs if j['call_id']=='a' and j['condition']=='G-sequential-different']
  self.assertEqual(len(chain),25)
  self.assertEqual(len([j for j in jobs if j['call_id']=='a' and j['condition']=='G-independent']),25)
  self.assertEqual(chain[-1]['native_size'],25);self.assertEqual(chain[-1]['scheduled_set_size'],25)
  selected={j['job_id']:card() for j in chain[:-1]}
  req=build_request(chain[-1],selected)
  self.assertEqual(len(req['_payload']['ORDERED_PREVIOUS_PROPOSALS']),20)
  self.assertEqual(len(req['history_hashes']),20)
  self.assertEqual(req,build_request(chain[-1],dict(reversed(list(selected.items())))))
  chosen=req['history_selection']['selected_job_ids']
  self.assertEqual(chosen,[j['job_id'] for j in chain[:-1] if j['job_id'] in chosen])
  self.assertEqual(len(set(chosen)),20)
  self.assertNotEqual(chosen,chain[-1]['dependencies'][-20:])
  self.assertEqual(req['history_selection']['eligible_predecessor_count'],24)
  self.assertEqual(len(build_request(chain[20],selected)['history_hashes']),20)
  self.assertEqual(len(build_request(chain[5],selected)['history_hashes']),5)
  self.assertNotIn('FULL_CONTENT_SHOULD_NOT_BE_FORWARDED',req['prompt'])
  self.assertIn('memory_summary',req['prompt'])
  with self.assertRaises(ValueError):build_request(chain[-1],{})
  omitted=next(uid for uid in selected if uid not in chosen)
  with self.assertRaises(ValueError):build_request(chain[-1],{k:v for k,v in selected.items() if k!=omitted})
 def test_context_bounds_only_count_sampled_memory(self):
  chain=[j for j in self.jobs() if j['call_id']=='a' and j['condition']=='G-sequential-different']
  store=SimpleNamespace(manifest={'config':{'provider_readiness':{'gemini-4-carbon':{'context_window_tokens':450000}}}},jobs=lambda:chain)
  result=context_report(store)
  self.assertTrue(result['valid'],result)
  expected=max(j['request']['input_token_bound']+j['request']['max_output_tokens']+min(len(j['dependencies']),20)*(3*6000+32) for j in chain)
  self.assertEqual(result['cell_bounds'][0]['conservative_token_bound'],expected)
 def test_historical_v8_cap_preserved(self):
  cfg,bundle=fixture();cfg['models']=['gemini-4-carbon'];cfg['proposal_conditions']=['G-sequential-different']
  cfg['prompt_root']='prompts/novo/v8';cfg['proposal_memory_policy']=copy.deepcopy(LEGACY_POLICY);bundle['calls'][0]['N_c']=25
  chain=[j for j in planning_report(cfg,bundle)['jobs'] if j['call_id']=='a']
  self.assertEqual(len(chain),20)
  req=build_request(chain[-1],{j['job_id']:card() for j in chain[:-1]})
  self.assertEqual(len(req['history_hashes']),19);self.assertNotIn('history_selection',req)
 def test_response_card_validation_and_source_linkage(self):
  job=self.jobs()[0];req=build_request(job,{})
  valid=card();self.assertEqual(validate_response(req,{'raw_response':json.dumps(valid),'finish_reason':'completed'}),valid)
  for change in ['missing','long','invented_quote','bytes']:
   p=card()
   if change=='missing':p.pop('memory_summary')
   if change=='long':p['memory_summary']['text']='word '*251
   if change=='invented_quote':p['memory_summary']['source_quotes'][0]['quote']='Invented result.'
   if change=='bytes':p['title']='x'*7000
   with self.assertRaises(ResponseValidationError):validate_response(req,{'raw_response':json.dumps(p),'finish_reason':'completed'})
 def test_actual_future_defaults_load(self):
  cfg=load_config('configs/novo/defaults_v2.yaml')
  self.assertEqual(cfg['models'],['gemini-4-carbon']);self.assertEqual(cfg['proposal_memory_policy'],POLICY)
  cfg['phase']='confirmation'
  self.assertTrue(validate_config(cfg)['valid'])
  cfg['enabled_proposal_conditions']=['G-independent']
  self.assertFalse(validate_config(cfg)['valid'])

class SamplingTests(unittest.TestCase):
 def setup_rows(self):
  rows=[];ids={}
  for name,n in [('human',25),('independent',25),('sequential',25)]:
   ids[name]=[name+str(i) for i in range(n)]
   for i,uid in enumerate(ids[name]):
    row=embedding(uid,[1,i/25],origin='applicant' if name=='human' else 'ai')
    if name!='human':row['condition']='G-independent' if name=='independent' else 'G-sequential-different'
    rows.append(row)
  kw=dict(call_id='c',model='m',replicate_id='r1',human_ids=ids['human'],independent_ids=ids['independent'],sequential_ids=ids['sequential'],dimension=['verified_neutral','whole','whole'],draws=5)
  return rows,kw
 def test_seeded_sampling_and_matched_contrasts(self):
  rows,kw=self.setup_rows();a=compare_sequential(rows,**kw);b=compare_sequential(list(reversed(rows)),**kw)
  self.assertEqual(a,b);self.assertEqual(a['matched_size'],25)
  self.assertEqual(a['native_human_size'],25)
  for draw in a['selected_ids_by_draw']:
   self.assertTrue(all(len(set(v))==25 for v in draw.values()))
 def test_failures_reported_and_model_contamination_rejected(self):
  rows,kw=self.setup_rows();r=compare_sequential(rows[:-1],**kw)
  self.assertEqual(r['matched_size'],24);self.assertFalse(r['sequential_complete_representation'])
  self.assertEqual(r['missing_or_nonpresent_ids']['sequential'],['sequential24'])
  self.assertGreater(len({tuple(sorted(d['human'])) for d in r['selected_ids_by_draw']}),1)
  rows[-1]['model']='other'
  with self.assertRaises(ValueError):compare_sequential(rows,**kw)
 def test_explicit_historical_analysis_cap(self):
  rows,kw=self.setup_rows();kw['sequential_ids']=kw['sequential_ids'][:20]
  with self.assertRaises(ValueError):compare_sequential(rows,**kw)
  result=compare_sequential(rows,cap=20,**kw)
  self.assertEqual(result['matched_size'],20)

if __name__=='__main__':unittest.main()
