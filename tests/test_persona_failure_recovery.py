import json
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts/novo'))
from repair_persona_failures import repair
from NOVO.proposal_memory import POLICY


def fixture():
    req={'task':'proposal','model':'example','expected_sections':[{'section_id':'s','heading':'Science','max_characters':200}],'allowed_source_ids':[],'memory_policy':POLICY}
    obj={'title':'Title','sections':[{'section_id':'s','heading':'Science','text':'Heading\n\nA scientific proposal with unchanged content.'}], 'completion_flags':[],'resource_assumptions':[],'cited_source_ids':[], 'memory_summary':{'text':'A summary.','source_quotes':[{'section_id':'s','quote':'Heading A scientific'}]}}
    return req,obj


class RecoveryTests(unittest.TestCase):
    def test_whitespace_and_empty_sections_preserve_science(self):
        req,obj=fixture();original=obj['sections'][0].copy()
        obj['sections'] += [{'section_id':'unused','heading':'','text':''},{'completion_flags':[],'resource_assumptions':[]}]
        result,audit=repair(req,{'finish_reason':'completed','raw_response':json.dumps(obj)})
        self.assertEqual(result['sections'],[original])
        self.assertEqual(result['memory_summary']['source_quotes'][0]['quote'],'Heading\n\nA scientific')
        self.assertTrue(audit['scientific_text_preserved'])

    def test_noncompleted_not_salvaged(self):
        req,obj=fixture()
        for finish in ['refusal','incomplete','safety']:
            with self.subTest(finish=finish),self.assertRaises(ValueError):
                repair(req,{'finish_reason':finish,'raw_response':json.dumps(obj)})

    def test_hard_limits_and_missing_summary_not_waived(self):
        req,obj=fixture();req['expected_sections'][0]['max_characters']=3
        with self.assertRaises(ValueError):repair(req,{'finish_reason':'completed','raw_response':json.dumps(obj)})
        req,obj=fixture();obj['memory_summary']['text']=''
        with self.assertRaises(ValueError):repair(req,{'finish_reason':'completed','raw_response':json.dumps(obj)})

    def test_arbitrary_prefix_not_removed(self):
        req,obj=fixture()
        with self.assertRaises(ValueError):repair(req,{'finish_reason':'completed','raw_response':'Unknown text'+json.dumps(obj)})


if __name__=='__main__':unittest.main()
