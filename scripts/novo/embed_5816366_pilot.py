"""Embed real pilot texts with pinned BioLinkBERT; original and provisional views."""
from pathlib import Path
import json,os,sys,time
os.environ.setdefault('HF_HUB_OFFLINE','1');os.environ.setdefault('TRANSFORMERS_OFFLINE','1')
import numpy as np,torch
from NOVO.embedding_encoder import PinnedEncoder
from NOVO.measurement_pipeline import embed_records
from NOVO.scientific_components import component_texts,PRIMARY_COMPONENTS
from NOVO.review_components import appraisal_texts
ROOT=Path(__file__).resolve().parents[2];D=ROOT/'data/NOVO-data/prepared/pilot_5816366_downstream_v1'
REV='1eb6d81c5fc1c42d3a43c71956b0e526558ae053'

def main():
 mode=sys.argv[1] if len(sys.argv)>1 else 'original'
 sources=json.loads((D/'source_records.json').read_text());records=[]
 if mode=='original':
  for r in sources:
   records.append({**r,'source_sections':r['sections'],'component':'whole','representation':'original_scientific','extraction_version':'source_v1','text':'\n\n'.join(s['text'] for s in r['sections'])})
 else:
  components=json.loads((D/'component_records.json').read_text());claims=json.loads((D/'review_claim_records.json').read_text())
  for r in sources:
   if r['entity_kind']=='proposal':
    c=components.get(r['record_id'])
    if not c:continue
    for name,text in component_texts(c).items():
     if name not in PRIMARY_COMPONENTS:continue
     records.append({**r,'source_sections':r['sections'],'component':name,'representation':'extracted_provisional','extraction_version':'P05_v2_gpt62_v1','text':text,'component_status':c['components'][name]['status'],'verification':c['verification']})
   else:
    c=claims.get(r['record_id'])
    if not c:continue
    for stance in ['whole','strength','weakness']:
     selected=[x for x in c['claims'] if stance=='whole' or x['stance']==stance]
     views={'whole':'\n'.join(x['appraisal_text'] for x in selected) or None}
     for name in PRIMARY_COMPONENTS:views[name]='\n'.join(x['appraisal_text'] for x in selected if name in x.get('component_types',[])) or None
     for name,text in views.items():
      records.append({**r,'source_sections':r['sections'],'component':name,'stance':stance,'representation':'appraisal_provisional','extraction_version':'P10_v2_gpt62_v1','text':text,'component_status':'present' if text else 'not_stated','verification':c['verification']})
 torch.set_num_threads(4)
 encoder=PinnedEncoder('michiyasunaga/BioLinkBERT-large',encoder_revision=REV,tokenizer_revision=REV,device='cpu')
 cache=D/'embeddings';manifest=[];blocked=[]
 print('mode',mode,'texts',len(records),flush=True)
 for i,r in enumerate(records):
  result=embed_records([r],encoder,cache,require_scientific_validation=(mode=='original'))
  for row in result['records']:
   row.update(origin=r['origin'],model=r['model'],condition=r['condition'],entity_kind=r['entity_kind'],slot_index=r.get('slot_index'),record_id=r['record_id'],proposal_uid=r.get('proposal_uid'),representation=r['representation'])
   manifest.append(row)
  blocked+=result['blocked']
  if i%10==0 or i==len(records)-1:print(i+1,'/',len(records),'blocked',len(blocked),flush=True)
 (D/f'{mode}_embeddings.json').write_text(json.dumps({'records':manifest,'blocked':blocked,'scientific_status':'original sensitivity' if mode=='original' else 'provisional LLM extraction; not externally validated'},ensure_ascii=False)+'\n')
 if mode=='original':
  # Compatibility sensitivity: reproduce legacy 512-token, special-inclusive mean pooling.
  encoder._load();legacy=[]
  for i,r in enumerate(sources):
   text='\n\n'.join(s['text'] for s in r['sections'])
   x=encoder._tokenizer(text,return_tensors='pt',truncation=True,max_length=512)
   with torch.inference_mode():
    h=encoder._model(**x).last_hidden_state;mask=x['attention_mask'].unsqueeze(-1)
    v=(h*mask).sum(1)/mask.sum(1);v=torch.nn.functional.normalize(v,p=2,dim=1)[0].tolist()
   legacy.append({k:r.get(k) for k in ['record_id','origin','model','condition','entity_kind','slot_index','proposal_uid']}|{'component':'whole','stance':'whole','representation':'legacy512_original','vector':v,'token_count':int(x['attention_mask'].sum())})
  (D/'legacy512_embeddings.json').write_text(json.dumps({'records':legacy,'blocked':[],'policy':'Legacy NCEMS algorithm sensitivity; first512 incl specials mean L2; not primary NOVO representation'})+'\n')
 print('finished',mode,flush=True)
if __name__=='__main__':main()
