import copy
import json
import unittest
from NOVO.json_repairs import repair_returned_json
from NOVO.measurement_acceptance import accept_response,POLICY
from NOVO.scientific_components import component_texts
from NOVO.review_components import appraisal_texts
from NOVO.measurement_pipeline import _validate_representation
from NOVO.ai_models_interface import validate_response


class AcceptAllTests(unittest.TestCase):
    def request(self,task='component_extraction'):
        return {'task':task,'model':'gemini-3.8-flash','input_hash':'source',
                'measurement_acceptance_policy':POLICY,'source_sections':[{'section_id':'p','text':'We measure X.'}],
                'abstract_policy':{'target_min_words':1,'target_max_words':100}}

    def test_warnings_do_not_exclude_scientific_text_or_abstract(self):
        original={'components':{'methods':{'status':'not_stated','items':[{'item_id':'m','scientific_text':'Measure X.',
                    'knowledge_status':'feasibility','evidence':[{'section_id':'p','quote':'A mismatched quote'}]}]}},
                  'scientific_abstract':{'sentences':[{'text':'An abstract.','source_item_ids':['unknown']} ]}}
        raw=json.dumps(original);r=accept_response(self.request(),{'raw_response':raw,'finish_reason':'completed'})
        self.assertTrue(r['verification']['accepted_for_analysis']);self.assertFalse(r['verification']['structural_valid'])
        self.assertEqual(component_texts(r)['methods'],'Measure X.')
        self.assertEqual(r['scientific_abstract']['text'],'An abstract.')
        self.assertEqual(r['returned_payload'],original)
        _validate_representation({'record_id':'p','component':'whole','representation':'scientific_abstract_v1',
            'extraction_version':'v3','text':'An abstract.','verification':r['verification']},True)

    def test_missing_quote_repair_preserves_prose(self):
        raw='{"knowledge_status":"background_knowledge,"scientific_text":"A proposal claim."}'
        value,audit=repair_returned_json(raw)
        self.assertEqual(value['scientific_text'],'A proposal claim.')
        self.assertEqual(value['knowledge_status'],'background_knowledge')
        self.assertTrue(audit['syntax_repaired']);self.assertTrue(audit['protected_text_preserved'])

    def test_duplicate_evidence_values_preserved(self):
        value,audit=repair_returned_json('{"quote":"first", "quote":"second"}')
        self.assertEqual(value['quote'],'second')
        self.assertEqual(value['_novo_overwritten_values']['quote'],['first'])
        self.assertEqual(audit['duplicate_keys_preserved'],['quote'])

    def test_stray_token_does_not_absorb_next_component_key(self):
        payload,audit=repair_returned_json('{"methods":{"items":[] his},"preliminary_evidence":{"items":[]}}')
        self.assertIn('preliminary_evidence',payload)
        self.assertTrue(audit['protected_text_preserved'])

    def test_schema_adaptation_retains_nested_components(self):
        payload=[{'aim_id':'a','scientific_text':'Aim.'}, {'methods':{'items':[{'scientific_text':'Method.'}],
                   'scientific_abstract':{'sentences':[{'text':'Abstract.'}]}}}]
        r=accept_response(self.request(),{'raw_response':json.dumps(payload),'finish_reason':'completed'})
        self.assertEqual(component_texts(r)['methods'],'Method.')
        self.assertEqual(r['scientific_abstract']['text'],'Abstract.')
        self.assertEqual(r['returned_payload'],payload)

    def test_review_array_root_and_missing_mapping_kept(self):
        raw='[{"claims":[{"appraisal_text":"Weak methods.","stance":"weakness","component_types":"methods"}]}]'
        r=accept_response(self.request('review_extraction'),{'raw_response':raw,'finish_reason':'completed'})
        self.assertEqual(appraisal_texts(r)['whole'],'Weak methods.')
        self.assertFalse(r['verification']['structural_valid'])

    def test_incomplete_prose_is_not_completed_by_repair(self):
        raw='{"claims":[{"appraisal_text":"This ends mid'
        r=accept_response(self.request('review_extraction'),{'raw_response':raw,'finish_reason':'incomplete'})
        self.assertEqual(r['claims'][0]['appraisal_text'],'This ends mid')
        self.assertEqual(r['provider_finish_reason'],'incomplete')
        self.assertEqual(appraisal_texts(r)['whole'],'This ends mid')
        self.assertIsNone(appraisal_texts(r)['weakness'])

    def test_live_response_path_uses_policy(self):
        r=validate_response(self.request('review_extraction'),{'raw_response':'{"claims":[],}',
             'finish_reason':'completed','returned_model':'gemini-3.8-flash'})
        self.assertTrue(r['verification']['accepted_for_analysis'])
        self.assertTrue(r['json_repair']['syntax_repaired'])


if __name__=='__main__':unittest.main()
