import copy,unittest
from NOVO.generation_exports import build_analysis_records
from NOVO.config import validate_config
from test_generation import fixture

class ExportTests(unittest.TestCase):
 def records(self):
  meta=dict(run_id='r',job_id='p',task='proposal',call_id='c',model='gemini-4-carbon',condition='G-independent',target_id=None,slot_index=1,replicate_id=1,attempt_id='a')
  proposal={**meta,'output':dict(title='Science',sections=[dict(section_id='main',heading='Main',text='Scientific content')],resource_assumptions=['metadata only'],completion_flags=[],cited_source_ids=[])}
  review={**meta,'job_id':'v','task':'review','target_id':'human','condition':'R-independent','output':dict(assessment_text='Scientific appraisal',criterion_scores=[{'rationale':'DO NOT EMBED'}],dossier_limitations=['MISSING CV'],overall_score=None,score_unavailable_reason='unknown')}
  humans=[{'proposal_uid':'human','call_id':'c','admissible_dossier':{'sections':[dict(section_id='main',text='Original human science')]}}]
  return [proposal,review],humans
 def test_measurement_inputs_exclude_administrative_text_and_keep_linkage(self):
  rows,h=self.records();result=build_analysis_records(rows,h)
  self.assertEqual(result['proposal_component_inputs'][0]['sections'][0]['text'],'Scientific content')
  v=result['review_claim_inputs_pending_components'][0]
  self.assertEqual(v['review_sections'][0]['text'],'Scientific appraisal')
  self.assertNotIn('MISSING CV',str(v));self.assertNotIn('DO NOT EMBED',str(v))
  self.assertEqual(v['proposal_uid'],'human');self.assertNotIn('component_record',v)
  self.assertEqual(result['reviews'][0]['attempt_id'],'a')
 def test_duplicate_versions_and_wrong_target_fail(self):
  rows,h=self.records();duplicate=copy.deepcopy(rows[0]);duplicate.update(job_id='different',run_id='r2')
  with self.assertRaises(ValueError):build_analysis_records(rows+[duplicate],h)
  h[0]['call_id']='wrong'
  with self.assertRaises(ValueError):build_analysis_records(rows,h)
 def test_opus_panel_is_explicit_not_a_fourth_pooled_model(self):
  from NOVO.novo_contracts import MODELS,PROPOSAL_CONDITIONS,REVIEW_CONDITIONS
  c=dict(schema_version='novo_run_v1',phase='development',models=[*MODELS[:2],'claude-opus-5-5'],proposal_conditions=list(PROPOSAL_CONDITIONS),review_conditions=list(REVIEW_CONDITIONS))
  self.assertTrue(validate_config(c)['valid'])
  c['models'].append('claude-fable-5-2');self.assertFalse(validate_config(c)['valid'])
if __name__=='__main__':unittest.main()
