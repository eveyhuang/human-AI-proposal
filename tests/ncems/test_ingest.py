import unittest
from NCEMS.ingest import normalize_sources, scientific_sections

def fixture_bundle():
    proposals=[];reviews=[]
    for cohort,n in [('y1',2),('y2',3)]:
        proposals.append(dict(cohort=cohort,path=cohort+'.json',file_hash=cohort,records=[dict(proposal_id=1,abstract='A test abstract.',full_draft='A scientific methods description.',proposal_status='Accepted')]))
        reviews.append(dict(cohort=cohort,path=cohort+'.xlsx',file_hash=cohort,sheet='Sheet1',records=[dict(id=1,reviewer_id=i,overall_rating_summary=f'Test rationale {i}.',overall_rating_score=i+1) for i in range(n)]))
    return proposals,reviews

class IngestTests(unittest.TestCase):
    def test_collision_pooled_panel_sizes(self):
        p,r=fixture_bundle();b=normalize_sources(p,r)
        self.assertEqual(len(b['calls']),1)
        self.assertEqual(len({x['proposal_uid'] for x in b['proposals']}),2)
        self.assertEqual([x['R_i_text'] for x in b['review_panels']],[2,3])
        self.assertEqual(b['counts']['raw_reviews'],5)
        self.assertNotEqual(b['proposals'][0]['proposal_uid'],b['proposals'][1]['proposal_uid'])
    def test_duplicate_reviewer_preserved_unresolved(self):
        p,r=fixture_bundle();r[0]['records'].append(dict(r[0]['records'][0]))
        b=normalize_sources(p,r)
        self.assertEqual(b['counts']['raw_reviews'],6)
        self.assertTrue(b['errors'])
        self.assertEqual(b['review_panels'][0]['R_i_text'],1)
    def test_unmatched_join_does_not_use_title(self):
        p,r=fixture_bundle();r[0]['records'][0]['id']=999
        self.assertTrue(normalize_sources(p,r)['errors'])
    def test_exact_abstract_dedup(self):
        sections,info=scientific_sections(dict(abstract='Summary.',full_draft='Summary. Full methods.'))
        self.assertEqual(len(sections),1);self.assertTrue(info['abstract_contained_in_full_draft'])
    def test_source_change_identity(self):
        p,r=fixture_bundle();a=normalize_sources(p,r);r[0]['file_hash']='new-source'
        b=normalize_sources(p,r)
        self.assertNotEqual(a['reviews'][0]['review_uid'],b['reviews'][0]['review_uid'])

if __name__=='__main__':unittest.main()
