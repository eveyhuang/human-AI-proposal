"""Durable, single-submission Gemini Batch labeling for the idea inventory.

Requires --live. Never retries uncertain batch creation. Raw requests, responses,
provider IDs and token usage are retained; source identities are not in prompts.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import shlex
import sys
ROOT=Path(__file__).resolve().parents[2]

def save(path,value):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(value,indent=2)+'\n');tmp.replace(path)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True)
    p.add_argument('--action',choices=['submit','poll'],required=True);p.add_argument('--live',action='store_true');args=p.parse_args()
    if not args.live:p.error('--live is required')
    out=Path(args.output).resolve();directory=out/'batch';directory.mkdir(exist_ok=True)
    if (ROOT/'.env').exists():
        for line in (ROOT/'.env').read_text().splitlines():
            if '=' in line and not line.lstrip().startswith('#'):
                k,v=line.split('=',1);parts=shlex.split(v,comments=True)
                if parts:os.environ.setdefault(k.strip().removeprefix('export '),parts[0])
    key=os.environ.get('GEMINI_API_KEY') or os.environ.get('GOOGLE_API_KEY')
    if not key:raise ValueError('Gemini API credential unavailable')
    from google import genai
    from google.genai import types
    client=genai.Client(api_key=key,http_options=types.HttpOptions(timeout=120000,retry_options=types.HttpRetryOptions(attempts=1)))
    dump=lambda x:x.model_dump(mode='json',exclude_none=True)
    with (directory/'driver.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        protocol=json.loads((out/'protocol.json').read_text());created=directory/'created.json'
        if args.action=='submit':
            if created.exists():print(json.dumps({'status':'already_submitted','name':json.loads(created.read_text())['name']}));return
            if (directory/'intent.json').exists():raise RuntimeError('Uncertain prior submission: reconcile before retrying')
            records=json.loads((out/'label_requests.json').read_text());rubric=(out/'rubric.txt').read_text()
            assert len(records)==protocol['max_total_requests']
            wire=[]
            for r in records:
                prompt=rubric+'\nVIEW: '+r['view']+'\nTEXT A:\n'+r['a']+'\nTEXT B:\n'+r['b']
                wire.append({'contents':[{'role':'user','parts':[{'text':prompt}]}],
                    'metadata':{'key':r['key']},'config':{'response_mime_type':'application/json',
                    'max_output_tokens':protocol['max_output_tokens'],'thinking_config':{'thinking_level':'low'}}})
            assert len(json.dumps(wire).encode())<18_000_000
            for row in wire:types.InlinedRequest.model_validate(row)
            metadata=dump(client.models.get(model=protocol['label_model']));save(directory/'model_metadata.json',metadata)
            save(directory/'wire_requests.json',wire)
            save(directory/'intent.json',{'model':protocol['label_model'],'requests':len(wire),'max_output_tokens_per_request':protocol['max_output_tokens']})
            try:
                receipt=dump(client.batches.create(model=protocol['label_model'],src=wire,config={'display_name':'ncems-idea-calibration-20261201'}))
                save(created,receipt)
            except Exception as exc:
                save(directory/'creation_uncertain.json',{'type':type(exc).__name__,'message':str(exc)[:1500]});raise
            print(json.dumps({'status':'submitted','name':receipt['name'],'requests':len(wire)}));return
        if not created.exists():raise ValueError('No submitted batch')
        if (directory/'normalized_results.json').exists():print(json.dumps({'status':'results_already_collected'}));return
        receipt=json.loads(created.read_text());status=dump(client.batches.get(name=receipt['name']));save(directory/'status.json',status)
        state=status.get('state');print(json.dumps({'state':state,'name':receipt['name'],'stats':status.get('completion_stats')}),flush=True)
        if state not in ['JOB_STATE_SUCCEEDED','JOB_STATE_FAILED','JOB_STATE_CANCELLED','JOB_STATE_EXPIRED']:return
        dest=status.get('dest') or {};rows=dest.get('inlined_responses')
        if rows is None and dest.get('file_name'):
            data=client.files.download(file=dest['file_name']);data=data.decode() if isinstance(data,bytes) else data
            rows=[json.loads(x) for x in data.splitlines() if x.strip()]
        rows=rows or [];save(directory/'raw_results.json',rows);normal=[]
        for row in rows:
            response=row.get('response') or {};candidates=response.get('candidates') or []
            text=''.join(p.get('text','') for c in candidates for p in (c.get('content') or {}).get('parts',[]) if not p.get('thought'))
            normal.append({'key':(row.get('metadata') or {}).get('key',row.get('key')),'text':text,'error':row.get('error'),
                           'usage':response.get('usage_metadata',response.get('usageMetadata')),
                           'finish_reason':candidates[0].get('finish_reason',candidates[0].get('finishReason')) if candidates else None})
        assert len({r['key'] for r in normal})==len(normal) and all(r['key'] for r in normal)
        if state=='JOB_STATE_SUCCEEDED' and not normal:raise RuntimeError('Successful batch has no accessible results; reconcile')
        save(directory/'normalized_results.json',normal)
        print(json.dumps({'collected':len(normal),'provider_errors':sum(bool(r['error']) for r in normal)}))

if __name__=='__main__':main()
