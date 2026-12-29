"""Run frozen P05, then source-linked P10 through provider Batch only."""
import argparse,json,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from NCEMS.cli import main as cli
from NCEMS.paths import version_path
from NCEMS.runtime import open_run
from NCEMS.batch import submit,poll
from NCEMS.exports import export_run
from NOVO.artifacts import read_json,atomic_json
from run_generation import load_credentials

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);p.add_argument('--measurement-config',required=True);p.add_argument('--live',action='store_true');p.add_argument('--stages',nargs='+',choices=('P05','P10'),default=['P05','P10']);a=p.parse_args()
 if not a.live:p.error('--live required')
 load_credentials();directory=version_path(ROOT/'data/NCEMS-data/generated',a.run)
 for stage in a.stages:
  registry=directory/'measurements/registry.json'
  reuse_p05=stage=='P05' and registry.exists() and 'P05' in read_json(registry)
  if not reuse_p05 and cli(['measure','--run',a.run,'--stage',stage,'--measurement-config',a.measurement_config,'--freeze']):raise RuntimeError('Measurement freeze failed')
  entry=read_json(directory/'measurements/registry.json')[stage]
  store=open_run(directory/entry['relative_path'])
  try:
   while True:
    status=store.status()
    if status['counts'].get('needs_reconciliation'):raise RuntimeError('Uncertain measurement outcome; reconcile without blind retry')
    poll(store,provider='google',live=True)
    unfinished=any(not (f.parent/'completed.json').exists() for f in (store.run_dir/'batches').glob('*/reservation_intent.json'))
    if not unfinished and store.jobs('ready'):
     receipt=submit(store,'google',max_jobs=store.manifest['config']['runtime']['budget_policy']['max_jobs'],live=True)
     print(json.dumps({'stage':stage,'submitted':receipt}),flush=True)
    export_run(store);status=store.status()
    report={'stage':stage,'counts':status['counts'],'usage':status['usage'],'subrun':str(store.run_dir),'complete':status['complete'],'all_jobs_resolved':status['all_jobs_resolved']}
    atomic_json(directory/'measurement_progress.json',report,overwrite=True)
    print(json.dumps(report),flush=True)
    if status['all_jobs_resolved']:break
    time.sleep(30)
  finally:store.close()
if __name__=='__main__':main()
