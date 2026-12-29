"""Encoder identities are scientific measurement contracts, not display labels."""
from NOVO.embedding_encoder import PinnedEncoder


class BioLinkEncoder(PinnedEncoder):
    encoder_key = 'biolinkbert'

    def __init__(self, *args, input_policy='same_scientific_text_v1', **kwargs):
        super().__init__(*args, **kwargs)
        if input_policy != 'same_scientific_text_v1':
            raise ValueError('Only the same-scientific-text input policy is implemented')
        self.input_policy = input_policy

    def descriptor(self):
        return {'schema_version':'study_encoder_v1', 'encoder_key':self.encoder_key,
                'model_id':self.model_id, 'encoder_revision':self.encoder_revision,
                'tokenizer_id':self.model_id, 'tokenizer_revision':self.tokenizer_revision,
                'adapter_id':None, 'adapter_revision':None, 'hidden_layer':'last',
                'special_token_policy':'content_only',
                'pooling':'assigned_token_weighted_mean_l2', 'normalization':'l2',
                'input_policy':self.input_policy,
                'chunk_policy':'complete_content_assigned_once_v1'}


def create_encoder(spec, local_files_only=True):
    """Construct lazily; weights are loaded on first embedding, never on import.

    Immutable revisions must be provided by the run's environment preparation.
    This function deliberately neither resolves floating revisions nor downloads
    missing models unless the caller explicitly opts out of local-only loading.
    """
    if not isinstance(spec,dict):
        raise ValueError('Explicit encoder specification required')
    key=spec.get('encoder_key', spec.get('name','biolinkbert'))
    common={k:spec[k] for k in ('encoder_revision','tokenizer_revision') if k in spec}
    if not common.get('encoder_revision') and spec.get('model_revision'):
        common['encoder_revision']=spec['model_revision']  # legacy config alias; descriptor is canonical
    for field in ('encoder_revision','tokenizer_revision'):
        if not common.get(field): raise ValueError('Pinned encoder setting unresolved: '+field)
    common.update(device=spec.get('device','cpu'),local_files_only=local_files_only,
                  input_policy=spec.get('input_policy','same_scientific_text_v1'))
    if key=='biolinkbert':
        model=spec.get('model_id','michiyasunaga/BioLinkBERT-large')
        if model!='michiyasunaga/BioLinkBERT-large':
            raise ValueError('BioLinkBERT branch requires michiyasunaga/BioLinkBERT-large')
        encoder=BioLinkEncoder(model,**common)
        if spec.get('batch_size',1)>1:
            from .batched import BatchedEncoder
            encoder=BatchedEncoder(encoder,spec['batch_size'])
        return encoder
    if key=='specter2':
        from .specter2 import Specter2Encoder
        encoder=Specter2Encoder(model_id=spec.get('model_id','allenai/specter2_base'),
            adapter_id=spec.get('adapter_id','allenai/specter2'),
            adapter_revision=spec.get('adapter_revision'),**common)
        if spec.get('batch_size',1)>1:
            from .batched import BatchedEncoder
            encoder=BatchedEncoder(encoder,spec['batch_size'])
        return encoder
    raise ValueError('Unknown scientific encoder: '+str(key))
