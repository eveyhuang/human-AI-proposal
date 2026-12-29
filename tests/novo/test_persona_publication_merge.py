import copy
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('persona_merge', ROOT / 'scripts/novo/deduplicate_proposal_personas.py')
module = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(module)


class PublicationMergeTests(unittest.TestCase):
    def test_union_members_keep_canonical_text_and_preserve_originals(self):
        card = {'members': [{'member_key': 'a', 'usable_paper_count': 1}, {'member_key': 'b', 'usable_paper_count': 1}],
                'publications': [{'source_id': 'openalex:W1', 'title': 'Study', 'abstract': 'Original text.', 'member_keys': ['a']},
                                 {'source_id': 'openalex:W2', 'title': 'Study', 'abstract': 'Variant text.', 'member_keys': ['b']}]}
        original = copy.deepcopy(card)
        decision = {'ids': ['W1', 'W2'], 'action': 'merge', 'keep': 'W1', 'reason': 'Same work.', 'sources': ['source']}
        result, audit = module.merge_card(card, [decision])
        self.assertEqual(card, original)
        self.assertEqual(len(result['publications']), 1)
        self.assertEqual(result['publications'][0]['abstract'], 'Original text.')
        self.assertEqual(result['publications'][0]['member_keys'], ['a', 'b'])
        self.assertEqual(audit[0]['original_records'], original['publications'])
        self.assertEqual([m['usable_paper_count'] for m in result['members']], [1, 1])
        repeated, new_audit = module.merge_card(result, [decision])
        self.assertEqual(repeated['publications'], result['publications'])
        self.assertFalse(new_audit)

    def test_singleton_and_distinct_edition_not_dropped(self):
        card = {'members': [{'member_key': 'a', 'usable_paper_count': 1}],
                'publications': [{'source_id': 'openalex:W1', 'title': 'Study', 'abstract': 'Text.', 'member_keys': ['a']}]}
        decision = {'ids': ['W1', 'W2'], 'action': 'merge', 'keep': 'W2', 'reason': 'Same work.', 'sources': []}
        result, audit = module.merge_card(card, [decision])
        self.assertEqual(result['publications'], card['publications'])
        self.assertFalse(audit)
        decision['action'] = 'retain'
        card['publications'].append(dict(card['publications'][0], source_id='openalex:W2'))
        result, audit = module.merge_card(card, [decision])
        self.assertEqual(len(result['publications']), 2)
        self.assertFalse(audit)


if __name__ == '__main__': unittest.main()
