"""Bounded development pilot. Credentials stay in process environment, never artifacts."""
from pathlib import Path
import os,sys
from dotenv import load_dotenv
root=Path(__file__).resolve().parents[2]
os.chdir(root);sys.path.insert(0,str(root/'src'))
load_dotenv(root/'.env',override=False)
from NOVO.cli import main
raise SystemExit(main(['preflight','--run','novo_5816366_nonpersona_smoke_v1','--live',
 '--max-jobs','36','--max-submissions','72','--token-budget','1000000','--timeout-seconds','1800']))
