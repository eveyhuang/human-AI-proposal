import copy
import unittest
from NOVO.scientific_abstract import validate_abstract


class AbstractTests(unittest.TestCase):
    def setUp(self):
        self.record={'components':{'methods':{'items':[{'item_id':'m1'},{'item_id':'m2'}]}},
                     'scientific_abstract':{'sentences':[{'text':'We propose method X.','source_item_ids':['m1']}],
                     'omitted_items':[{'item_id':'m2','reason':'Detailed implementation retained in components.'}],
                     'citations':[],'unresolved':[]}}
        self.policy={'target_min_words':300,'target_max_words':450}
    def test_coverage_and_length_do_not_reroll_science(self):
        self.assertEqual(validate_abstract(self.record,[],self.policy),[])
        self.assertEqual(self.record['scientific_abstract']['text'],'We propose method X.')
        self.assertEqual(self.record['scientific_abstract']['length_status'],'outside_target_retained')
    def test_unknown_items_missing_ledger_and_fabricated_citations_rejected(self):
        for mutation in ('unknown','missing','citation'):
            r=copy.deepcopy(self.record)
            if mutation=='unknown':r['scientific_abstract']['sentences'][0]['source_item_ids']=['made_up']
            if mutation=='missing':r['scientific_abstract']['omitted_items']=[]
            if mutation=='citation':r['scientific_abstract']['citations']=[{'section_id':'s','quote':'Invented et al.'}]
            self.assertTrue(validate_abstract(r,[{'section_id':'s','text':'Actual source.'}],self.policy))
