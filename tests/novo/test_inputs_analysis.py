"""Scientific accounting and external-validation boundaries on small fixtures."""
import json
import tempfile
import unittest
from pathlib import Path

from NOVO.novo_contracts import ContractError
from NOVO.idea_census import build_incidence, frequency_spectrum, compare_sources
from NOVO.generation_scaling import accumulation_curve, rarefaction_orders
from NOVO.proposal_quality import export_rating_packets, validate_ratings, weighted_score_summary


class AnalysisInterfaces(unittest.TestCase):
    def setUp(self):
        self.proposals=[{'proposal_uid':f'p{i}','call_id':'c','origin':'applicant' if i<2 else 'ai',
                         'model':'model','replicate_id':'r','chain_id':'chain','order':i+1,'cost':.1,
                         'sections':[{'section_id':'main','text':f'Anonymous science {i}'}],
                         'call_packet':{'scientific_scope':'science','outcome':'SECRET'}} for i in range(4)]
        self.codebook={'codebook_id':'v1','call_id':'c','expert_validated':True,'rater_ids':['expert'],
                       'ideas':[{'idea_id':i,'definition':i} for i in ['A','B','C']]}
        self.annotations=[{'proposal_uid':f'p{i}','codebook_id':'v1','complete':True,
                           'expert_validated':True,'rater_ids':['expert'],'idea_ids':[idea]}
                          for i,idea in enumerate(['A','A','B','C'])]
        self.incidence=build_incidence(self.proposals,self.annotations,self.codebook)

    def test_literal_counts_and_comparisons(self):
        spectrum=frequency_spectrum(self.incidence)
        self.assertEqual(spectrum['D'],3)
        self.assertEqual(spectrum['F'],{1:2,2:1})
        compared=compare_sources(self.incidence,['p0','p1'],['p2','p3'])
        self.assertEqual(compared['human_only_in_sample'],['A'])
        self.assertEqual(compared['ai_only_in_sample'],['B','C'])
        self.assertTrue(compared['equal_size'])
        self.assertEqual(sum(k*v for k,v in spectrum['F'].items()),4)

    def test_missing_experts_and_uncertainty_never_become_absence(self):
        with self.assertRaises(ContractError):
            build_incidence(self.proposals,self.annotations,{**self.codebook,'expert_validated':False})
        annotations=[dict(x) for x in self.annotations]
        annotations[0]['unresolved_idea_ids']=['B']
        incidence=build_incidence(self.proposals,annotations,self.codebook)
        lower=frequency_spectrum(incidence,['p0'],unresolved='exclude')
        upper=frequency_spectrum(incidence,['p0'],unresolved='include')
        self.assertEqual((lower['D'],upper['D'],lower['unresolved_pairs']),(1,2,1))
        with self.assertRaises(ContractError): frequency_spectrum(incidence,unresolved='error')
        with self.assertRaises(ContractError): frequency_spectrum(self.incidence+self.incidence)

    def test_sequential_crossings_are_observed_prefixes(self):
        curve=accumulation_curve(self.proposals,self.incidence,checkpoints=[1,2,3,4],
             condition='G-sequential-different',target_count=4,target_vendi=1.5,
             vendi_fn=lambda ids:{1:1.,2:1.7,3:1.4,4:1.6}[len(ids)],
             heldout_human_idea_ids=['A','B','D'],attempts_by_checkpoint={4:5})
        self.assertEqual(curve['count_crossing']['status'],'not_reached_within_measured_budget')
        self.assertEqual(curve['vendi_crossing']['first_measured_crossing'],2)
        self.assertFalse(curve['vendi_crossing']['remains_above_at_later_checkpoints'])
        self.assertEqual(curve['curve'][-1]['accepted_yield'],.8)
        self.assertAlmostEqual(curve['curve'][-1]['heldout_human_type_coverage'],2/3)
        with self.assertRaises(ContractError):
            accumulation_curve(list(reversed(self.proposals)),self.incidence,checkpoints=[4],condition='G-sequential-different')
        with self.assertRaises(ContractError): rarefaction_orders(self.proposals,draws=2,seed=1,condition='G-sequential-different')
        self.assertEqual(rarefaction_orders(self.proposals,draws=2,seed=3,condition='G-independent'),
                         rarefaction_orders(self.proposals,draws=2,seed=3,condition='G-independent'))

    def test_blinded_packet_import_and_weighted_summary(self):
        rubric={'checked':True,'rubric_id':'quality-v1','criteria':[{'criterion_id':'merit','allowed_values':[1,2,3],
                                                                'anchors':{'1':'weak','2':'adequate','3':'strong'}}]}
        assignments=[{'proposal_uid':p['proposal_uid'],'rater_id':r,'inclusion_probability':.5}
                     for p in self.proposals for r in ['r1','r2']]
        with tempfile.TemporaryDirectory() as temporary:
            report=export_rating_packets(self.proposals,assignments,rubric,temporary,seed=12)
            packets=[json.loads(x) for x in Path(report['packets_path']).read_text().splitlines()]
            linkage=[json.loads(x) for x in Path(report['restricted_linkage_path']).read_text().splitlines()]
            self.assertNotIn('SECRET',json.dumps(packets))
            self.assertNotIn('proposal_uid',json.dumps(packets))
            self.assertEqual(report['status'],'awaiting_external_validation')
            ratings=[{'blinded_proposal_id':p['blinded_proposal_id'],'rater_id':p['rater_id'],
                      'rubric_id':'quality-v1','criterion_id':'merit','rater_type':'human','score':2,
                      'justification':'Evidence quote in section main','confidence':.9} for p in packets]
            self.assertTrue(validate_ratings(ratings,linkage,rubric)['complete'])
            self.assertFalse(validate_ratings(ratings[:-1],linkage,rubric)['complete'])
            summaries=weighted_score_summary(ratings,linkage,criterion_id='merit')
            self.assertTrue(all(x['mean']==2 and x['n_proposals']==2 and x['n_ratings']==4 for x in summaries))
            with self.assertRaises(ContractError): validate_ratings([{**ratings[0],'rater_type':'ai'}],linkage,rubric)
            with self.assertRaises(ContractError): validate_ratings([{**ratings[0],'score':99}],linkage,rubric)


if __name__=='__main__': unittest.main()
