import unittest

from NOVO.review_version_merge import merge_versions
import test_inputs as inputs
from NOVO.novo_ingest import ingest,human_measurement_sources


def row(identifier, text, score=2):
    return dict(assessment_uid='assessment:'+identifier, source_id=identifier,
                proposal_uid='p', reviewer_uid='r', text=text,
                numeric_score=score, source_hash='hash-'+identifier)


class MergeTests(unittest.TestCase):
    def test_union_deduplicates_across_versions_and_preserves_source_offsets(self):
        rows=[row('1','  Shared sentence. Unique earlier detail. Shared sentence.\n'),
              row('2','Shared sentence. Unique later detail.')]
        merged=merge_versions(rows)
        self.assertEqual(merged['text'],'Shared sentence.\n\nUnique earlier detail.\n\nShared sentence.\n\nUnique later detail.')
        self.assertEqual(merged,merge_versions(list(reversed(rows))))
        sources={r['assessment_uid']:r['text'] for r in rows}
        for span in merged['source_spans']:
            self.assertEqual(merged['text'][span['merged_start']:span['merged_end']],
                             sources[span['assessment_uid']][span['source_start']:span['source_end']])
        self.assertEqual(len(merged['exact_repeated_segments_removed']),1)
        self.assertEqual(merged['numeric_score'],2)

    def test_conflicting_scores_not_averaged_and_distinct_claims_kept(self):
        merged=merge_versions([row('1','No collaboration described.',2),row('2','Collaboration now described.',4)])
        self.assertIsNone(merged['numeric_score'])
        self.assertTrue(merged['score_conflict'])
        self.assertEqual(merged['source_scores'],[2,4])
        self.assertIn('No collaboration',merged['text'])
        self.assertIn('Collaboration now',merged['text'])

    def test_exact_duplicate_counts_once(self):
        merged=merge_versions([row('1','Same review.'),row('2','Same review.')])
        self.assertEqual(merged['text'],'Same review.')
        self.assertEqual(len(merged['merged_from']),2)

    def test_never_combine_distinct_reviewers_or_proposals(self):
        for field in ['reviewer_uid','proposal_uid']:
            other=row('2','Other.');other[field]='other'
            with self.assertRaises(ValueError):merge_versions([row('1','First.'),other])


class MergeIngestionTests(unittest.TestCase):
    setUp = inputs.InputsTests.setUp
    def test_merged_review_count_and_downstream_selection(self):
        self.config.update({'eligibility_policy':{
            'stage_policy_id':'merged-v1','merge_review_versions':True,
            'admissible_activity_statuses':['Complete'],
            'scientific_proposals':{'p1':True,'p2':True,'p3':True},
            'substantive_assessments':{f'p{p}-{r}-{v}':True for p in range(1,4) for r in range(3) for v in range(2)}},
            'call_packet_manifest':{'c1':inputs.packet('c1'),'c2':inputs.packet('c2')}})
        out=ingest(self.config)
        self.assertEqual(len(out['records']['assessment_versions']),8)
        self.assertEqual(len(out['records']['selected_assessments']),7)
        self.assertEqual([p['R_ci_text'] for p in out['records']['review_panels']],[2,3,2])
        self.assertEqual(out['counts']['merged_reviewer_groups'],1)
        merged=next(r for r in out['records']['selected_assessments'] if r.get('merged_from'))
        self.assertIn(merged['assessment_uid'],out['records']['review_panels'][0]['selected_assessment_ids'])
        self.assertNotIn('assessment_version_chronology_unresolved',out['warnings'])
        reviews=[r for r in human_measurement_sources(out['records']) if r['entity_kind']=='review']
        self.assertEqual(len(reviews),7)
        self.assertEqual(next(r for r in reviews if r['record_id']==merged['assessment_uid'])['sections'][0]['text'],merged['text'])


if __name__=='__main__':unittest.main()
