import copy
import json
from types import SimpleNamespace
import unittest
from NOVO import proposal_generation as proposals, review_generation as reviews
from NOVO.ai_models_interface import (MODEL_REGISTRY,AIModelsInterface,ModelConfigurationError,
    ResponseValidationError,validate_response,validate_settings,validate_request)
from NOVO.prompt_templates import PromptManager,PromptError
from test_inputs import packet


def fixture():
    from NOVO.novo_contracts import MODELS
    models=list(MODELS)
    config={'run_id':'offline-fixture','study':'NOVO','models':models,'replicate_count':1,
            'provider_settings':{m:{'max_output_tokens':1024} for m in models},
            'proposal_conditions':list(proposals.CONDITIONS),'review_conditions':list(reviews.CONDITIONS),
            'review_format_policy':'One complete scientific assessment.','persona_profiles':{},'persona_assignments':[],
            'review_focus_catalog':{},'review_focus_assignments':[]}
    calls=[]; targets=[]
    for call_id,size in [('a',2),('b',3)]:
        checked=packet(call_id)
        calls.append({'call_id':call_id,'N_c':size,'generation_eligible':True,'call_deadline':'2021-01-01',
                      'call_packet':checked,'outcome':'SECRET'})
        config['review_focus_catalog'][call_id]={'checked':True,'focuses':{'novelty':'Novelty of the science.','feasibility':'Feasibility of the science.'}}
        for slot in range(1,size+1):
            uid=call_id+str(slot)
            config['persona_profiles'][uid]={'persona_id':uid,'checked':True,'knowledge_cutoff':'2020-01-01',
                'domains':['domain '+uid],'publications':[{'source_id':'pub:'+uid,'date':'2019-01-01','title':'Earlier science','supported_expertise':['science']}],
                'submitted_title':'SECRET','identity':'SECRET'}
            config['persona_assignments'].append({'call_id':call_id,'task':'proposal','slot_id':slot,'persona_id':uid})
            target='novo:proposal:'+uid; review_size=1+(slot%2)
            targets.append({'call_id':call_id,'proposal_uid':target,'review_text_eligible':True,'R_ci':review_size,
                'dossier':{'proposal_uid':target,'sections':[{'section_id':'science','text':'Scientific source.'}], 'funding':'SECRET'},'human_review':'SECRET'})
            for rslot in range(1,review_size+1):
                config['persona_assignments'].append({'call_id':call_id,'task':'review','proposal_uid':target,'slot_id':rslot,'persona_id':call_id+str(rslot)})
                config['review_focus_assignments'].append({'call_id':call_id,'proposal_uid':target,'slot_id':rslot,'focus_id':['novelty','feasibility'][rslot-1]})
    return config,{'calls':calls,'proposals':targets}


def output(text='A technically complete but potentially weak idea.'):
    return {'title':'Test science','sections':[{'section_id':'science','heading':'Science','text':text}],
            'completion_flags':[],'resource_assumptions':[],'cited_source_ids':[]}


