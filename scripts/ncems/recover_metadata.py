"""Preview or apply lossless metadata recovery; never contacts a provider."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))
from NCEMS.paths import version_path
from NCEMS.runtime import open_run
from NCEMS.recovery import recover_metadata
from NCEMS.exports import export_run

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',required=True);parser.add_argument('--apply',action='store_true')
    args=parser.parse_args(argv)
    store=open_run(version_path(ROOT/'data/NCEMS-data/generated',args.run))
    try:
        result=recover_metadata(store,apply=args.apply)
        if args.apply:export_run(store)
        print(json.dumps(result,indent=2))
    finally:store.close()

if __name__=='__main__':main()
