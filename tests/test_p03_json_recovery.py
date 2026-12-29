import sys,json,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/novo'))
from repair_p03_json import repair_saved

class P03RecoveryTests(unittest.TestCase):
    def sample(self):
        req={'task':'proposal','model':'test','expected_sections':[{'section_id':'s','heading':'Science'}],'allowed_source_ids':[]}
        obj={'title':'Title','sections':[{'section_id':'s','heading':'Science','text':'Keep the entire scientific text, including symbols α and quoted claims.'}],'completion_flags':[],'resource_assumptions':[],'cited_source_ids':[]}
        return req,obj
    def test_wrapper_preserves_scientific_content(self):
        req,obj=self.sample();result,audit=repair_saved(req,{'finish_reason':'completed','raw_response':'Formatting preamble\n```json\n'+json.dumps(obj)+'\n```'})
        self.assertEqual(obj,result);self.assertTrue(audit['scientific_text_preserved'])
    def test_multiple_proposals_not_selected(self):
        req,obj=self.sample()
        with self.assertRaises(ValueError):repair_saved(req,{'finish_reason':'completed','raw_response':json.dumps(obj)+'\n'+json.dumps(obj)})
    def test_empty_output_not_invented(self):
        req,_=self.sample()
        with self.assertRaisesRegex(ValueError,'no text'):repair_saved(req,{'finish_reason':'failed','raw_response':''})
    def test_unknown_suffix_rejected(self):
        req,obj=self.sample()
        with self.assertRaises(ValueError):repair_saved(req,{'finish_reason':'completed','raw_response':json.dumps(obj)+'\nSubstantive additional scientific content.'})
if __name__=='__main__':unittest.main()
