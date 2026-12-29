"""CLI integration exercises real frozen schedules, never a live provider."""
import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from NOVO import cli
from NOVO.artifacts import atomic_json
from NOVO.prompt_templates import PromptManager
from test_generation import fixture, output


class CLITests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        (self.root/'src/NOVO').mkdir(parents=True)
        self.config,self.bundle=fixture()
        # Storage freezes one call per run; the generic planners still support
        # inventory-wide dry runs. Keep the larger fixture call for CLI tests.
        self.bundle['calls']=[c for c in self.bundle['calls'] if c['call_id']=='b']
        self.bundle['proposals']=[p for p in self.bundle['proposals'] if p['call_id']=='b']
        self.source=self.root/'bundle.json';atomic_json(self.source,self.bundle)
        self.config.update(schema_version='novo_run_v1',phase='development',project_root=str(self.root),
                           source_manifest=str(self.source),eligibility_policy='checked-fixture',
                           call_packet_manifest='embedded',prompt_root=str(PromptManager().root),
                           runtime={'max_attempts_per_job':2,'per_attempt_timeout_seconds':1,
                                    'budget_policy':{'max_jobs':2,'max_submissions':2,'token_budget':1000000,'timeout_seconds':10}},
                           provider_readiness={m:{'context_window_tokens':1000000,'max_serialized_proposal_bytes':10000,
                                                  'account_access_verified':True} for m in self.config['models']})
        self.patcher=patch('NOVO.cli.find_project_root',return_value=self.root);self.patcher.start();self.addCleanup(self.patcher.stop)
        self.args=SimpleNamespace(live=True,max_jobs=2,max_submissions=2,token_budget=1000000,timeout_seconds=10)

    def freeze(self):
        result=cli.plan(self.config,str(self.source),dry_run=False)
        self.store=cli.open_run(result['run_id']);self.addCleanup(self.store.close)
        return self.store

    def test_real_schedule_freeze_preflight_and_missing_status(self):
        dry=cli.plan(self.config,str(self.source));self.assertGreater(dry['scheduled_jobs'],50)
        with self.assertRaises(ValueError):cli.open_run('missing')
        self.assertFalse((self.root/'data/NOVO-data/generated/missing').exists())
        store=self.freeze();report=cli.preflight(store)
        self.assertTrue(report['valid'],report);self.assertTrue(report['context_capacity_verified'])
        self.assertGreater(report['history_resolved_at_dispatch'],0)
        job=store.jobs()[0];changed=copy.deepcopy(job);changed['request']['prompt']='modified'
        with store.connection:
            store.connection.execute('UPDATE jobs SET spec_json=? WHERE job_id=?',(json.dumps(changed),job['job_id']))
        self.assertFalse(cli.preflight(store)['valid'])

    def test_mutated_input_or_prompt_manifest_rejected(self):
        store=self.freeze();self.source.write_text('{}')
        self.assertIn('Prepared input changed',str(cli.preflight(store)['errors']))
        with patch('NOVO.cli._prompt_hashes',return_value={}):
            self.assertIn('Prompt files differ',str(cli.preflight(store)['errors']))

    def test_budget_types_and_account_readiness_fail_before_adapter(self):
        store=self.freeze()
        for value in (0,-1,True,'2',float('nan'),1.5):
            args=copy.copy(self.args);args.max_jobs=value
            with self.assertRaises(ValueError):cli.execution_bounds(store,args)
        args=copy.copy(self.args);args.max_jobs=3
        with self.assertRaises(ValueError):cli.execution_bounds(store,args)
        for info in store.manifest['config']['provider_readiness'].values():info['account_access_verified']=False
        with self.assertRaises(ValueError):cli.execution_bounds(store,self.args)
        self.assertEqual(cli.execution_bounds(store,self.args,pilot=True)['max_jobs'],2)

    def test_bounded_live_preflight_only_development_with_mock_adapter(self):
        for info in self.config['provider_readiness'].values():info['account_access_verified']=False
        store=self.freeze();seen=[]
        def generate(request):
            seen.append(request)
            return {'raw_response':json.dumps(output()),'returned_model':request['model'],'finish_reason':'completed',
                    'request_id':'mock','usage':{'input_tokens':20,'output_tokens':20}}
        with patch('NOVO.ai_models_interface.AIModelsInterface',return_value=SimpleNamespace(generate=generate)):
            result=cli.execute(store,self.args,pilot=True)
        self.assertTrue(result['pilot']);self.assertEqual(len(seen),2)
        self.assertTrue((store.run_dir/'pilot_report.json').is_file())
        self.assertEqual(store.status()['counts']['succeeded'],2)
        store.manifest['config']['phase']='confirmation'
        with self.assertRaisesRegex(ValueError,'development-only'):cli.execution_bounds(store,self.args,pilot=True)

    def test_full_chain_infeasible_before_any_dispatch(self):
        for info in self.config['provider_readiness'].values():info['context_window_tokens']=10000
        store=self.freeze()
        report=cli.preflight(store,require_context=True)
        self.assertFalse(report['valid']);self.assertIn('full-chain',str(report['errors']))
        with patch('NOVO.ai_models_interface.AIModelsInterface') as adapter:
            with self.assertRaises(ValueError):cli.execute(store,self.args,pilot=True)
        adapter.assert_not_called();self.assertEqual(store.status()['attempts'],0)

    def test_batch_generation_excluded_after_pilot_selection(self):
        self.config['generation_execution']={'gemini-4-carbon':{'mode':'google_batch','conditions':['G-independent','R-independent','R-focus-diverse']}}
        self.config['pilot_dispatch']={'proposal_slot_cap':2,'review_target_ids':[]}
        store=self.freeze()
        with patch('NOVO.runner.Runner') as runner, patch('NOVO.ai_models_interface.AIModelsInterface'):
            runner.return_value.run.return_value={}
            cli.execute(store,self.args,pilot=True)
        ids=runner.return_value.run.call_args.kwargs['job_ids']
        selected=[store.get_job(jid) for jid in ids]
        self.assertFalse(any(j['model']=='gemini-4-carbon' and j['condition']=='G-independent' for j in selected))
        self.assertTrue(any(j['model']=='gemini-4-carbon' and j['condition']=='G-sequential-different' for j in selected))

    def test_start_is_detached_and_validated_synchronously(self):
        store=self.freeze()
        with patch('NOVO.cli.subprocess.Popen',return_value=SimpleNamespace(pid=123)) as launch:
            result=cli.launch(self.config['run_id'],self.args)
        kwargs=launch.call_args.kwargs
        self.assertTrue(kwargs['start_new_session']);self.assertEqual(kwargs['stdin'],cli.subprocess.DEVNULL)
        self.assertTrue(result['survives_notebook_close'])
        args=copy.copy(self.args);args.token_budget=-1
        with patch('NOVO.cli.subprocess.Popen') as launch:
            with self.assertRaises(ValueError):cli.launch(self.config['run_id'],args)
        launch.assert_not_called()

    def test_measurement_freezes_same_durable_runtime(self):
        self.config['measurement_models']={'extract-components':self.config['models'][0]}
        path=self.root/'records.json';atomic_json(path,[{'record_id':'r1','call_id':'a','sections':[{'section_id':'s','text':'Science.'}]}])
        result=cli.measure(self.config,'extract-components',path,dry_run=False)
        store=cli.open_run(result['run_id']);self.addCleanup(store.close)
        self.assertEqual(store.jobs()[0]['task'],'component_extraction')
        self.assertTrue(cli.preflight(store)['valid'])
        self.assertEqual(store.manifest['measurement_stage'],'extract-components')

    def test_preflight_modes_and_measure_parser(self):
        args=cli.parser().parse_args(['preflight','--run','test','--live','--max-jobs','1'])
        self.assertTrue(args.live);self.assertFalse(args.offline)
        args=cli.parser().parse_args(['measure','--config','x','--stage','rephrase','--input','x','--dry-run'])
        self.assertTrue(args.dry_run)


if __name__=='__main__':unittest.main()
