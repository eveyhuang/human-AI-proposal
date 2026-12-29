"""Offline evidence coverage, date precision, and isolation from proposal content."""
import importlib.util
from pathlib import Path
import tempfile
import json
import unittest

PATH = Path(__file__).resolve().parents[2] / 'scripts/novo/prepare_proposal_personas.py'
SPEC = importlib.util.spec_from_file_location('persona_preparation', PATH)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def entry(year=2019, abstract='Measured cell growth.', work='W1'):
    return {'openalex_id': 'A1', 'research_summary': 'SECRET_APPLICATION',
            'articles': [{'openalex_id': work, 'publication_year': year,
                          'title': 'Cell growth study', 'abstract': abstract}]}


class PersonaPreparationTests(unittest.TestCase):
    def setUp(self):
        self.call = {'call_id': 'c', 'call_deadline': '2020-07-01'}
        self.proposal = {'_id': 'p', 'applicant_name': 'Lead', 'co_applicants': '',
                         'proposal_text': 'SECRET_PROPOSAL', 'project_title': 'SECRET_TITLE'}

    def build(self, corpus):
        return module.build_proposal(self.call, self.proposal, 1, corpus,
                                     module.identity_collisions(corpus))

    def test_year_precision_and_no_application_leakage(self):
        assignment, profile, audit = self.build({'Lead': entry()})
        self.assertFalse(assignment['persona_missing'])
        self.assertFalse(profile['checked'])
        paper = profile['publications'][0]
        self.assertNotIn('date', paper)
        self.assertEqual(paper['publication_date_upper_bound'], '2019-12-31')
        self.assertNotIn('SECRET', json.dumps(profile))
        for year, reason in [(2020, 'same_year_date_unresolved'), (2021, 'after_call_year')]:
            assignment, profile, audit = self.build({'Lead': entry(year=year)})
            self.assertTrue(assignment['persona_missing'])
            self.assertIn(reason, audit['evidence_issue_categories'])

    def test_title_only_sensitivity_and_collaborator_rescue(self):
        assignment, _, _ = self.build({'Lead': entry(abstract='')})
        self.assertTrue(assignment['persona_missing'])
        self.assertFalse(assignment['title_only_persona_missing'])
        self.proposal['co_applicants'] = 'Collaborator, Department, University'
        assignment, _, _ = self.build({'Lead': entry(abstract=''), 'Collaborator': entry(work='W2')})
        self.assertFalse(assignment['persona_missing'])
        self.assertTrue(assignment['lead_missing'])
        self.assertEqual(assignment['coverage_status'], 'partial_team_evidence')

    def test_shared_works_deduplicate_without_hiding_identity_flags(self):
        self.proposal['co_applicants'] = 'Collaborator, Department; Lead, Institute'
        corpus = {'Lead': entry(), 'Collaborator': entry()}
        assignment, profile, _ = self.build(corpus)
        self.assertEqual(assignment['team_member_count'], 2)
        self.assertEqual(assignment['covered_member_count'], 2)
        self.assertEqual(len(profile['publications']), 1)
        self.assertEqual(len(profile['publications'][0]['member_keys']), 2)
        self.assertTrue(assignment['identity_collision_flag'])

    def test_repeated_evidence_has_same_fingerprint_but_distinct_slots(self):
        a, _, _ = self.build({'Lead': entry()})
        self.proposal['_id'] = 'p2'
        b, _, _ = self.build({'Lead': entry()})
        self.assertNotEqual(a['persona_id'], b['persona_id'])
        self.assertEqual(a['evidence_fingerprint'], b['evidence_fingerprint'])

    def test_outputs_conserve_proposals_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); sources = root / 'sources'; sources.mkdir()
            corpus = root / 'corpus.json'; corpus.write_text(json.dumps({'Lead': entry()}))
            missing = dict(self.proposal, _id='p2', applicant_name='Absent')
            (sources / 'call.json').write_text(json.dumps({'call': self.call, 'proposals': [self.proposal, missing]}))
            result = module.prepare(corpus, sources, root / 'output')
            self.assertEqual(result['proposals'], 2)
            self.assertEqual(result['persona_missing'], 1)
            profiles = json.loads((root / 'output/calls/c/persona_profiles.draft.json').read_text())
            self.assertEqual(len(profiles), 2)
            self.assertEqual(result['runtime_ready'], 0)
            with self.assertRaises(FileExistsError): module.prepare(corpus, sources, root / 'output')


if __name__ == '__main__':
    unittest.main()
