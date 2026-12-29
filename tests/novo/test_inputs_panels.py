"""Call replication, native panel matching and scientific support boundaries."""
import copy
import math
import unittest
from NOVO.novo_contracts import ContractError
from NOVO.panel_analysis import (proposal_panels, review_panels, aggregate_call_effects,
                                paired_panel_contrasts, recognition_metrics)
try:
    import numpy
    HAS_NUMPY=True
except ImportError:
    HAS_NUMPY=False


def embedding(uid,vector,*,origin='applicant',kind='proposal',component='whole',stance='whole',target=None):
    return {'sample_uid':uid,'entity_kind':kind,'call_id':'c','family_id':'f','origin':origin,
            'model':'m' if origin=='ai' else None,'condition':'independent' if origin=='ai' else None,
            'replicate_id':'r1' if origin=='ai' else None,'proposal_uid':target,
            'representation':'verified_neutral','component':component,'stance':stance,
            'presence_status':'present' if vector is not None else 'absent','vector':vector,'audited':True,
            'provenance':{'encoder_revision':'encoder@1','tokenizer_revision':'tokenizer@1',
                          'model_id':'encoder','content_tokens':448,'overlap':64,'hidden_layer':'last',
                          'special_token_policy':'content_only','pooling':'assigned_token_mean',
                          'extraction_version':'1','source_hash':'source-'+uid}}


def cohort(native=2,**extra):
    return {'call_id':'c','family_id':'f','model':'m','condition':'independent','replicate_id':'r1',
            'human_ids':[f'h{i}' for i in range(native)],'ai_ids':[f'a{i}' for i in range(native)],
            'N_c':native,**extra}


@unittest.skipUnless(HAS_NUMPY,'Numerical panel tests require optional numpy environment')
class PanelsTests(unittest.TestCase):
    def test_whole_proposals_native_and_mixed_provenance_gate(self):
        rows=[embedding('h0',[1,0]),embedding('h1',[0,1]),
              embedding('a0',[1,0],origin='ai'),embedding('a1',[1,1],origin='ai')]
        panels=proposal_panels(rows,[cohort()])
        self.assertEqual(panels[0]['matched_size'],2)
        self.assertLess(panels[0]['effect']['spread']['log_ratio'],0)
        self.assertEqual(len(aggregate_call_effects(panels)),1)
        with self.assertRaises(ContractError): proposal_panels(rows,[{**cohort(),'N_c':3}])
        bad=copy.deepcopy(rows);bad[2]['provenance']['encoder_revision']='different'
        with self.assertRaises(ContractError): proposal_panels(bad,[cohort()])
        missing=proposal_panels(rows[:-1],[cohort()])[0]
        self.assertEqual(missing['status'],'incomplete_component_records')
        self.assertIsNone(missing['effect'])

    def test_component_matching_retains_presence_and_native_count(self):
        rows=[embedding(f'h{i}',vec,component='hypothesis') for i,vec in enumerate([[1,0],[0,1],[1,1]])]
        rows += [embedding(f'a{i}',vec,origin='ai',component='hypothesis') for i,vec in enumerate([[1,0],[1,1],None])]
        result=proposal_panels(rows,[cohort(3)],seed=7)[0]
        self.assertEqual((result['native_size'],result['matched_size']),(3,2))
        self.assertEqual(result['human_presence']['present'],3)
        self.assertEqual(result['ai_presence']['present_fraction_resolved_applicable'],2/3)
        self.assertEqual(result['selected_human_ids'],proposal_panels(rows,[cohort(3)],seed=7)[0]['selected_human_ids'])
        bad=copy.deepcopy(rows);bad[-1]['vector']=[0,0]
        with self.assertRaises(ContractError): proposal_panels(bad,[cohort(3)])

    def test_review_attention_and_target_membership(self):
        rows=[embedding('h0',[1,0],kind='review',target='p'),embedding('h1',[0,1],kind='review',target='p'),
              embedding('a0',[1,0],origin='ai',kind='review',target='p'),embedding('a1',[1,1],origin='ai',kind='review',target='p')]
        panel=review_panels(rows,[cohort(R_ci=2,proposal_uid='p')])[0]
        self.assertEqual(panel['presence_endpoint'],'component_attention')
        bad=copy.deepcopy(rows);bad[-1]['proposal_uid']='other'
        with self.assertRaises(ContractError): review_panels(bad,[cohort(R_ci=2,proposal_uid='p')])

    def test_whole_missingness_cannot_shrink(self):
        rows=[embedding('h0',[1,0]),embedding('h1',[0,1]),
              embedding('a0',[1,0],origin='ai'),embedding('a1',None,origin='ai')]
        panel=proposal_panels(rows,[cohort()])[0]
        self.assertEqual(panel['status'],'incomplete_whole_support')
        self.assertIsNone(panel['effect'])

    def test_common_support_component_contrast_has_identical_membership(self):
        rows=[]
        for component in ['question','method']:
            for origin,prefix in [('applicant','h'),('ai','a')]:
                for i,vector in enumerate([[1,0],[0,1],[1,1],[1,-1]]):
                    absent=(component=='question' and i==2) or (component=='method' and i==3)
                    rows.append(embedding(f'{prefix}{i}',None if absent else vector,origin=origin,component=component))
        dimensions=[('verified_neutral','question','whole'),('verified_neutral','method','whole')]
        panels=proposal_panels(rows,[cohort(4)],dimensions=dimensions,support='common_support')
        self.assertEqual([row['matched_size'] for row in panels],[2,2])
        self.assertEqual(panels[0]['selected_human_ids'],panels[1]['selected_human_ids'])
        self.assertEqual(panels[0]['selected_ai_ids'],panels[1]['selected_ai_ids'])
        contrast=paired_panel_contrasts(panels,left={'component':'question'},right={'component':'method'})
        self.assertAlmostEqual(contrast[0]['effect']['spread']['log_ratio'],0.)
        self.assertEqual(panels[0]['native_size'],4)
        self.assertEqual(panels[0]['human_presence']['present'],3)
        changed=copy.deepcopy(rows);changed[-1]['provenance']['overlap']=32
        with self.assertRaises(ContractError): proposal_panels(changed,[cohort(4)],dimensions=dimensions)


