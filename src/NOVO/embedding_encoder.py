"""Lazy pinned Hugging Face token encoder; no downloads on import or by default.

API reference: https://huggingface.co/docs/transformers/model_doc/auto
Model and tokenizer must be chosen and pinned by the study configuration.
An external scientific audit is not required to compute these representations.
This bridge uses last hidden-layer content-token vectors, not a model-specific
sentence/pooler output; changing that representation requires a new analysis.
"""
import importlib.metadata
import re
import hashlib
import json
from .component_embeddings import embed_tokens, embedding_cache_key


class PinnedEncoder:
    def __init__(self,model_id,*,encoder_revision,tokenizer_revision,device='cpu',local_files_only=True):
        for revision in (encoder_revision,tokenizer_revision):
            if not isinstance(revision,str) or not re.fullmatch(r'[0-9a-f]{40}',revision):
                raise ValueError('Encoder and tokenizer need immutable 40-character commit hashes')
        if not isinstance(model_id,str) or not model_id.strip():raise ValueError('Explicit encoder model ID required')
        self.model_id=model_id;self.encoder_revision=encoder_revision;self.tokenizer_revision=tokenizer_revision
        self.device=device;self.local_files_only=local_files_only;self._model=None;self._tokenizer=None

    def _load(self):
        if self._model is not None:return
        from transformers import AutoModel,AutoTokenizer
        self._tokenizer=AutoTokenizer.from_pretrained(self.model_id,revision=self.tokenizer_revision,
             local_files_only=self.local_files_only,trust_remote_code=False)
        self._model=AutoModel.from_pretrained(self.model_id,revision=self.encoder_revision,
             local_files_only=self.local_files_only,trust_remote_code=False)
        self._model.to(self.device);self._model.eval()

    def tokenize(self,text):
        self._load()
        return self._tokenizer.encode(text,add_special_tokens=False,truncation=False)

    def encode_chunk(self,ids):
        self._load()
        import torch
        input_ids=self._tokenizer.build_inputs_with_special_tokens(ids)
        # Sentinel positions identify added specials without discarding a special-token
        # spelling genuinely present in source text. Fast-tokenizer mask helpers can
        # otherwise classify source [SEP]/[CLS] IDs as newly inserted tokens.
        marked=self._tokenizer.build_inputs_with_special_tokens([-1]*len(ids))
        positions=[i for i,value in enumerate(marked) if value==-1]
        if len(marked)!=len(input_ids) or [input_ids[i] for i in positions]!=list(ids):
            raise ValueError('Tokenizer requires a checked content-position adapter')
        limit=getattr(self._model.config,'max_position_embeddings',None)
        if limit is None:raise ValueError('Encoder context limit is unavailable; checked adapter required')
        if len(input_ids)>limit:raise ValueError('Chunk plus special tokens exceeds encoder context; no truncation allowed')
        inputs={'input_ids':torch.tensor([input_ids],device=self.device),
                'attention_mask':torch.ones((1,len(input_ids)),dtype=torch.long,device=self.device)}
        if 'token_type_ids' in self._tokenizer.model_input_names:
            types=self._tokenizer.create_token_type_ids_from_sequences(ids)
            if len(types)!=len(input_ids):raise ValueError('Invalid tokenizer type-position mapping')
            inputs['token_type_ids']=torch.tensor([types],device=self.device)
        with torch.inference_mode():vectors=self._model(**inputs).last_hidden_state[0].cpu().tolist()
        result=[vectors[i] for i in positions]
        if len(result)!=len(ids):raise ValueError('Tokenizer special-token mask does not preserve source token positions')
        return result

    def embed(self,text,*,representation,extraction_version,component,content_tokens=448,overlap=64):
        ids=self.tokenize(text)
        result=embed_tokens(ids,self.encode_chunk,content_tokens=content_tokens,overlap=overlap)
        result['cache_key']=embedding_cache_key(text,encoder_revision=self.encoder_revision,
            tokenizer_revision=self.tokenizer_revision,representation=representation,
            extraction_version=extraction_version,component=component,content_tokens=content_tokens,overlap=overlap)
        result['cache_key']=hashlib.sha256(json.dumps({'legacy_text_key':result['cache_key'],'model_id':self.model_id,'source_text_hash':hashlib.sha256(text.encode()).hexdigest()},sort_keys=True).encode()).hexdigest()
        result['encoder']={'model_id':self.model_id,'encoder_revision':self.encoder_revision,
            'tokenizer_revision':self.tokenizer_revision,'device':self.device,'hidden_layer':'last',
            'special_token_policy':'content_only','pooling':'assigned_token_weighted_mean_l2',
            'transformers_version':importlib.metadata.version('transformers'),'torch_version':importlib.metadata.version('torch')}
        return result
