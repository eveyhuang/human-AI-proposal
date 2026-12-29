"""Offline checks of the NOVO/NCEMS adapter and multi-call estimands."""
import math
import unittest
import numpy as np
from NOVO.cohort_analysis import exact_family_sign_flip,infer,proposal_condition_contrasts,component_omnibus_inputs
from NOVO.diversity_inference import set_metrics


class CohortAnalysisTests(unittest.TestCase):
    def test_equal_call_not_equal_family_estimand(self):
        rows=[{'call_id':'a','family_id':'x','effect':1.0},
              {'call_id':'b','family_id':'x','effect':1.0},
              {'call_id':'c','family_id':'y','effect':4.0}]
        out=infer(rows,{'bootstrap_draws':1000,'seed':7})
        self.assertEqual(out['estimate'],2.0)
        self.assertEqual(out['families'],2)
        self.assertEqual(out['calls'],3)
        self.assertEqual(exact_family_sign_flip(rows),.5)

    def test_vectorized_bootstrap_preserves_scalar_draws(self):
        from NOVO.diversity_inference import family_bootstrap
        groups=[np.array([-.9,-.1]),np.array([.4]),np.array([.2,.8,1.1])]
        rows=[dict(call_id=f'{i}-{j}',family_id=str(i),effect=float(v)) for i,g in enumerate(groups) for j,v in enumerate(g)]
        rng=np.random.default_rng(19);draws=1000
        scalar=np.array([np.concatenate([groups[i] for i in rng.integers(0,3,3)]).mean() for _ in range(draws)])
        observed=np.concatenate(groups).mean()
        r=family_bootstrap(rows,draws=draws,seed=19)
        self.assertTrue(np.allclose(r['interval'],np.quantile(scalar,[.025,.975]),atol=1e-14))
        self.assertEqual(r['p'],(1+int((abs(scalar-observed)>=abs(observed)-1e-15).sum()))/(draws+1))

    def test_ncems_metric_equivalence(self):
        from diversity_facets import mean_pairwise,vendi_scores
        x=np.random.default_rng(9).normal(size=(7,11))
        new=set_metrics(x)
        self.assertAlmostEqual(new['spread'],mean_pairwise(x),places=12)
        self.assertAlmostEqual(new['vendi_q1'],vendi_scores(x,qs=(1,))[1],places=10)

    def test_persona_eligible_support_and_no_slot_pairing(self):
        rows=[]
        for c,n in [('human',4),('G-independent',4),('G-persona',2),('G-sequential-different',4)]:
            for i in range(n):
                rows.append(dict(sample_uid=c+str(i),component='whole',condition=c,presence_state='present',
                    vector=[1.,float(i+1),float(i%2)],slot_index=100+i if c=='G-persona' else i+1))
        sources=[{'condition':'G-persona','matched_human_proposal_uid':'human'+str(i)} for i in range(2)]
        cfg={'seed':1,'matching_draws':3,'call_families':{'c':'f'}}
        results,registry=proposal_condition_contrasts(rows,sources,cfg,'c','biolinkbert')
        persona=next(r for r in results if r['condition']=='G-persona' and r['component']=='whole' and r['metric']=='spread')
        self.assertEqual(persona['matched_n'],2)
        self.assertIsNotNone(persona['effect'])
        for draw in registry[persona['support_hash']]:self.assertEqual(set(draw['human']),{'human0','human1'})

    def test_omnibus_requires_same_complete_members(self):
        from NOVO.cohort_analysis import COMPONENTS
        rows=[]
        for c in ['human','G-independent']:
            for i in range(4):
                for component in COMPONENTS:
                    if i==3 and component=='hypothesis':continue
                    rows.append(dict(sample_uid=c+str(i),condition=c,component=component,
                        presence_state='present',vector=[1.,i+1.,float(i%2)]))
        result=component_omnibus_inputs(rows,{'seed':1,'matching_draws':3,'call_families':{'c':'f'}},'c','biolinkbert')
        r=next(r for r in result if r['condition']=='G-independent')
        self.assertEqual(r['matched_n'],3)
        self.assertTrue(np.allclose(r['effects'],0))
        self.assertTrue(all(not uid.endswith('3') for d in r['sampled_members'] for pool in d.values() for uid in pool))


if __name__=='__main__':unittest.main()