class AggregationTests(unittest.TestCase):
    def test_target_then_replicate_weighting_and_contrasts(self):
        rows=[]
        for replicate,targets in [('r1',[1.,3.]),('r2',[8.])]:
            for i,effect in enumerate(targets):
                for stance,offset in [('weakness',0),('strength',1)]:
                    rows.append({'call_id':'c','family_id':'f','model':'m','condition':'independent',
                                 'replicate_id':replicate,'proposal_uid':str(i),'representation':'verified_neutral',
                                 'entity_kind':'review','component':'whole','stance':stance,
                                 'effect':{'spread':{'log_ratio':effect+offset}}})
        aggregated=aggregate_call_effects([x for x in rows if x['stance']=='weakness'])[0]
        self.assertEqual(aggregated['effect'],5.)  # mean(mean(1,3),mean(8)), not mean(1,3,8)
        contrast=paired_panel_contrasts(rows,left={'stance':'weakness'},right={'stance':'strength'})
        self.assertEqual(aggregate_call_effects(contrast)[0]['effect'],-1.)
        with self.assertRaises(ContractError): aggregate_call_effects(rows+rows)

    def test_expert_recognition_keeps_uncertain_claims(self):
        reference={'expert_validated':True,'independent_reference':True,'rater_ids':['external'],
                   'opportunity_set_id':'issues-v1','proposal_uid':'p','issues':[{'issue_id':'i1'},{'issue_id':'i2'}]}
        claims=[{'review_uid':'r','claim_id':str(i),'proposal_uid':'p','expert_validated':True,'rater_ids':['expert'],
                 'supported':value,'matched_issue_ids':['i1'] if i==0 else []} for i,value in enumerate([True,False,None])]
        result=recognition_metrics(reference,claims)
        self.assertEqual((result['precision'],result['recall'],result['unsupported_claim_rate']),(.5,.5,.5))
        self.assertEqual(result['claims_unresolved'],1)
        self.assertEqual(result['omitted_issue_ids'],['i2'])
        with self.assertRaises(ContractError): recognition_metrics({**reference,'independent_reference':False},claims)
        with self.assertRaises(ContractError): recognition_metrics(reference,claims+claims)


if __name__=='__main__':unittest.main()
