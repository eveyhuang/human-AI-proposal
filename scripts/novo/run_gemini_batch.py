"""Submit/poll frozen Gemini independent-generation or measurement batches."""
from pathlib import Path
import argparse,os,sys,json
ROOT=Path(__file__).resolve().parents[2];os.chdir(ROOT);sys.path.insert(0,str(ROOT/'src'))
from NOVO.cli import open_run,preflight
from NOVO.gemini_batch import submit,poll

def main():
 p=argparse.ArgumentParser();p.add_argument('action',choices=['submit','poll','status']);p.add_argument('--run',required=True);p.add_argument('--max-jobs',type=int,default=2);p.add_argument('--live',action='store_true');args=p.parse_args()
 s=open_run(args.run)
 try:
  if args.action=='status':print(json.dumps({'counts':s.status()['counts']}));return
  if not args.live:raise ValueError('Network action requires explicit --live')
  if args.action=='submit':
   check=preflight(s)
   if not check['valid']:raise ValueError(check['errors'])
  from dotenv import load_dotenv
  load_dotenv(ROOT/'.env',override=False)
  from google import genai
  from google.genai import types
  client=genai.Client(http_options=types.HttpOptions(timeout=120000,retry_options=types.HttpRetryOptions(attempts=1)))
  try:result=submit(s,client,max_jobs=args.max_jobs) if args.action=='submit' else poll(s,client)
  finally:client.close()
  print(json.dumps(result))
 finally:s.close()
if __name__=='__main__':main()