class GenerationTests(unittest.TestCase):
    def test_six_native_conditions_and_stable_identity(self):
        config,bundle=fixture()
        p=proposals.planning_report(config,bundle);r=reviews.planning_report(config,bundle)
        self.assertEqual(p['blocked'],[]);self.assertEqual(r['blocked'],[])
        self.assertEqual(len(p['jobs']),5*3*3)
        self.assertEqual(len(r['jobs']),sum(t['R_ci'] for t in bundle['proposals'])*3*3)
        self.assertEqual(p,proposals.planning_report(config,bundle))
        all_jobs=p['jobs']+r['jobs'];self.assertEqual(len({j['job_id'] for j in all_jobs}),len(all_jobs))
        self.assertFalse(any('SECRET' in j['request']['prompt'] for j in all_jobs))
        # Same assignments and rendered prompts across exact models.
        rows=[j for j in p['jobs'] if j['condition']=='G-persona' and j['call_id']=='a' and j['slot_index']==1]
        self.assertEqual(len({j['request']['prompt'] for j in rows}),1)
        self.assertTrue(all(j['request']['settings']==config['provider_settings'][j['model']] for j in all_jobs))

    def test_full_ordered_history_and_missing_predecessor(self):
        config,bundle=fixture(); chain=[j for j in proposals.plan_jobs(config,bundle) if j['condition']=='G-sequential-different' and j['call_id']=='b' and j['model']=='gpt-6.2-astra']
        self.assertEqual(chain[0]['request']['prompt_id'],'P01')
        self.assertEqual(chain[2]['dependencies'],[j['job_id'] for j in chain[:2]])
        with self.assertRaises(proposals.PlanningError):proposals.build_request(chain[2],{})
        with self.assertRaises(ModelConfigurationError):validate_request(chain[2]['request'])
        selected={chain[0]['job_id']:output('FIRST '*500),chain[1]['job_id']:output('SECOND '*500)}
        request=proposals.build_request(chain[2],selected)
        self.assertIn('FIRST '*499,request['prompt']);self.assertIn('SECOND '*499,request['prompt'])
        self.assertLess(request['prompt'].index('FIRST'),request['prompt'].index('SECOND'))
        self.assertEqual(len(request['history_hashes']),2);self.assertTrue(validate_request(request)['valid'])
        self.assertNotIn('FIRST',chain[2]['request']['prompt'])
        self.assertNotIn('FIRST',proposals.build_request(chain[0],selected)['prompt'])

    def test_fail_closed_missing_materials(self):
        config,bundle=fixture();config['persona_assignments']=[]
        report=proposals.planning_report(config,bundle)
        self.assertEqual(len(report['blocked']),2)
        self.assertFalse(any(j['condition']=='G-persona' for j in report['jobs']))
        bundle['calls'][0]['call_packet']['checked']=False
        report=proposals.planning_report(config,bundle)
        self.assertFalse(any(j['call_id']=='a' for j in report['jobs']))
        config['replicate_count']=None
        self.assertEqual(proposals.plan_jobs(config,bundle),[])

    def test_template_variants_and_retirement(self):
        manager=PromptManager()
        for retired in ['P04','P11','P14']:
            with self.assertRaises(PromptError):manager.render(retired,{})
        with self.assertRaises(PromptError):manager.render('P01',{})
        config,bundle=fixture();job=proposals.plan_jobs(config,bundle)[0]
        self.assertIn('Return only JSON:',job['request']['prompt'])
        self.assertTrue(job['request']['template_hash']);self.assertTrue(job['request']['references'])

    def test_technical_validation_retains_weak_duplicates(self):
        config,bundle=fixture();request=proposals.plan_jobs(config,bundle)[0]['request']
        response={'raw_response':json.dumps(output()),'finish_reason':'completed','returned_model':request['model']}
        self.assertEqual(validate_response(request,response),validate_response(request,response))
        for mutation in [{'finish_reason':'max_tokens'},{'returned_model':'alias'},{'raw_response':'{broken'}]:
            with self.assertRaises(ResponseValidationError):validate_response(request,{**response,**mutation})
        review=reviews.plan_jobs(config,bundle)[0]['request']
        valid={'assessment_text':'Evidence unavailable for this criterion.','criterion_scores':[{'criterion_id':'validity','score':None,'rationale':'Missing evidence.'}],
               'overall_score':None,'score_unavailable_reason':'Unscorable dossier.','dossier_limitations':['Missing evidence.']}
        self.assertIsNone(validate_response(review,{'raw_response':json.dumps(valid)})['overall_score'])
        valid['overall_score']=999
        with self.assertRaises(ResponseValidationError):validate_response(review,{'raw_response':json.dumps(valid)})

    def test_exact_models_offline_boundary_and_adapter_kwargs(self):
        with self.assertRaises(ModelConfigurationError):validate_settings('gpt-latest',{'max_output_tokens':100})
        with self.assertRaises(ModelConfigurationError):validate_settings('gemini-4-carbon',{'max_output_tokens':100,'temperature':2})
        config,bundle=fixture();jobs=proposals.plan_jobs(config,bundle)
        with self.assertRaises(ModelConfigurationError):AIModelsInterface().generate(jobs[0]['request'])
        for model,provider in [('gpt-6.2-astra','openai'),('gemini-4-carbon','google'),('claude-fable-5-2','anthropic')]:
            captured=[]
            def create(**kwargs):
                captured.append(kwargs)
                return {'model':model,'id':'offline','status':'completed','output_text':json.dumps(output()),
                        'content':[{'type':'text','text':json.dumps(output())}],'stop_reason':'end_turn','usage':{'input_tokens':10,'output_tokens':10}}
            client=SimpleNamespace(responses=SimpleNamespace(create=create),interactions=SimpleNamespace(create=create),messages=SimpleNamespace(create=create))
            job=next(j for j in jobs if j['model']==model)
            response=AIModelsInterface(live=True,clients={provider:client}).generate(job['request'])
            self.assertEqual(captured[0]['model'],model);self.assertEqual(response['returned_model'],model)
            self.assertEqual(validate_response(job['request'],response)['title'],'Test science')
            self.assertNotIn('temperature',captured[0])


if __name__=='__main__':unittest.main()
