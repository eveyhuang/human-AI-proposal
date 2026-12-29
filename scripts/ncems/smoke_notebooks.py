"""Execute all nine notebooks as Python cells against synthetic fixtures, offline.

No notebook/Jupyter dependency is required: these thin notebooks use pure Python.
The smoke executes actual service calls and rejects skipped/empty stages.
"""
from pathlib import Path
import argparse
import contextlib
import io
import json
import os
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))

def execute(output_root, *, cwd):
    directory=Path(output_root).resolve();directory.mkdir(parents=True,exist_ok=True)
    (directory/'TEST_ONLY_FIXTURE').write_text('Synthetic sources and arithmetic encoders; not experimental results.\n')
    previous=os.environ.get('NCEMS_FIXTURE_ROOT');old_cwd=Path.cwd()
    os.environ['NCEMS_FIXTURE_ROOT']=str(directory)
    # Only the nine pipeline notebooks have synthetic stages. The later
    # supplements require the observed NCEMS registry and must not run here.
    notebooks=sorted((ROOT/'notebooks-NCEMS').glob('0[0-5]*.ipynb'))
    try:
        os.chdir(cwd)
        for path in notebooks:
            doc=json.loads(path.read_text());namespace={'__name__':'__main__'}
            with contextlib.redirect_stdout(io.StringIO()):
                for i,cell in enumerate(doc['cells']):
                    if cell['cell_type']=='code' and 'observed-only' not in cell.get('metadata',{}).get('tags',[]):
                        source=''.join(cell['source'])
                        # Executed notebooks retain explicit real-run/GPU setup.
                        # Bind fixture context instead; execute their stage cells unchanged.
                        if 'CONFIG_PATH =' in source and 'context = load_context(' in source:
                            source=source.split('CONFIG_PATH =')[0]+'context = load_context()\n'
                        exec(compile(source,str(path)+f':cell{i}','exec'),namespace)
            report=namespace.get('report')
            if not report or report.get('fixture_only') is not True:raise AssertionError('Notebook skipped fixture execution: '+path.name)
        reports=list((directory/'stage_reports').glob('*.json'))
        assert len(reports)==9, f'Expected nine executed stages, got {len(reports)}'
        manifest=json.loads((directory/'figures/figure_manifest.json').read_text())
        assert any(a['status']=='supported' for a in manifest['artifacts'])
        assert all(Path(f).stat().st_size>100 for a in manifest['artifacts'] for f in a['files'])
        return {'notebooks':len(notebooks),'stages':len(reports),'figures':len(manifest['artifacts']),'cwd':str(cwd),'output':str(directory)}
    finally:
        os.chdir(old_cwd)
        if previous is None:os.environ.pop('NCEMS_FIXTURE_ROOT',None)
        else:os.environ['NCEMS_FIXTURE_ROOT']=previous

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--fixtures',action='store_true',required=True)
    parser.add_argument('--output');args=parser.parse_args(argv)
    if args.output:
        directory=Path(args.output);directory.mkdir(parents=True,exist_ok=True)
        results=[execute(directory/name,cwd=cwd) for name,cwd in [('root',ROOT),('notebooks',ROOT/'notebooks-NCEMS')]]
    else:
        with tempfile.TemporaryDirectory(prefix='ncems-smoke-') as tmp:
            results=[execute(Path(tmp)/name,cwd=cwd) for name,cwd in [('root',ROOT),('notebooks',ROOT/'notebooks-NCEMS')]]
    print(json.dumps({'fixture_only':True,'results':results},indent=2));return 0

if __name__=='__main__':raise SystemExit(main())
