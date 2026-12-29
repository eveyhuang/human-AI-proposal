import json
import multiprocessing
from pathlib import Path
import tempfile
import threading
import time
import unittest

from NOVO.artifacts import atomic_json, job_directory
from NOVO.job_store import JobStore, IntegrityError, RunLockedError
from NOVO.runner import Runner, TechnicalResponseError
from NOVO.scheduler import RateWindow


MODEL = 'gpt-6.2-astra'


def job(name, parents=(), **kwargs):
    return {'job_id': name, 'task': 'proposal', 'call_id': 'call1',
            'condition': 'G-independent', 'model': MODEL, 'target_id': None,
            'slot_index': 1, 'replicate_id': 'r1', 'dependencies': list(parents),
            'request': {'model': MODEL, 'prompt': name, 'reservation_tokens': 20}, **kwargs}


def response(request):
    return {'raw_response': json.dumps({'title': request['prompt']}), 'returned_model': MODEL,
            'usage': {'input_tokens': 5, 'output_tokens': 3}, 'finish_reason': 'stop'}


class SimulatedCrash(BaseException):
    pass


def lock_child(path, queue):
    store = JobStore(path)
    try:
        with store.coordinator_lock():
            queue.put('acquired')
    except RunLockedError:
        queue.put('locked')
    finally:
        store.close()


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / 'run'
        self.store = JobStore(self.root, {'run_id': 'run', 'config_hash': 'frozen'})

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def runner(self, adapter=response, **kwargs):
        return Runner(self.store, adapter, retry_delays=(0, 0), poll_seconds=.001, **kwargs)

    def test_completed_resume_and_export_are_noops(self):
        self.store.add_jobs([job('j1'), job('j2')])
        first = self.runner().run(max_jobs=2, token_budget=100)
        self.assertTrue(first['complete'])
        self.assertEqual(first['charged_or_reserved_tokens'], 16)
        self.assertEqual(first['panel_summary']['completed_panels'],1)
        again = self.runner(lambda r: self.fail('completed request re-sent')).run()
        self.assertEqual(again['new_submissions'], 0)
        exported = self.store.export()
        self.assertEqual(len(json.loads(Path(exported['jobs']).read_text())), 2)
        self.assertEqual(self.store.selected_outputs([]), {})

    def test_schedule_manifest_identity_and_cycle(self):
        self.store.add_jobs([job('j1')])
        with self.assertRaises(IntegrityError):
            self.store.add_jobs([job('j1', slot_index=2)])
        with self.assertRaises(IntegrityError):
            JobStore(self.root, {'run_id': 'different'})
        with self.assertRaises(ValueError):
            self.store.add_jobs([job('a', ['b']), job('b', ['a'])])
        self.assertEqual(len(self.store.jobs()), 1)

    def test_complete_ordered_dependency_history(self):
        self.store.add_jobs([job('j1'), job('j2', ['j1']), job('j3', ['j1','j2'])])
        histories = []
        def builder(item, selected):
            histories.append(list(selected))
            return {**item['request'], 'history': selected}
        result = self.runner(request_builder=builder, provider_concurrency={'openai':3}).run()
        self.assertTrue(result['complete'])
        self.assertEqual(histories, [[], ['j1'], ['j1','j2']])
        attempt = self.store.get_attempt(self.store.get_job('j3')['selected_attempt'])
        self.assertEqual(list(json.loads((self.root/attempt['request_path']).read_text())['history']), ['j1','j2'])

    def test_provider_concurrency_is_bounded(self):
        self.store.add_jobs([job(f'j{i}') for i in range(8)])
        lock = threading.Lock()
        active = peak = 0
        def adapter(request):
            nonlocal active,peak
            with lock:
                active+=1; peak=max(peak,active)
            time.sleep(.015)
            with lock: active-=1
            return response(request)
        result = self.runner(adapter, provider_concurrency={'openai':2}).run()
        self.assertTrue(result['complete'])
        self.assertEqual(peak,2)

    def test_per_response_retry_and_no_scientific_reroll(self):
        self.store.add_jobs([job('j1')])
        calls=[]
        def adapter(request):
            calls.append(request)
            if len(calls)==1: return {'raw_response':'bad json','returned_model':MODEL}
            return {'parsed':{'title':'repetitive weak proposal'},'returned_model':MODEL}
        result=self.runner(adapter).run()
        self.assertTrue(result['complete'])
        self.assertEqual(len(calls),2)
        self.assertEqual(self.store.selected_outputs()['j1']['title'],'repetitive weak proposal')

    def test_terminal_ancestor_blocks_descendants(self):
        self.store.add_jobs([job('j1'),job('j2',['j1']),job('j3',['j2'])])
        result=self.runner(lambda r: {'raw_response':'invalid'},max_attempts=1).run()
        self.assertEqual(result['counts'],{'failed_terminal':1,'blocked_dependency':2})
        self.assertEqual(result['new_submissions'],1)

    def test_timeout_is_unknown_and_never_blindly_retried(self):
        self.store.add_jobs([job('j1')])
        def adapter(request): raise TimeoutError('lost after submit')
        first=self.runner(adapter).run(token_budget=40)
        self.assertEqual(first['stop_reason'],'needs_reconciliation')
        self.assertEqual(first['charged_or_reserved_tokens'],20)
        again=self.runner(lambda r:self.fail('ambiguous resubmission')).run()
        self.assertEqual(again['new_submissions'],0)
        with self.assertRaises(ValueError):
            self.store.resolve_uncertain('j1',resolution='allow_resubmit',reason='deliberate')

    def test_crash_before_dispatch_returns_to_ready(self):
        self.store.add_jobs([job('j1')])
        def crash(point,job,attempt):
            if point=='after_claim': raise SimulatedCrash()
        with self.assertRaises(SimulatedCrash): self.runner(failure_hook=crash).run(token_budget=50)
        recovered=self.store.reconcile()
        self.assertEqual(recovered['prepared_reset'],['j1'])
        self.assertEqual(self.store.status()['charged_or_reserved_tokens'],0)
        self.assertTrue(self.runner().run()['complete'])

    def test_crash_after_dispatch_requires_reconciliation(self):
        self.store.add_jobs([job('j1')])
        def crash(point,job,attempt):
            if point=='after_dispatch': raise SimulatedCrash()
        with self.assertRaises(SimulatedCrash): self.runner(failure_hook=crash).run()
        result=self.store.reconcile()
        self.assertEqual(result['uncertain'],['j1'])
        self.assertFalse(self.store.status()['complete'])

    def test_crash_after_response_recovers_without_another_request(self):
        self.store.add_jobs([job('j1')])
        def crash(point,job,attempt):
            if point=='after_response_saved': raise SimulatedCrash()
        with self.assertRaises(SimulatedCrash): self.runner(failure_hook=crash).run()
        result=self.runner(lambda r:self.fail('raw response was already persisted')).run()
        self.assertTrue(result['complete'])
        self.assertEqual(result['recovery']['recovered'],['j1'])
        self.assertEqual(result['new_submissions'],0)

    def test_crash_after_raw_file_before_database_attach(self):
        self.store.add_jobs([job('j1')])
        attempt=self.store.claim('j1',job('j1')['request'],owner='dead')
        self.store.mark_dispatched(attempt['attempt_id'])
        path=self.store.attempt_path('j1',attempt['attempt_id'])/'response.json'
        atomic_json(path,response(job('j1')['request']))
        self.assertEqual(self.store.reconcile()['recovered'],['j1'])
        self.assertTrue(self.store.status()['complete'])

    def test_crash_after_commit_stays_selected(self):
        self.store.add_jobs([job('j1')])
        def crash(point,job,attempt):
            if point=='after_selected': raise SimulatedCrash()
        with self.assertRaises(SimulatedCrash): self.runner(failure_hook=crash).run()
        self.assertTrue(self.runner(lambda r:self.fail('duplicate')).run()['complete'])

    def test_corrupt_selected_artifact_blocks_resume(self):
        self.store.add_jobs([job('j1')]); self.runner().run()
        attempt=self.store.get_attempt(self.store.get_job('j1')['selected_attempt'])
        (self.root/attempt['parsed_path']).write_text('{}')
        with self.assertRaises(IntegrityError): self.runner().run()

    def test_token_and_submission_caps(self):
        self.store.add_jobs([job('j1'),job('j2'),job('j3')])
        result=self.runner(provider_concurrency={'openai':3}).run(token_budget=25)
        self.assertEqual(result['new_submissions'],1)
        self.assertEqual(result['stop_reason'],'token_budget')
        result=self.runner().run(max_submissions=1)
        self.assertEqual(result['new_submissions'],1)
        self.assertFalse(result['complete'])

    def test_graceful_stop_finishes_inflight_only(self):
        self.store.add_jobs([job('j1'),job('j2')])
        runner=self.runner()
        def adapter(request):
            runner.request_stop()
            return response(request)
        runner.adapter=adapter
        result=runner.run()
        self.assertEqual(result['new_submissions'],1)
        self.assertEqual(result['counts']['succeeded'],1)
        self.assertEqual(result['stop_reason'],'stop_requested')

    def test_run_lock_blocks_second_process(self):
        context=multiprocessing.get_context('spawn')
        queue=context.Queue()
        with self.store.coordinator_lock():
            child=context.Process(target=lock_child,args=(str(self.root),queue))
            child.start(); child.join(5)
            self.assertEqual(child.exitcode,0)
            self.assertEqual(queue.get(timeout=2),'locked')
        queue.close()

    def test_rate_window_bounds(self):
        now=[0.0]
        window=RateWindow({'openai':{'requests':2,'tokens':30,'window_seconds':60}},lambda:now[0])
        self.assertEqual(window.wait_seconds('openai',20),0)
        window.record('openai',20)
        self.assertGreater(window.wait_seconds('openai',20),0)
        now[0]=61
        self.assertEqual(window.wait_seconds('openai',20),0)

if __name__=='__main__': unittest.main()
