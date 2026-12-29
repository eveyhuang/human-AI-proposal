"""Fast deterministic checks on the exploratory NCEMS analysis."""
import itertools
import unittest

import numpy as np

from NCEMS.within_call import (
    GP, GS, allocation, batch_vendi, exact_auc, resample, sign_p, weight_stat,
)
from NCEMS.pooled_figures import _vendi


class WithinCallTests(unittest.TestCase):
    def test_exact_signs_match_enumeration(self):
        for x in ([0, 1, -2, 3], [0, 0], [1, 1, 1, 1], [-1, -1, .4]):
            sums = [np.dot(s, x) for s in itertools.product([-1, 1], repeat=len(x))]
            self.assertAlmostEqual(sign_p(x), np.mean(np.abs(sums) >= abs(sum(x))-1e-11))
        self.assertAlmostEqual(sign_p([1]*23), 2/2**23)
        self.assertEqual(sign_p([11, 12]), .5)

    def test_reassignment_preserves_applicants(self):
        class Stub:
            cfg = {"permutations": 30}

            def rng(self, key):
                return np.random.default_rng(1)

            def profile_map(self):
                return dict(a="H1", b="H1", c="H2", d="outside")

        reg = dict(human_ids=["H1","H2"], ai_pool_ids=["a","b","c","d"],
                   ai_panel_indices=[[0,1]]*1000)
        h, a, _ = allocation(Stub(), reg, GP, "test")
        for row in np.column_stack((h, a)):
            self.assertEqual(set(row[[0,2,3]]), {0,2,3})
            self.assertEqual(set(row[[1,4]]), {1,4})
            self.assertEqual(row[5],5)
        with self.assertRaises(AssertionError):
            allocation(Stub(), reg, GS, "test")

    def test_condensed_panel_statistic(self):
        rng = np.random.default_rng(91)
        x = rng.normal(size=(9,15))
        x /= np.linalg.norm(x,axis=1)[:,None]
        gram = x @ x.T
        rows = np.stack([rng.permutation(9) for _ in range(37)])
        h,a = rows[:,:3],rows[:,3:]
        ix = np.stack([rng.choice(6,3,replace=False) for _ in range(15)])
        _, got = weight_stat(1-gram,h,a,ix)
        i,j = np.triu_indices(3,1)
        sets = a[:,ix]
        np.testing.assert_allclose(got, (1-gram[sets[:,:,i],sets[:,:,j]]).mean((1,2)))
        np.testing.assert_allclose(batch_vendi(gram,h), [_vendi(gram[np.ix_(v,v)]) for v in h])

    def test_funding_respects_strata_and_ties(self):
        y = np.array([True,True,False,False])
        group = [0,1,0,1]
        scores = np.array([4,3,2,1])
        diff = scores[:,None]-scores[None,:]
        credit = (diff>0)+.5*(diff==0)
        self.assertEqual(exact_auc(credit,y,group), (1.,.5,4))
        self.assertEqual(exact_auc(credit*0+.5,y,group), (.5,1.,4))
        strata = list(zip(group,y))
        ix = resample(strata,np.random.default_rng(1),25)
        for row in ix:
            self.assertCountEqual([strata[i] for i in row],strata)

