import copy
import unittest
from NOVO.measurement_validation import validate_parts, mapped_claims
from NOVO.measurement_jobs import validate_measurement, planning_report
from NOVO.scientific_components import PRIMARY_COMPONENTS
from NOVO.measurement_pipeline import _validate_representation


class RecoveryTests(unittest.TestCase):
    def review(self):
        req={'task':'review_extraction','input_hash':'test','source_sections':[{'section_id':'r','text':'Methods are unclear.'}],
             'proposal_sections':[{'section_id':'p','text':'We measure X.'}],
             'component_record':{'components':{'methods':{'items':[{'item_id':'m'}]}}}}
        obj={'claims':[{'claim_id':'c','appraisal_text':'Methods are unclear.','stance':'weakness','component_types':['methods'],
              'review_evidence':[{'section_id':'r','quote':'Methods are unclear.'}], 'target_item_ids':['m'],
              'mapping_status':'mapped','proposal_evidence':[{'section_id':'p','quote':'measure X.','start':99,'end':101}]}],
             'administrative_content':[],'unresolved':[]}
        return req,obj

    def test_exact_offset_recovery_preserves_original(self):
        req,obj=self.review();original=copy.deepcopy(obj);r=validate_parts(req,obj)
        self.assertEqual(obj,original)
        self.assertTrue(r['verification']['mapping_valid'])
        self.assertEqual(r['claims'][0]['proposal_evidence'][0]['start'],3)
        self.assertEqual(len(r['locator_repairs']),1)
        self.assertEqual(len(mapped_claims(r)),1)

    def test_missing_quote_never_repaired_but_basic_survives(self):
        req,obj=self.review();obj['claims'][0]['proposal_evidence'][0]['quote']='invented result'
        r=validate_parts(req,obj)
        self.assertTrue(r['verification']['basic_valid']);self.assertFalse(r['verification']['mapping_valid'])
        self.assertEqual(mapped_claims(r),[]);self.assertEqual(r['locator_repairs'],[])

    def test_repeated_quote_not_assigned_arbitrarily(self):
        req,obj=self.review();req['proposal_sections'][0]['text']='measure X. measure X.'
        r=validate_parts(req,obj);self.assertFalse(r['verification']['mapping_valid']);self.assertEqual(r['locator_repairs'],[])

    def test_basic_review_without_p05(self):
        req,obj=self.review();req.pop('component_record');req.pop('proposal_sections')
        r=validate_parts(req,obj);self.assertTrue(r['verification']['basic_valid']);self.assertFalse(r['verification']['mapping_available'])

    def test_bad_review_evidence_still_fails(self):
        req,obj=self.review();obj['claims'][0]['review_evidence'][0]['quote']='A new appraisal'
        r=validate_parts(req,obj);self.assertFalse(r['verification']['basic_valid'])

    def test_components_retained_but_invalid_abstract_cannot_embed(self):
        req={'task':'component_extraction','input_hash':'test','source_sections':[{'section_id':'p','text':'Measure X.'}],
             'abstract_policy':{'target_min_words':1,'target_max_words':50},'measurement_validation_version':'novo_measurement_validation_v2'}
        obj={'components':{k:{'status':'not_stated','items':[]} for k in PRIMARY_COMPONENTS},
             'scientific_abstract':{'sentences':[{'text':'Measure X.','source_item_ids':['unknown']}],'omitted_items':[],'citations':[],'unresolved':[]}}
        obj['components']['methods']={'status':'present','items':[{'item_id':'m','scientific_text':'Measure X.','knowledge_status':'proposed_work','evidence':[{'section_id':'p','quote':'Measure X.'}]}]}
        r=validate_measurement(req,obj);self.assertTrue(r['verification']['components_valid']);self.assertFalse(r['verification']['abstract_valid'])
        with self.assertRaises(ValueError):
            _validate_representation({'record_id':'p','component':'whole','representation':'scientific_abstract_v1','extraction_version':'v2','text':'Measure X.','verification':r['verification']},False)

    def test_legacy_validation_unchanged(self):
        req,obj=self.review()
        with self.assertRaises(ValueError): validate_measurement(req,obj)

    def test_plan_basic_p10_without_proposal_and_hash_policy(self):
        from pathlib import Path
        from NOVO.config import load_config
        root=Path(__file__).resolve().parents[2]
        cfg=load_config(root/'configs/novo/defaults_v2.yaml');cfg['run_id']='basic-test'
        record={'record_id':'review1','call_id':'call1','review_sections':[{'section_id':'r','text':'Methods unclear.'}]}
        report=planning_report(cfg,'extract-review-claims',[record])
        self.assertEqual(report['blocked'],[])
        request=report['jobs'][0]['request']
        self.assertIsNone(request['component_record'])
        self.assertEqual(request['proposal_sections'],[])
        self.assertEqual(request['measurement_validation_version'],'novo_measurement_validation_v2')
        self.assertIn('No proposal context is required',request['prompt'])


if __name__=='__main__':unittest.main()
