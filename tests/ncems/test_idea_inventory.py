"""Statistical counting semantics, calibration boundaries and label failures."""
import itertools
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np
import pandas as pd
from NCEMS.idea_inventory import clusters,distinct_counts,rarefaction,si_novelty_counts,fit_threshold,weighted_metrics,import_labels,fixture_check

class IdeaInventoryTests(unittest.TestCase):
    def test_chain_is_not_one_cluster_and_si_rule_uses_all_previous(self):
        self.assertTrue(fixture_check()['fixture_only'])

    def test_strict_similarity_boundary(self):
        s=np.array([[1.,.5],[.5,1.]])
        self.assertEqual(len(set(clusters(s,.5))),2)
        self.assertEqual(len(set(clusters(s,.49))),1)
        self.assertEqual(si_novelty_counts(s,[0,1],.5).tolist(),[1,2])

    def test_rarefaction_matches_enumeration(self):
        labels=np.array([0,0,0,1,1,2])
        expected=[np.mean([len(set(labels[list(ix)])) for ix in itertools.combinations(range(6),k)]) for k in range(1,7)]
        np.testing.assert_allclose(rarefaction(labels),expected)
        panels=np.array([[0,1,3],[0,3,5]])
        np.testing.assert_equal(distinct_counts(labels,panels),[2,3])

    def test_cutoff_respects_weights_and_excludes_uncertain(self):
        f=pd.DataFrame({'label':['same']*5+['different']*20+['uncertain'],
                        'score':[.99]*5+[.8]*19+[.95]+[1.], 'weight':[1]*5+[1]*19+[10]+[1000]})
        tau=fit_threshold(f,'score')
        self.assertEqual(tau,.95)
        m=weighted_metrics(f,'score',tau)
        self.assertEqual(m['false_merge'],0)
        self.assertEqual(m['recall'],1)
        self.assertEqual(m['n_uncertain'],1)
        self.assertIsNone(fit_threshold(f.iloc[1:],'score'))

    def test_empty_or_ungrounded_labels_cannot_calibrate(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'batch').mkdir()
            (p/'label_requests.json').write_text(json.dumps([{'key':'a','a':'AAA','b':'BBB','repeat_of':None}]))
            f,report=import_labels(p)
            self.assertEqual(report['status'],'labels_unavailable')
            (p/'batch/normalized_results.json').write_text(json.dumps([{'key':'a','text':json.dumps({'label':'same','reason':'x','evidence_a':'invented','evidence_b':'BBB'})}]))
            f,report=import_labels(p)
            self.assertEqual(len(f),0)
            self.assertEqual(len(report['invalid']),1)

if __name__=='__main__':unittest.main()
