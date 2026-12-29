"""SPECTER2 proximity adapter with complete-content chunk aggregation.

Native SPECTER2 uses CLS: https://github.com/allenai/SPECTER2 . Aggregating
long-text CLS chunks by newly covered content counts is this study's extension;
it is not additive token-mean pooling or native title-plus-abstract encoding.
"""
import math
import re
from NOVO.embedding_encoder import PinnedEncoder
from NOVO.component_embeddings import token_chunks


def pool_cls_chunks(token_ids, encode_cls, *, content_tokens=448, overlap=64):
    chunks=token_chunks(token_ids,content_tokens,overlap)
    if not chunks:return {'vector':None,'token_count':0,'chunks':[],'status':'empty'}
    total=None;trace=[];count=0
    for chunk in chunks:
        vector=list(encode_cls(list(chunk.token_ids)))
        if not vector or any(not math.isfinite(float(x)) for x in vector):
            raise ValueError('CLS encoder returned a nonfinite or empty vector')
        if total is None:total=[0.0]*len(vector)
        if len(total)!=len(vector):raise ValueError('CLS dimension changed between chunks')
        weight=chunk.end-chunk.assigned_start
        total=[a+float(b)*weight for a,b in zip(total,vector)]
        count+=weight
        trace.append({'start':chunk.start,'end':chunk.end,'assigned_start':chunk.assigned_start,
                      'assigned_count':weight,'pooling_weight':weight})
    if count!=len(token_ids):raise ValueError('CLS chunk trace lost source tokens')
    norm=math.sqrt(sum(x*x for x in total))
    if not norm:raise ValueError('Zero CLS aggregate cannot be normalized')
    return {'vector':[x/norm for x in total],'token_count':count,'chunks':trace,'status':'complete'}


class Specter2Encoder(PinnedEncoder):
    encoder_key='specter2'

    def __init__(self, model_id='allenai/specter2_base', *, adapter_id='allenai/specter2',
                 adapter_revision, input_policy='same_scientific_text_v1', **kwargs):
        super().__init__(model_id,**kwargs)
        if model_id!='allenai/specter2_base' or adapter_id!='allenai/specter2':
            raise ValueError('SPECTER2 robustness requires the base and proximity adapter')
        if not isinstance(adapter_revision,str) or not re.fullmatch(r'[0-9a-f]{40}',adapter_revision):
            raise ValueError('SPECTER2 adapter needs an immutable 40-character commit hash')
        if input_policy!='same_scientific_text_v1':
            raise ValueError('Only same scientific input fields are implemented')
        self.adapter_id=adapter_id;self.adapter_revision=adapter_revision
        self.input_policy=input_policy

    def descriptor(self):
        return {'schema_version':'study_encoder_v1','encoder_key':self.encoder_key,
                'model_id':self.model_id,'encoder_revision':self.encoder_revision,
                'tokenizer_id':self.model_id,'tokenizer_revision':self.tokenizer_revision,
                'adapter_id':self.adapter_id,'adapter_revision':self.adapter_revision,
                'hidden_layer':'last','special_token_policy':'first_token_cls',
                'pooling':'new_content_weighted_cls_l2','normalization':'l2',
                'input_policy':self.input_policy,
                'chunk_policy':'study_long_input_cls_extension_v1'}

    def _load(self):
        if self._model is not None:return
        try:
            from adapters import AutoAdapterModel
        except ImportError as exc:
            raise RuntimeError('SPECTER2 requires the adapters package; prepare the pinned environment first') from exc
        from transformers import AutoTokenizer
        # Resolve the adapter snapshot ourselves: local_files_only is enforced by
        # huggingface_hub, not entrusted to adapters' historical downloader.
        from huggingface_hub import snapshot_download
        adapter_path=snapshot_download(self.adapter_id,revision=self.adapter_revision,
                                      local_files_only=self.local_files_only)
        tokenizer=AutoTokenizer.from_pretrained(self.model_id,revision=self.tokenizer_revision,
            local_files_only=self.local_files_only,trust_remote_code=False)
        model=AutoAdapterModel.from_pretrained(self.model_id,revision=self.encoder_revision,
            local_files_only=self.local_files_only,trust_remote_code=False)
        model.load_adapter(adapter_path,load_as='proximity',set_active=True)
        active=getattr(model,'active_adapters',None)
        if active is None or 'proximity' not in str(active):
            raise ValueError('SPECTER2 proximity adapter is not active')
        model.to(self.device);model.eval()
        self._tokenizer=tokenizer;self._model=model

    def encode_cls(self,ids):
        self._load()
        import torch
        inputs=self._tokenizer.build_inputs_with_special_tokens(ids)
        if not inputs or inputs[0]!=self._tokenizer.cls_token_id:
            raise ValueError('SPECTER2 tokenizer must place CLS first')
        limit=getattr(self._model.config,'max_position_embeddings',None)
        if not limit or len(inputs)>limit:
            raise ValueError('SPECTER2 chunk exceeds checked context; truncation is forbidden')
        tensors={'input_ids':torch.tensor([inputs],device=self.device),
                 'attention_mask':torch.ones((1,len(inputs)),dtype=torch.long,device=self.device)}
        with torch.inference_mode():
            return self._model(**tensors).last_hidden_state[0,0].cpu().tolist()

    def embed(self,text,*,representation,extraction_version,component,content_tokens=448,overlap=64):
        result=pool_cls_chunks(self.tokenize(text),self.encode_cls,
                              content_tokens=content_tokens,overlap=overlap)
        result['encoder']=self.descriptor()
        return result
