import json
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from contextlib import nullcontext
from NOVO.measurement_jobs import planning_report
from NOVO.ai_models_interface import validate_response,validate_request,ResponseValidationError,ProviderError
from NOVO.proposal_generation import plan_jobs,build_request
from NOVO.job_store import JobStore
from NOVO.runner import Runner
from NOVO.embedding_encoder import PinnedEncoder
from test_generation import fixture,output


def components():
    return {'aims':[{'aim_id':'a'}],'components':{name:{'status':'present' if name=='research_question' else 'not_stated',
        'items':[{'item_id':'q1','scientific_text':'Research question.','aim_ids':['a'],'knowledge_status':'proposed_work',
                  'evidence':[{'section_id':'s','quote':'Research question.'}]}] if name=='research_question' else []}
        for name in ['research_question','hypothesis','methods','datasets','contribution']},'links':[],'unresolved':[]}


class MeasurementJobsTests(unittest.TestCase):
    def test_retired_p06_cannot_be_planned_rendered_or_dispatched(self):
        from NOVO.prompt_templates import PromptManager, PromptError
        from NOVO.proposal_generation import PlanningError
        from NOVO.measurement_jobs import STAGES
        from NOVO.novo_contracts import ACTIVE_PROMPTS
        self.assertNotIn('P06', ACTIVE_PROMPTS)
        self.assertNotIn('audit-components', STAGES)
        cfg,bundle=fixture()
        with self.assertRaisesRegex(PlanningError,'retired'):
            planning_report(cfg,'audit-components',[])
        for version in ('v1','v2'):
            with self.assertRaisesRegex(PromptError,'retired'):
                PromptManager(Path(__file__).resolve().parents[2]/'prompts/novo'/version).render('P06',{})
        job=plan_jobs(cfg,bundle)[0]
        job['task']=job['request']['task']='component_audit'
        with self.assertRaisesRegex(ValueError,'retired'):
            validate_request(job['request'])
        with tempfile.TemporaryDirectory() as tmp:
            store=JobStore(Path(tmp)/'old-audit',{'run_id':'test'})
            self.addCleanup(store.close);store.add_jobs([job]);calls=[]
            result=Runner(store,lambda request:calls.append(request),poll_seconds=.001).run()
            self.assertEqual(calls,[])
            self.assertEqual(result['new_submissions'],0)
            self.assertEqual(store.get_job(job['job_id'])['status'],'blocked_input')

    def test_extraction_sources_and_rephrase_validation_boundary(self):
        cfg,_=fixture();cfg['measurement_models']={stage:'gpt-6.2-astra' for stage in ['extract-components','rephrase']}
        row={'record_id':'human-or-ai-hidden','sections':[{'section_id':'s','text':'Research question.'}],'origin':'SECRET'}
        report=planning_report(cfg,'extract-components',[row]);self.assertEqual(report['blocked'],[])
        request=report['jobs'][0]['request'];self.assertNotIn('SECRET',request['prompt']);self.assertTrue(validate_request(request)['valid'])
        parsed=validate_response(request,{'raw_response':json.dumps(components())})
        self.assertEqual(parsed['verification']['scientific_validation'],'awaiting_external_validation')
        row['component_record']=parsed;row['requested_output']='whole'
        self.assertTrue(planning_report(cfg,'rephrase',[row])['blocked'])
        row['component_record']['verification']['scientific_validation']='validated'
        request=planning_report(cfg,'rephrase',[row])['jobs'][0]['request']
        valid={'items':[{'source_item_ids':['q1'],'neutral_text':'Research question.'}],'whole_scientific_text':'Research question.','unresolved':[]}
        result=validate_response(request,{'raw_response':json.dumps(valid)})
        self.assertFalse(result['verification']['coverage_validated'])
        valid['items']=[]
        with self.assertRaises(ResponseValidationError):validate_response(request,{'raw_response':json.dumps(valid)})

    def test_false_quotes_are_technical_failures(self):
        cfg,_=fixture();cfg['measurement_models']={'extract-components':'gpt-6.2-astra'}
        row={'record_id':'x','sections':[{'section_id':'s','text':'Research question.'}]}
        request=planning_report(cfg,'extract-components',[row])['jobs'][0]['request']
        content=components();content['components']['research_question']['items'][0]['evidence'][0]['quote']='Invented quote.'
        with self.assertRaises(ResponseValidationError):validate_response(request,{'raw_response':json.dumps(content)})

    def test_pinned_encoder_import_is_offline(self):
        with self.assertRaises(ValueError):PinnedEncoder('x',encoder_revision='main',tokenizer_revision='main')
        encoder=PinnedEncoder('x',encoder_revision='a'*40,tokenizer_revision='b'*40)
        self.assertIsNone(encoder._model);self.assertTrue(encoder.local_files_only)


    def test_encoder_preserves_source_special_token_ids(self):
        encoder=PinnedEncoder('x',encoder_revision='a'*40,tokenizer_revision='b'*40)
        encoder._tokenizer=SimpleNamespace(build_inputs_with_special_tokens=lambda ids:[101]+list(ids)+[102],model_input_names=['input_ids','attention_mask'])
        class Model:
            config=SimpleNamespace(max_position_embeddings=512)
            def __call__(self,**kwargs):
                vectors=[[float(i),1.] for i in kwargs['input_ids'][0]]
                return SimpleNamespace(last_hidden_state=[SimpleNamespace(cpu=lambda:SimpleNamespace(tolist=lambda:vectors))])
        encoder._model=Model()
        torch=SimpleNamespace(tensor=lambda value,**kwargs:value,ones=lambda shape,**kwargs:[[1]*shape[1]],long='long',inference_mode=nullcontext)
        with patch.dict('sys.modules',{'torch':torch}):
            # IDs 101/102 are source tokens here, besides the separately added specials.
            self.assertEqual(encoder.encode_chunk([101,5,102]),[[101.,1.],[5.,1.],[102.,1.]])
            encoder._model.config.max_position_embeddings=4
            with self.assertRaises(ValueError):encoder.encode_chunk([101,5,102])

    def test_runner_schema_retry_and_uncertain_hold(self):
        config,bundle=fixture();job=plan_jobs(config,bundle)[0]
        with tempfile.TemporaryDirectory() as tmp:
            store=JobStore(Path(tmp)/'retry',{'run_id':'test'})
            self.addCleanup(store.close);store.add_jobs([job]);calls=[]
            def adapter(request):
                calls.append(request)
                return {'raw_response':json.dumps({} if len(calls)==1 else output()),'returned_model':request['model'],'finish_reason':'completed'}
            result=Runner(store,adapter,request_builder=build_request,validator=validate_response,retry_delays=(0,),poll_seconds=.001).run()
            self.assertTrue(result['complete']);self.assertEqual(len(calls),2)
            other=JobStore(Path(tmp)/'uncertain',{'run_id':'test'});self.addCleanup(other.close);other.add_jobs([job])
            def uncertain(request):raise ProviderError('Transport uncertainty',uncertain=True)
            result=Runner(other,uncertain,validator=validate_response,retry_delays=(0,),poll_seconds=.001).run()
            self.assertEqual(result['new_submissions'],1)
            self.assertEqual(other.get_job(job['job_id'])['status'],'needs_reconciliation')


if __name__=='__main__':unittest.main()
