import json
from pathlib import Path
import tempfile
import unittest
from NOVO.generation_json import repair_proposal_json
from NOVO.generation_recovery import recover_proposal
from NOVO.ai_models_interface import validate_response, ResponseValidationError
from NOVO.job_store import JobStore
from NOVO.artifacts import file_digest


def proposal(text='An exact source sentence.'):
    return {'title':'A scientific title', 'sections':[{'section_id':'science','heading':'Science','text':text}],
            'completion_flags':[], 'resource_assumptions':[], 'cited_source_ids':[],
            'memory_summary':{'text':'A source summary.','source_quotes':[{'section_id':'science','quote':'An exact source sentence.'}]}}


class GenerationJSONTests(unittest.TestCase):
    def test_prose_quotes_math_and_newlines_are_preserved(self):
        content='Test "quoted" concept with \\kappa and a literal newline.\nNext sentence.'
        raw=json.dumps(proposal(content)).replace('\\"quoted\\"','"quoted"').replace('\\\\kappa','\\kappa').replace('\\nNext','\nNext')
        result,audit=repair_proposal_json(raw)
        self.assertEqual(result['sections'][0]['text'],content)
        self.assertTrue(audit['protected_text_preserved'])
        self.assertEqual({r['rule'] for r in audit['changes']},{'escape_inner_quote','escape_literal_backslash','escape_control_character'})
        self.assertEqual(repair_proposal_json(json.dumps(result))[0],result)

    def test_container_repairs_keep_all_fields(self):
        expected=proposal();raw=json.dumps(expected)
        variants=[raw.replace('}], "completion_flags"','}, "completion_flags"'),
                  raw.replace('}], "completion_flags"','}]}, "completion_flags"'),
                  raw.replace('}], "completion_flags"','},], "completion_flags"'),
                  '능력'+raw,
                  raw.replace('"}], "completion_flags"','" शकते}], "completion_flags"')]
        for broken in variants:
            with self.subTest(broken=broken[-100:]):
                actual,audit=repair_proposal_json(broken)
                self.assertEqual(actual,expected);self.assertTrue(audit['syntax_repaired'])

    def test_placeholder_preserved_without_becoming_a_section(self):
        raw=json.dumps(proposal()).replace('}], "completion_flags"','}, "placeholder_check_removed": null], "completion_flags"')
        actual,_=repair_proposal_json(raw)
        self.assertIsNone(actual.pop('placeholder_check_removed'))
        self.assertEqual(actual,proposal())

    def test_interrupted_same_title_prefix_is_retained(self):
        complete=json.dumps(proposal())
        prefix='{"title":"A scientific title","sections":[{"text":"Incomplete text '
        actual,audit=repair_proposal_json(prefix+complete)
        self.assertEqual(actual,proposal())
        self.assertEqual(audit['changes'][0]['before'],prefix)
        with self.assertRaises(ValueError):repair_proposal_json(prefix+complete.replace('A scientific title','A different idea'))

    def test_identity_and_remaining_schema_checks_are_not_bypassed(self):
        request={'task':'proposal','model':'gemini-4-carbon'}
        raw=json.dumps(proposal('Test "quoted" word.')).replace('\\"quoted\\"','"quoted"')
        response={'raw_response':raw,'finish_reason':'completed','returned_model':'gemini-4-carbon'}
        actual=validate_response(request,response)
        self.assertTrue(actual['json_repair']['syntax_repaired'])
        for mutation in ({'finish_reason':'max_tokens'},{'returned_model':'other-model'},{'raw_response':'{broken'}):
            with self.assertRaises(ResponseValidationError):validate_response(request,{**response,**mutation})
        broken=json.dumps({**proposal(),'sections':[]}).replace('"completion_flags": []','"completion_flags": [],')
        with self.assertRaises(ResponseValidationError):validate_response(request,{**response,'raw_response':broken})

    def test_recovery_is_idempotent_and_does_not_dispatch_or_change_raw(self):
        with tempfile.TemporaryDirectory() as directory:
            store=JobStore(directory,{'run_id':'recovery-test'})
            try:
                request={'task':'proposal','model':'gemini-4-carbon'}
                store.add_jobs([{'job_id':'j1','task':'proposal','call_id':'1','model':'gemini-4-carbon',
                                 'condition':'G-independent','slot_index':1,'replicate_id':1,'dependencies':[], 'request':request}])
                store.refresh_ready()
                attempt=store.claim('j1',request,owner='test',reserve_tokens=100)
                raw=json.dumps(proposal('Test "quoted" word.')).replace('\\"quoted\\"','"quoted"')
                response={'raw_response':raw,'finish_reason':'completed','returned_model':'gemini-4-carbon', 'usage':{'total_tokens':30}}
                store.record_response(attempt['attempt_id'],response)
                store.fail(attempt['attempt_id'],'ResponseValidationError','Response is not one valid JSON object')
                attempt=store.get_attempt(attempt['attempt_id']);p=Path(directory)/attempt['response_path'];before=file_digest(p)
                with store.coordinator_lock():
                    first=recover_proposal(store,'j1',apply=True)
                    second=recover_proposal(store,'j1',apply=True)
                self.assertEqual(first,second)
                self.assertEqual(store.get_job('j1')['status'],'succeeded')
                self.assertEqual(file_digest(p),before)
                self.assertEqual(store.connection.execute('select count(*) from attempts').fetchone()[0],1)
                self.assertEqual(store.connection.execute('select charged_tokens from budget_reservations').fetchone()[0],30)
                self.assertEqual(store.get_attempt(attempt['attempt_id'])['error_message'],'Response is not one valid JSON object')
                self.assertEqual(store.selected_outputs()['j1']['sections'][0]['text'],'Test "quoted" word.')
                exported=store.export()
                self.assertEqual(len(Path(exported['generation_records']).read_text().splitlines()),1)
            finally:store.close()


if __name__=='__main__':unittest.main()
