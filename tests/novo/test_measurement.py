import unittest
from NOVO.component_embeddings import token_chunks, embed_tokens, embedding_cache_key
from NOVO.scientific_components import validate_components, component_texts, assemble_verified_whole, PRIMARY_COMPONENTS
from NOVO.review_components import validate_review_claims, appraisal_texts

class MeasurementTests(unittest.TestCase):
    def test_complete_token_pooling_without_overlap_duplication(self):
        tokens=list(range(1000))
        result=embed_tokens(tokens, lambda ids:[[float(i+1),1.] for i in ids])
        self.assertEqual(result['token_count'],1000)
        self.assertEqual(sum(c['assigned_count'] for c in result['chunks']),1000)
        self.assertAlmostEqual(result['vector'][0]/result['vector'][1],500.5)
        self.assertEqual(embed_tokens([],lambda _:[])['status'],'empty')
    def test_cache_changes(self):
        args=dict(encoder_revision='abc',tokenizer_revision='abc',representation='original',extraction_version='v1',component='methods')
        self.assertNotEqual(embedding_cache_key('text',**args), embedding_cache_key('text',overlap=32,**args))
    def test_quotes_and_absent_hypothesis(self):
        record={'components':{name:{'status':'not_stated','items':[]} for name in PRIMARY_COMPONENTS}}
        record['components']['methods']={'status':'present','items':[{'item_id':'m1','scientific_text':'Measure X.', 'knowledge_status':'proposed_work', 'evidence':[{'section_id':'s1','quote':'Measure X.'}]}]}
        checked=validate_components(record,[{'section_id':'s1','text':'Measure X.'}])
        self.assertTrue(checked['verification']['structural_valid'])
        self.assertIsNone(component_texts(checked)['hypothesis'])
        self.assertEqual(checked['components']['methods']['items'][0]['evidence'][0]['start'],0)
        with self.assertRaises(ValueError): assemble_verified_whole(checked,'Measure X.')
        record['components']['methods']['items'][0]['evidence'][0]['quote']='Invented result.'
        self.assertFalse(validate_components(record,[{'section_id':'s1','text':'Measure X.'}])['verification']['structural_valid'])
    def test_review_match_is_not_truth(self):
        r={'claims':[{'claim_id':'c1','stance':'weakness','appraisal_text':'Measurement is unclear.', 'component_types':['methods'],'target_item_ids':[], 'mapping_status':'unmapped','review_evidence':[{'section_id':'s','quote':'Measurement is unclear.'}]}]}
        checked=validate_review_claims(r,[{'section_id':'s','text':'Measurement is unclear.'}])
        self.assertTrue(checked['verification']['structural_valid'])
        self.assertEqual(checked['verification']['recognition_validity'],'awaiting_external_validation')
        self.assertIsNone(appraisal_texts(checked)['strength'])
if __name__=='__main__': unittest.main()
