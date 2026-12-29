"""Available-slot persona dispatch, source isolation and P05 dependencies."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from test_inputs import packet
from NOVO.ai_models_interface import validate_response
from NOVO.measurement_jobs import planning_report
from NOVO.proposal_memory import POLICY

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('persona_batches', ROOT / 'scripts/novo/run_persona_batches.py')
module = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(module)


def fixture():
    cfg = {'study': 'NOVO', 'run_id': 'offline-persona', 'replicate_count': 1,
           'prompt_root': str(ROOT / 'prompts/novo/v10_measurement_parts'),
           'provider_settings': {'gemini-4-carbon': {'max_output_tokens': 32768, 'thinking_level': 'medium'}},
           'proposal_memory_policy': POLICY}
    call = {'call_id': 'c', 'N_c': 2, 'deadline': '2020-07-01', 'call_packet': packet('c')}
    assignments = [dict(call_id='c', slot_index=i, persona_id='p'+str(i), proposal_uid='novo:proposal:'+str(i),
                        persona_missing=i == 1, usable_paper_count=0 if i == 1 else 1,
                        coverage_status='missing' if i == 1 else 'partial_team_evidence',
                        identity_collision_flag=True, evidence_fingerprint='same-observed-evidence') for i in (1, 2)]
    profile = {'schema_version': 'novo_persona_evidence_draft_v1', 'persona_id': 'p2', 'checked': False,
               'knowledge_cutoff': '2019-12-31', 'applicant_name': 'SECRET_NAME', 'proposal_title': 'SECRET_TITLE',
               'members': [{'member_key': 'member_1', 'role': 'lead', 'usable_paper_count': 1},
                           {'member_key': 'member_2', 'role': 'co_applicant', 'usable_paper_count': 0}],
               'publications': [{'source_id': 'openalex:W1', 'publication_year': 2019, 'date_precision': 'year',
                                 'title': 'Published science', 'abstract': 'Observed molecular binding.',
                                 'member_keys': ['member_1'], 'cited_by_count': 'SECRET_CITATIONS'}]}
    return cfg, call, assignments, {'p2': profile}


class PersonaBatchTests(unittest.TestCase):
    def test_available_original_slot_partial_team_and_source_isolation(self):
        cfg, call, assignments, profiles = fixture()
        jobs = module.generation_jobs(cfg, call, assignments, profiles)
        self.assertEqual(len(jobs), 1)
        job = jobs[0]
        self.assertEqual(job['slot_index'], 2)
        self.assertEqual((job['native_size'], job['scheduled_set_size']), (2, 1))
        self.assertEqual(job['dependencies'], [])
        self.assertEqual(job['request']['prompt_id'], 'P02')
        self.assertTrue(job['identity_collision_flag'])
        self.assertNotIn('SECRET', job['request']['prompt'])
        self.assertNotIn('novo:proposal:', job['request']['prompt'])
        self.assertIn('Observed molecular binding.', job['request']['prompt'])
        self.assertEqual(module.generation_jobs(cfg, call, assignments, profiles), jobs)

    def test_registered_persona_citation_passes_response_validation(self):
        cfg, call, assignments, profiles = fixture()
        request = module.generation_jobs(cfg, call, assignments, profiles)[0]['request']
        request = copy.deepcopy(request); request.pop('memory_policy')
        output = {'title': 'New science', 'sections': [{**s, 'text': 'A complete scientific proposal.'} for s in call['call_packet']['required_sections']],
                  'completion_flags': [], 'resource_assumptions': [], 'cited_source_ids': ['openalex:W1']}
        self.assertEqual(validate_response(request, {'raw_response': json.dumps(output)})['cited_source_ids'], ['openalex:W1'])
        output['cited_source_ids'] = ['openalex:UNSUPPLIED']
        with self.assertRaises(ValueError): validate_response(request, {'raw_response': json.dumps(output)})

    def test_same_year_and_empty_abstract_cannot_enter_request(self):
        cfg, call, assignments, profiles = fixture()
        profiles['p2']['publications'][0]['publication_year'] = 2020
        with self.assertRaises(ValueError): module.generation_jobs(cfg, call, assignments, profiles)
        profiles['p2']['publications'][0]['publication_year'] = 2019
        profiles['p2']['publications'][0]['abstract'] = ''
        with self.assertRaises(ValueError): module.generation_jobs(cfg, call, assignments, profiles)

    def test_p05_uses_generated_sections_without_persona_or_human_linkage(self):
        cfg, _, _, _ = fixture()
        cfg.update(measurement_models={'extract-components': 'gemini-3.8-flash'},
                   measurement_provider_settings={'gemini-3.8-flash': {'max_output_tokens': 32768, 'thinking_level': 'medium'}})
        records = [{'record_id': 'generated-job', 'call_id': 'c', 'sections': [{'section_id': 'science', 'text': 'Generated scientific proposal.'}],
                    'persona_id': 'SECRET_PERSONA', 'matched_human_proposal_uid': 'SECRET_HUMAN', 'origin': 'ai'}]
        report = planning_report(cfg, 'extract-components', records)
        self.assertFalse(report['blocked'])
        request = report['jobs'][0]['request']
        self.assertEqual(request['model'], 'gemini-3.8-flash')
        self.assertEqual(request['prompt_id'], 'P05')
        self.assertNotIn('SECRET', request['prompt'])
        self.assertIn('Generated scientific proposal.', request['prompt'])

    def test_measurement_waits_for_terminal_generation(self):
        class PendingStore:
            def jobs(self): return [{'status': 'running'}]
            def close(self): pass
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(module, 'open_run', return_value=PendingStore()):
                with self.assertRaisesRegex(ValueError, 'not terminal'):
                    module.prepare_p05({'source_folder': folder, 'generation_run': 'synthetic'})


if __name__ == '__main__': unittest.main()
