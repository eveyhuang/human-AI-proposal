"""Execute and save actual NCEMS notebooks with an explicit observed run.

Provider submission is deliberately absent: generation/measurement receipts
must already exist. This executes real Jupyter kernels, not fixture smoke code.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'src'))


def main():
    import nbformat
    from nbclient import NotebookClient
    from NCEMS.cli import analysis_config, result_path
    from NCEMS.runtime import open_run
    from NOVO.artifacts import atomic_json, file_digest
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',required=True); p.add_argument('--analysis',required=True)
    p.add_argument('--analysis-config',required=True)
    p.add_argument('--config',default='configs/ncems/measurement_20261124.json')
    p.add_argument('--kernel',default='ncems-analysis-20261124')
    p.add_argument('--start',default='00a'); p.add_argument('--stop',default='05')
    args=p.parse_args()
    if os.environ.get('NCEMS_FIXTURE_ROOT'):
        raise ValueError('Real execution cannot use NCEMS_FIXTURE_ROOT')
    run_dir=ROOT/'data/NCEMS-data/generated'/args.run
    store=open_run(run_dir)
    try:
        config=analysis_config(store.manifest['config'],args.run,args.analysis,args.analysis_config)
        generation_status=store.status()
    finally:store.close()
    destination=result_path(config,args.run,args.analysis)
    manifest_path=destination/'notebook_execution.json'
    manifest=json.loads(manifest_path.read_text()) if manifest_path.exists() else {
        'run_id':args.run,'analysis_version':args.analysis,'fixture_only':False,
        'analysis_config_hash':config['analysis_config_hash'],
        'generation_snapshot':generation_status,'notebooks':{}}
    from importlib.metadata import version, PackageNotFoundError
    manifest['python']=sys.version
    manifest['dependencies']={}
    for package in ('torch','transformers','adapters','numpy','scipy','pandas','matplotlib','scikit-learn','nbclient','nbformat','ipykernel'):
        try:manifest['dependencies'][package]=version(package)
        except PackageNotFoundError:manifest['dependencies'][package]='not_installed'
    manifest['source_code_sha256']={str(p.relative_to(ROOT)):file_digest(p) for directory in ('src/NCEMS','src/study_embeddings') for p in sorted((ROOT/directory).glob('*.py'))}
    manifest['input_sha256']={name:file_digest(run_dir/name) for name in ('run_manifest.json','inputs.json','measurements/registry.json','tables/selected_records.json')}
    manifest['recovery_runs']=config.get('analysis',{}).get('recovery_runs',[])
    def save_entry(name,entry,*,starting=False):
        # Distinct notebooks may run concurrently; merge only this worker's entry.
        import fcntl
        with (destination/'notebook_execution.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            latest=json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
            latest.update({k:v for k,v in manifest.items() if k not in ('notebooks','previous_executions')})
            entries=latest.setdefault('notebooks',{})
            if starting and name in entries:
                latest.setdefault('previous_executions',[]).append({'notebook':name,**entries[name]})
            entries[name]=entry
            atomic_json(manifest_path,latest,overwrite=True)
    for path in sorted((ROOT/'notebooks-NCEMS').glob('*.ipynb')):
        prefix=path.name.split('_')[0]
        if not args.start<=prefix<=args.stop:continue
        notebook=nbformat.read(path,as_version=4)
        cells=[c for c in notebook.cells if c.cell_type=='code']
        bootstrap=cells[0].source.split('CONFIG_PATH =')[0]
        cells[0].source=bootstrap+(
            f'CONFIG_PATH = {args.config!r}\nRUN_ID = {args.run!r}\nANALYSIS_VERSION = {args.analysis!r}\n'
            'EXECUTE_LOCAL = True  # Local work only; provider requests are submitted separately.\n'
            'import os\nif not os.environ.get("NCEMS_FIXTURE_ROOT"):\n    import torch\n    torch.set_num_threads(4)\n'
            'context = load_context(CONFIG_PATH, RUN_ID, ANALYSIS_VERSION, execute_local=EXECUTE_LOCAL)\n')
        notebook.metadata['kernelspec']={'name':args.kernel,'display_name':'NCEMS analysis (local scientific encoders)','language':'python'}
        for cell in notebook.cells:
            if cell.cell_type=='markdown':
                cell.source=cell.source.replace('Run All is read-only by default.',
                    'This saved run enables local preparation and analysis on the explicit frozen run.')
        start=time.time();print(json.dumps({'notebook':path.name,'status':'running'}),flush=True)
        entry={'status':'running','started_unix':start,'input_sha256':file_digest(path)}
        save_entry(path.name,entry,starting=True)
        try:
            NotebookClient(notebook,timeout=None,kernel_name=args.kernel,
                           resources={'metadata':{'path':str(ROOT)}}).execute()
            entry.update(status='completed',code_cells=len(cells),elapsed_seconds=round(time.time()-start,2))
        except Exception as exc:
            entry.update(status='failed',error=str(exc),elapsed_seconds=round(time.time()-start,2))
            raise
        finally:
            nbformat.write(notebook,path)
            entry['output_sha256']=file_digest(path)
            save_entry(path.name,entry)
            print(json.dumps({'notebook':path.name,**entry}),flush=True)


if __name__=='__main__':main()
