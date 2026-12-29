"""Geometric identities and bidirectional coverage semantics."""
import unittest
import warnings
import numpy as np
from NCEMS.legacy_figure_audit import effective_regions, core_edge_from_distances


class LegacyFigureAuditTests(unittest.TestCase):
    def test_effective_regions_are_label_invariant_and_drop_outlier(self):
        self.assertAlmostEqual(effective_regions([0, 0, 1, 1]), 2.)
        self.assertAlmostEqual(effective_regions([12, 12, 3, 3, -1]), 2.)
        self.assertAlmostEqual(effective_regions([0, 0, 0, 1]), 1.6)

    def test_two_directions_and_inclusive_boundary(self):
        hh = np.ones((4,4)) - np.eye(4)
        cross = np.ones((4,4)); cross[3,:] = 2.; cross[:,3] = 2.
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            r = core_edge_from_distances(hh, {'test':cross}, {'test':[[0,1,2,3]]})
        self.assertEqual(r['threshold_q90'], 1.)
        self.assertEqual(r['conditions']['test']['human_only_fraction'], .25)
        self.assertEqual(r['conditions']['test']['ai_only_fraction'], .25)

    def test_distance_only_centroid_matches_explicit_centroid(self):
        rng = np.random.default_rng(5)
        h = rng.normal(size=(23,8)); h /= np.linalg.norm(h, axis=1, keepdims=True)
        a = rng.normal(size=(30,8)); a /= np.linalg.norm(a, axis=1, keepdims=True)
        hh = 1-h@h.T; np.fill_diagonal(hh, 0)
        draws = [rng.choice(30,23,replace=False) for _ in range(7)]
        r = core_edge_from_distances(hh, {'test':1-h@a.T}, {'test':draws})
        np.testing.assert_allclose(r['centroid_distance'], np.linalg.norm(h-h.mean(axis=0),axis=1))
        reverse = np.mean([(np.min(1-h@a[ix].T,axis=0)>r['threshold_q90']).mean() for ix in draws])
        self.assertAlmostEqual(r['conditions']['test']['ai_only_fraction'], reverse)

    def test_repeated_or_wrong_size_draw_is_rejected(self):
        hh = np.ones((4,4))-np.eye(4)
        with self.assertRaises(AssertionError):
            core_edge_from_distances(hh, {'test':hh}, {'test':[[0,0,2,3]]})


if __name__ == '__main__': unittest.main()
