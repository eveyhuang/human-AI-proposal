import unittest
from runtime_fixtures import config,bundle,proposal_output
from NCEMS.generation import plan,build_request,validate_response
class ScheduleTests(unittest.TestCase):
 def test_native_counts_and_transport(self):
  report=plan(config(),bundle());self.assertFalse(report['blocked']);self.assertEqual(report['counts']['proposal'],207);self.assertEqual(report['counts']['review'],765)
  chains={}
  for job in report['jobs']:
   if job['condition']=='G-sequential-different':
    self.assertEqual(job['execution_route'],'standard');self.assertEqual(len(job['dependencies']),job['slot_index']-1);chains.setdefault(job['model'],[]).append(job)
   elif job['condition']=='R-focus-diverse':
    self.assertEqual(job['execution_route'],'standard');self.assertEqual(len(job['dependencies']),job['slot_index']-1)
   else:self.assertFalse(job['dependencies']);self.assertEqual(job['execution_route'],'batch')
  chain=next(iter(chains.values()));last=chain[-1]
  req=build_request(last,{x['job_id']:proposal_output() for x in chain[:-1]})
  self.assertEqual(len(req['history_hashes']),20);self.assertEqual(req['history_selection']['eligible_predecessor_count'],22)
  self.assertEqual(req,build_request(last,{x['job_id']:proposal_output() for x in chain[:-1]}))
  with self.assertRaises(ValueError):build_request(last,{})
 def test_missing_personas_keep_schedule(self):
  data=bundle();data['persona_assignments']=[]
  report=plan(config(),data);self.assertEqual(report['counts']['total'],972);self.assertTrue(report['blocked'])
  self.assertTrue(all(x['condition'] in {'G-persona','R-persona'} for x in report['blocked']))
 def test_scores_required(self):
  job=next(j for j in plan(config(),bundle())['jobs'] if j['task']=='review')
  import json
  output={'assessment_text':'Synthetic appraisal','criterion_scores':[{'criterion_id':'merit','score':None,'rationale':'Unknown'}],'overall_score':None,'score_unavailable_reason':'unknown','dossier_limitations':[]}
  with self.assertRaises(ValueError):validate_response(job['request'],{'raw_response':json.dumps(output),'returned_model':job['model'],'finish_reason':'completed'})
 def test_distinct_category_and_overall_score_scales(self):
  import json
  data=bundle(1,[2]);data['call_packet']['score_scale']['allowed_values']=[10,20]
  data['call_packet']['scoring_policy']={'category_allowed_values':[1,2,3,4,5]}
  request=next(j['request'] for j in plan(config(),data)['jobs'] if j['task']=='review')
  output={'assessment_text':'Synthetic appraisal','criterion_scores':[{'criterion_id':'merit','score':4,'rationale':'Synthetic rationale'}],'overall_score':20,'score_unavailable_reason':None,'dossier_limitations':[]}
  response=lambda:{'raw_response':json.dumps(output),'returned_model':request['model'],'finish_reason':'completed'}
  self.assertEqual(validate_response(request,response())['overall_score'],20)
  output['criterion_scores'][0]['score']=20
  with self.assertRaises(ValueError):validate_response(request,response())
 def test_reviewer_personas_cannot_repeat_or_use_target_team(self):
  data=bundle(1,[2]);target=data['proposals'][0]['proposal_uid']
  for row in data['persona_assignments']:
   if row['task']=='review':row['profile_id']='same'
  report=plan(config(),data)
  self.assertTrue(any('distinct within' in b['reason'] for b in report['blocked']))
  data=bundle(1,[2]);data['persona_assignments'][1]['profile_id']='own'
  data['profiles']=[{'profile_id':'own','source_target_uid':target}]
  report=plan(config(),data)
  self.assertTrue(any('own proposal' in b['reason'] for b in report['blocked']))
if __name__=='__main__':unittest.main()
