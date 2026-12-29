import copy
import unittest
from NCEMS.measurement import _claim_views
from NCEMS.facets import compute
from analysis_fixtures import records


class ReviewLabelPolicyTests(unittest.TestCase):
    def test_plural_aliases_merge_views_without_editing_raw_claims(self):
        source={'claims':[
            {'claim_id':'a','appraisal_text':'First appraisal.','component_types':['method','methods'],'stance':'strength'},
            {'claim_id':'b','appraisal_text':'Second appraisal.','component_types':['methods','dataset'],'stance':'weakness'}]}
        original=copy.deepcopy(source)
        views={(c,s):text for c,s,text in _claim_views(source,'canonical_plural_aliases_v1')}
        self.assertEqual(source,original)
        self.assertEqual(views['methods','whole'],'First appraisal.\nSecond appraisal.')
        self.assertEqual(views['datasets','whole'],'Second appraisal.')
        self.assertNotIn(('method','whole'),views)
        self.assertEqual(views['whole','whole'],'First appraisal.\nSecond appraisal.')

    def test_contrast_scope_retains_all_single_view_metrics(self):
        settings={'metrics':['spread'],'matching_draws':2,'reference_draws':2}
        full=compute(records(),config=settings)
        scoped=compute(records(),config={**settings,'contrast_components':['whole','methods']})
        self.assertEqual(full['metric_rows'],scoped['metric_rows'])
        expected=[r for r in full['contrasts'] if r['left_view'][1] in ('whole','methods') and r['right_view'][1] in ('whole','methods')]
        self.assertEqual(expected,scoped['contrasts'])

    def test_condition_contrasts_keep_components_and_stances_separate(self):
        result=compute(records(),config={'metrics':['spread'],'matching_draws':2,'reference_draws':2})
        targets=[r for r in result['contrasts'] if r['task']=='reviews' and r.get('target_uid') and r['contrast_axis']=='condition']
        aggregates=[r for r in result['contrasts'] if r['task']=='reviews' and not r.get('target_uid') and r['contrast_axis']=='condition']
        self.assertTrue(aggregates)
        for row in aggregates:
            matched=[r for r in targets if all(r[k]==row[k] for k in ('encoder_key','model','condition','replicate','metric','left_view','right_view')) and r['effect'] is not None]
            self.assertEqual(row['target_n'],len(matched))
            self.assertEqual(len(row['supported_target_ids']),len(set(row['supported_target_ids'])))
            if matched:self.assertAlmostEqual(row['effect'],sum(r['effect'] for r in matched)/len(matched))
