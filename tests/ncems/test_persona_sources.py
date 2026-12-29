import unittest
from NCEMS.personas import sanitize_card

class PersonaSourceTests(unittest.TestCase):
    def test_allowlist_removes_target_and_missing_dates_do_not_block(self):
        card={'human_proposal_title':'LEAK','human_proposal_id':5,'funding':'LEAK','team_members':['NAME'], 'team_member_profiles':[{'author_name':'NAME','domains':['methods'],'paper_summaries':[{'pmid':'123','title':'Published work','summary':'Science'}]}]}
        result=sanitize_card(card,deadline='2024-06-01')
        self.assertNotIn('LEAK',str(result['payload']));self.assertNotIn('NAME',str(result['payload']))
        self.assertTrue(result['eligible']);self.assertEqual(result['reasons'],[])
        self.assertEqual(result['temporal_policy'],'no_cutoff')
        self.assertNotIn('publication_date',result['payload']['members'][0]['publication_evidence'][0])
    def test_year_precision_not_invented(self):
        card={'team_member_profiles':[{'paper_summaries':[{'year':'2023','title':'Earlier'},{'year':'2024','title':'Ambiguous'}]}]}
        result=sanitize_card(card,deadline='2024-06-01')
        evidence=result['payload']['members'][0]['publication_evidence']
        self.assertEqual(len(evidence),2);self.assertEqual(evidence[0]['publication_date'],'2023')
        self.assertEqual(evidence[1]['publication_date'],'2024')
        self.assertTrue(result['eligible'])
    def test_later_publications_are_retained_without_cutoff(self):
        card={'team_member_profiles':[{'paper_summaries':[{'publication_date':'2026-11-23','title':'Later work'}]}]}
        self.assertEqual(sanitize_card(card),sanitize_card(card,deadline='2020-01-01'))
        self.assertTrue(sanitize_card(card)['eligible'])
    def test_missing_evidence_still_blocks(self):
        result=sanitize_card({'team_member_profiles':[]})
        self.assertFalse(result['eligible']);self.assertEqual(result['reasons'],['missing_supported_profile'])

if __name__=='__main__':unittest.main()
