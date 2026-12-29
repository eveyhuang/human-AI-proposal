"""Offline source/readiness or frozen-artifact checks; never contacts a provider."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src'))
from NCEMS.config import load_config
from NCEMS.cli import _preflight,_bundle,_run_path,result_path

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',default='configs/ncems/defaults_v1.yaml')
    parser.add_argument('--run');parser.add_argument('--analysis')
    args=parser.parse_args(argv);config=load_config(args.config)
    report=_preflight(config,_bundle(config));errors=list(report['source_errors'])
    if args.run:
        from NCEMS.runtime import open_run,verify_frozen_artifacts
        store=open_run(_run_path(config,args.run))
        try:
            verify_frozen_artifacts(store)
            selected=store.selected_outputs()
            report['frozen_run']={'selected_responses':len(selected),'status':store.status()}
            if args.analysis:
                directory=result_path(store.manifest['config'],store.run_id,args.analysis)
                manifest=directory/'figures/figure_manifest.json'
                if manifest.exists():
                    data=json.loads(manifest.read_text());report['figure_count']=len(data['artifacts'])
                    for a in data['artifacts']:
                        for name in a['files']:
                            path=Path(name).resolve()
                            if not path.is_relative_to(directory.resolve()) or not path.is_file() or not path.stat().st_size:
                                errors.append('missing_or_outside_figure:'+name)
                else:report['figure_status']='pending'
        finally:store.close()
    report['integrity_errors']=errors
    print(json.dumps(report,indent=2,default=str));return 1 if errors else 0

if __name__=='__main__':raise SystemExit(main())
