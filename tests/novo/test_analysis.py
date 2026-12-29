import unittest
from NOVO.diversity_inference import set_metrics,matched_effect,adjust_pvalues,family_bootstrap
from NOVO.novo_synthesis import average_replicates,paired_condition_effects
from NOVO.decision_outcome import auc,assessment_scores
from NOVO.core_edge_analysis import partitions,calibrated_omission

class AnalysisTests(unittest.TestCase):
    def test_vendi_and_zero_denominator(self):
        self.assertAlmostEqual(set_metrics([[1,0],[1,0]])['vendi_q1'],1)
        self.assertAlmostEqual(set_metrics([[1,0],[0,1]])['vendi_q1'],2)
        self.assertAlmostEqual(set_metrics([[1,0,0],[1,0,0],[0,1,0],[0,0,1]])['vendi_q1'],8**.5)
        self.assertIsNone(matched_effect([[1,0],[1,0]],[[1,0],[0,1]])['spread']['log_ratio'])
    def test_fixed_multiplicity_family(self):
        self.assertEqual(adjust_pvalues([.01,None],family_size=9),[.09,None])
    def test_family_effect(self):
        rows=[{'call_id':f'c{i}','family_id':f'f{i//2}','effect':0.} for i in range(6)]
        r=family_bootstrap(rows,draws=200)
        self.assertEqual(r['p'],1);self.assertEqual(r['estimate'],0)
        with self.assertRaises(ValueError):family_bootstrap(rows+rows,draws=200)
        for row in rows: row['effect']=1.
        self.assertLess(family_bootstrap(rows,draws=200)['p'],.01)
    def test_scores_and_omission(self):
        self.assertEqual(auc([1,2],[0,1])['auc'],1)
        self.assertIsNone(auc([1,2],[1,1])['auc'])
        p=partitions(['h1','h2','h3','h4'],calibration_n=2,reference_n=1,seed=2)
        target=p['T'][0]
        self.assertEqual(calibrated_omission(p,['a1'],{target:p['H']},scientific_validation='validated')[0]['excess_omission'],1)
        with self.assertRaises(ValueError): calibrated_omission(p,['a1'],{},scientific_validation='validated')
    def test_joint_component_contrast_and_singular_support(self):
        from NOVO.diversity_inference import joint_component_test
        rows=[{'call_id':str(i),'family_id':str(i),'effects':[i/10,1+i/5,2-i/10]} for i in range(12)]
        result=joint_component_test(rows,[[1,-1,0]],draws=300)
        self.assertEqual(result['status'],'valid');self.assertLess(result['p'],.02)
        result=joint_component_test(rows,[[1,-1,0],[1,0,-1]],draws=300)
        self.assertEqual(result['status'],'singular_contrast_covariance');self.assertIsNone(result['p'])
if __name__=='__main__': unittest.main()
