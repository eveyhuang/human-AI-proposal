"""Run an explicitly requested bounded NOVO development pilot with local credentials."""
from pathlib import Path
import os,sys
from dotenv import load_dotenv
root=Path(__file__).resolve().parents[2];os.chdir(root);sys.path.insert(0,str(root/'src'))
load_dotenv(root/'.env',override=False)
from NOVO.cli import main
raise SystemExit(main(sys.argv[1:]))
