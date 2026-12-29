"""Opt-in real adapter API test with random tiny LOCAL weights, never downloads.

NCEMS_LOCAL_ADAPTER_SMOKE=1 enables this dependency compatibility check. It is
not a scientific-model validation and does not exercise actual SPECTER2 weights.
"""
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


@unittest.skipUnless(os.environ.get('NCEMS_LOCAL_ADAPTER_SMOKE')=='1','opt-in local adapter compatibility smoke')
class LocalAdapterSmoke(unittest.TestCase):
    def test_actual_adapter_checkpoint_and_complete_cls_path(self):
        from transformers import BertConfig,BertTokenizerFast,AutoTokenizer
        from adapters import AutoAdapterModel
        from study_embeddings.specter2 import Specter2Encoder
        with tempfile.TemporaryDirectory(prefix='TEST_ONLY_adapter_') as tmp:
            root=Path(tmp);base=root/'base';base.mkdir();adapter=root/'adapter'
            (base/'vocab.txt').write_text('\n'.join(['[PAD]','[UNK]','[CLS]','[SEP]','[MASK]','a','study','measures','cells','.'])+'\n')
            tokenizer=BertTokenizerFast(vocab_file=str(base/'vocab.txt'))
            tokenizer.save_pretrained(base)
            config=BertConfig(vocab_size=10,hidden_size=24,num_hidden_layers=1,num_attention_heads=4,
                              intermediate_size=32,max_position_embeddings=32)
            model=AutoAdapterModel.from_config(config)
            model.save_pretrained(base)
            model.add_adapter('proximity',config='seq_bn')
            model.save_adapter(adapter,'proximity')
            original_model_loader=AutoAdapterModel.from_pretrained
            original_tokenizer_loader=AutoTokenizer.from_pretrained
            def model_loader(model_id,**kwargs):
                self.assertEqual(model_id,'allenai/specter2_base');self.assertTrue(kwargs['local_files_only'])
                return original_model_loader(base,local_files_only=True)
            def tokenizer_loader(model_id,**kwargs):
                self.assertEqual(model_id,'allenai/specter2_base');self.assertTrue(kwargs['local_files_only'])
                return original_tokenizer_loader(base,local_files_only=True)
            with patch('huggingface_hub.snapshot_download',return_value=str(adapter)), \
                 patch.object(AutoAdapterModel,'from_pretrained',side_effect=model_loader), \
                 patch.object(AutoTokenizer,'from_pretrained',side_effect=tokenizer_loader):
                encoder=Specter2Encoder(encoder_revision='a'*40,tokenizer_revision='b'*40,adapter_revision='c'*40)
                result=encoder.embed('a study measures cells . '*8,representation='test_only',
                    extraction_version='test_only',component='whole',content_tokens=8,overlap=2)
                self.assertEqual(result['status'],'complete')
                self.assertEqual(len(result['vector']),24)
                self.assertAlmostEqual(sum(x*x for x in result['vector']),1.)
                self.assertEqual(result['token_count'],40)
                self.assertGreater(len(result['chunks']),1)
                self.assertEqual(sum(c['assigned_count'] for c in result['chunks']),40)
                self.assertIn('proximity',str(encoder._model.active_adapters))


if __name__=='__main__':unittest.main()
