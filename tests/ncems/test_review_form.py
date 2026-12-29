import unittest
from NCEMS.ingest import build_review_sections
from NCEMS.contracts import CRITERIA

class ReviewFormTests(unittest.TestCase):
    def test_symmetric_criteria_and_overall_without_score_boilerplate(self):
        human={};ai={'criterion_scores':[],'assessment_text':'Overall evidence uses 200 samples.','overall_score':4}
        for i,(key,_) in enumerate(CRITERIA,1):
            text=f'Test criterion {i} supports 20 samples.'
            human[key+'_justification']=text;human[key+'_score']=i
            ai['criterion_scores'].append(dict(criterion_id=str(i),score=i,rationale=text))
        human['overall_rating_summary']=ai['assessment_text'];human['overall_rating_score']=4
        self.assertEqual(build_review_sections(human),build_review_sections(ai))
        self.assertEqual(len(build_review_sections(ai)),5)
        self.assertNotIn('Score:',str(build_review_sections(human)))
        self.assertIn('200 samples',str(build_review_sections(human)))
        self.assertEqual(human['overall_rating_score'],4)
    def test_empty_no_placeholder(self):
        self.assertEqual(build_review_sections({'overall_rating_score':5}),[])

if __name__=='__main__':unittest.main()
