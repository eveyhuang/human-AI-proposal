"""Poll the two scheduled P01 records and check their P03 memory interface locally."""
from pathlib import Path
import json,sys,time,os
ROOT=Path(__file__).resolve().parents[2];os.chdir(ROOT);sys.path.insert(0,str(ROOT/'src'))
from NOVO.cli import open_run
from NOVO.gemini_batch import poll
from NOVO.proposal_memory import validate_memory
from NOVO.proposal_generation import _request
from NOVO.ai_models_interface import validate_request
from NOVO.artifacts import atomic_json
DEST=ROOT/'data/NOVO-data/prepared/gemini_all_calls_20261120_v1'

def main():
 if '--live' not in sys.argv:raise ValueError('Read-only provider polling requires --live')
 from dotenv import load_dotenv
 from google import genai
 from google.genai import types
 load_dotenv(ROOT/'.env',override=False)
 client=genai.Client(http_options=types.HttpOptions(timeout=120000,retry_options=types.HttpRetryOptions(attempts=1)))
 try:
  for _ in range(2880):
   s=open_run('novo_5806408_gemini_primary_20261120_v1_q3')
   try:
    result=poll(s,client)
    print(json.dumps(result),flush=True)
    if s.status()['counts'].get('needs_reconciliation'):raise RuntimeError('Uncertain pilot outcome')
    selected=[j for j in s.jobs() if j['condition']=='G-independent' and j['slot_index'] in (5,6)]
    if any(j['status']=='failed_terminal' for j in selected):raise RuntimeError('A scheduled format-check proposal failed; inspect before bulk release')
    if all(j['status']=='succeeded' for j in selected):
     outputs=s.selected_outputs([j['job_id'] for j in selected]);cards=[];checks=[]
     for j in selected:
      o=outputs[j['job_id']];card=validate_memory(o,s.manifest['config']['proposal_memory_policy']);cards.append(card)
      checks.append({'job_id':j['job_id'],'title':o['title'],'scientific_words':sum(len(v['text'].split()) for v in o['sections']),
                     'memory_words':len(o['memory_summary']['text'].split()),'memory_text':o['memory_summary']['text'],
                     'source_quote_count':len(o['memory_summary']['source_quotes']),'serialized_memory_bytes':len(json.dumps(card,ensure_ascii=False).encode())})
     pending=next(j for j in s.jobs() if j['condition']=='G-sequential-different' and j['slot_index']==3)
     payload=dict(pending['request']['_payload']);payload['ORDERED_PREVIOUS_PROPOSALS']=cards
     preview=_request(s.manifest['config'],'gemini-4-carbon','proposal','P03',payload,memory_policy=s.manifest['config']['proposal_memory_policy'])
     validate_request(preview)
     if preview['input_token_bound']+preview['max_output_tokens']>1048576:raise ValueError('Memory request exceeds context')
     report={'accepted_for_bulk':True,'scope':'Two scheduled full proposals: schema, source-quote, summary word/byte and P03 serialization checks; not expert scientific validation.',
             'records':checks,'P03_format_preview_bytes':preview['input_token_bound'],'P03_preview_only_not_dispatched':True,
             'independent_pilot_records_remain_in_their_original_condition':True}
     atomic_json(DEST/'generation_gate.json',report);print('Generation format gate passed.',flush=True);return
   finally:s.close()
   time.sleep(30)
  raise TimeoutError('48-hour format-check polling window ended')
 except BaseException as exc:
  atomic_json(DEST/'generation_gate_failure.json',{'error_class':type(exc).__name__,'error':str(exc)},overwrite=True);raise
 finally:client.close()
if __name__=='__main__':main()
