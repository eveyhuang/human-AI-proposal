"""Process-level proof that the runner need not belong to an interactive client."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from NOVO.job_store import JobStore


class RuntimeProcessTests(unittest.TestCase):
    def test_worker_survives_launcher_exit_and_finishes_persisted_jobs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            worker = root / 'worker.py'
            run = root / 'run'
            done = root / 'worker.done'
            worker.write_text('''import json,sys,time
from pathlib import Path
from NOVO.job_store import JobStore
from NOVO.runner import Runner
run, done = map(Path,sys.argv[1:])
store=JobStore(run, {'run_id':'detached-test'})
store.add_jobs([{'job_id':f'j{i}','task':'proposal','call_id':'c','condition':'G-independent',
 'model':'gpt-6.2-astra','replicate_id':'r1','slot_index':i,'dependencies':[],
 'request':{'model':'gpt-6.2-astra','prompt':f'p{i}'}} for i in range(3)])
def generate(request):
 time.sleep(.15)
 return {'raw_response':json.dumps({'title':request['prompt']}),'returned_model':request['model']}
result=Runner(store,generate).run()
store.close()
done.write_text(json.dumps(result))
''')
            launcher = """import os,subprocess,sys
p=subprocess.Popen(sys.argv[1:],start_new_session=True,stdin=subprocess.DEVNULL,
 stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
print(p.pid,flush=True)
"""
            env = dict(os.environ)
            source_root = str(Path(__file__).resolve().parents[2] / 'src')
            env['PYTHONPATH'] = source_root + os.pathsep + env.get('PYTHONPATH', '')
            launched = subprocess.run([sys.executable, '-c', launcher, sys.executable,
                                       str(worker), str(run), str(done)],
                                      env=env, capture_output=True, text=True, timeout=5)
            self.assertEqual(launched.returncode, 0, launched.stderr)
            worker_pid = int(launched.stdout.strip())
            deadline = time.monotonic()+10
            try:
                # The launching client is already gone; the worker continues.
                while not done.exists() and time.monotonic()<deadline:
                    time.sleep(.025)
                self.assertTrue(done.exists(), 'Detached worker did not finish')
                result = json.loads(done.read_text())
                self.assertTrue(result['complete'])
                store = JobStore(run)
                try:
                    self.assertEqual(store.status()['counts'], {'succeeded':3})
                    self.assertEqual(len(store.selected_outputs()), 3)
                finally:
                    store.close()
            finally:
                if not done.exists():
                    try: os.kill(worker_pid, 15)
                    except ProcessLookupError: pass


if __name__=='__main__': unittest.main()
