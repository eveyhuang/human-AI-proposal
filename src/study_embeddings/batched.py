"""Padded GPU batches with the same complete-content chunk/pooling contract."""
import numpy as np
from NOVO.component_embeddings import token_chunks


def encode_many(encoder,texts,*,batch_size=8,content_tokens=448,overlap=64):
    import torch
    encoder._load();tokenizer=encoder._tokenizer
    ids=tokenizer(list(texts),add_special_tokens=False,truncation=False)['input_ids']
    chunks=[];traces=[[] for _ in texts]
    for doc,tokens in enumerate(ids):
        for chunk in token_chunks(tokens,content_tokens,overlap):
            chunk_ids=list(chunk.token_ids)
            inputs=tokenizer.build_inputs_with_special_tokens(chunk_ids)
            marked=tokenizer.build_inputs_with_special_tokens([-1]*len(chunk_ids))
            positions=[i for i,x in enumerate(marked) if x==-1]
            if [inputs[i] for i in positions]!=chunk_ids:raise ValueError('Content positions changed')
            if len(inputs)>encoder._model.config.max_position_embeddings:raise ValueError('Oversized encoder chunk')
            assigned=positions[chunk.assigned_start-chunk.start:]
            chunks.append((doc,inputs,assigned))
            traces[doc].append({'start':chunk.start,'end':chunk.end,'assigned_start':chunk.assigned_start,'assigned_count':len(assigned),'pooling_weight':len(assigned)})
    sums=[None for _ in texts]
    chunks.sort(key=lambda x:len(x[1]))
    for offset in range(0,len(chunks),batch_size):
        part=chunks[offset:offset+batch_size];width=max(len(c[1]) for c in part)
        inputs=torch.full((len(part),width),tokenizer.pad_token_id,dtype=torch.long,device=encoder.device)
        attention=torch.zeros_like(inputs);assignment=torch.zeros((len(part),width),dtype=torch.float32,device=encoder.device)
        for i,(_,tokens,positions) in enumerate(part):
            inputs[i,:len(tokens)]=torch.tensor(tokens,device=encoder.device);attention[i,:len(tokens)]=1
            assignment[i,positions]=1
        with torch.inference_mode():
            hidden=encoder._model(input_ids=inputs,attention_mask=attention).last_hidden_state
            if encoder.encoder_key=='specter2':pooled=hidden[:,0,:]*assignment.sum(1,keepdim=True)
            else:pooled=(hidden*assignment.unsqueeze(-1)).sum(1)
            values=pooled.cpu().numpy().astype(np.float64)
        for i,(doc,_,_) in enumerate(part):sums[doc]=values[i] if sums[doc] is None else sums[doc]+values[i]
    result=[]
    for doc,tokens in enumerate(ids):
        if not tokens:result.append({'vector':None,'token_count':0,'chunks':[],'status':'empty'});continue
        if sum(c['assigned_count'] for c in traces[doc])!=len(tokens):raise ValueError('Incomplete token coverage')
        norm=np.linalg.norm(sums[doc])
        if not np.isfinite(norm) or norm==0:raise ValueError('Invalid pooled vector')
        result.append({'vector':(sums[doc]/norm).tolist(),'token_count':len(tokens),'chunks':traces[doc],'status':'complete','encoder':encoder.descriptor()})
    return result


class BatchedEncoder:
    def __init__(self,encoder,batch_size=8):
        self.encoder=encoder;self.batch_size=batch_size;self._primed={}
    def __getattr__(self,name):return getattr(self.encoder,name)
    def descriptor(self):
        return {**self.encoder.descriptor(),'execution_policy':'padded_batched_equivalent_v1','execution_batch_size':self.batch_size}
    def prime(self,texts,*,content_tokens=448,overlap=64):
        unique=list(dict.fromkeys(t for t in texts if t and (t,content_tokens,overlap) not in self._primed))
        for start in range(0,len(unique),128):
            part=unique[start:start+128]
            values=encode_many(self.encoder,part,batch_size=self.batch_size,content_tokens=content_tokens,overlap=overlap)
            for text,value in zip(part,values):self._primed[(text,content_tokens,overlap)]=value
            print(f'{self.encoder_key}: embedded {min(start+128,len(unique))}/{len(unique)} unique scientific texts',flush=True)
    def embed(self,text,*,content_tokens=448,overlap=64,**kwargs):
        key=(text,content_tokens,overlap)
        if key not in self._primed:
            self._primed[key]=encode_many(self.encoder,[text],batch_size=self.batch_size,content_tokens=content_tokens,overlap=overlap)[0]
        return {**self._primed[key],'encoder':self.descriptor()}
