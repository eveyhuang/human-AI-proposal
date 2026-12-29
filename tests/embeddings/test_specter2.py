import math
import unittest
from unittest.mock import patch,MagicMock
from types import SimpleNamespace
from contextlib import nullcontext
from study_embeddings.specter2 import pool_cls_chunks,Specter2Encoder


class SpecterTests(unittest.TestCase):
    def test_cls_new_coverage_weights(self):
        calls=[]
        def encode(ids):
            calls.append(ids)
            return [1,0] if len(calls)==1 else [0,1]
        result=pool_cls_chunks(list(range(7)),encode,content_tokens=4,overlap=1)
        self.assertEqual(calls,[[0,1,2,3],[3,4,5,6]])
        self.assertEqual([c['assigned_count'] for c in result['chunks']],[4,3])
        self.assertEqual(result['vector'],[.8,.6])
        self.assertEqual(result['token_count'],7)

    def test_missing_and_invalid_vectors(self):
        self.assertIsNone(pool_cls_chunks([],lambda _:None)['vector'])
        for vector in [[0,0],[math.nan,1],[]]:
            with self.assertRaises(ValueError):pool_cls_chunks([1],lambda _:vector)
        with self.assertRaises(ValueError):pool_cls_chunks([1],lambda _:[1],content_tokens=1,overlap=1)

    def test_pinned_adapter_descriptor(self):
        kwargs={'encoder_revision':'a'*40,'tokenizer_revision':'b'*40,'adapter_revision':'c'*40}
        obj=Specter2Encoder(**kwargs)
        self.assertEqual(obj.descriptor()['pooling'],'new_content_weighted_cls_l2')
        with self.assertRaises(ValueError):Specter2Encoder(**{**kwargs,'adapter_revision':'main'})
        with self.assertRaises(ValueError):Specter2Encoder(**kwargs,input_policy='title_plus_abstract')

    def test_lazy_loader_activates_pinned_adapter_and_uses_cls(self):
        tokenizer=SimpleNamespace(cls_token_id=101,build_inputs_with_special_tokens=lambda ids:[101,*ids,102])
        model=MagicMock();model.active_adapters='Stack[proximity]';model.config.max_position_embeddings=8
        model.return_value.last_hidden_state.__getitem__.return_value.cpu.return_value.tolist.return_value=[3.,4.]
        adapters=SimpleNamespace(AutoAdapterModel=SimpleNamespace(from_pretrained=MagicMock(return_value=model)))
        transformers=SimpleNamespace(AutoTokenizer=SimpleNamespace(from_pretrained=MagicMock(return_value=tokenizer)))
        hub=SimpleNamespace(snapshot_download=MagicMock(return_value='/TEST_ONLY/pinned-adapter'))
        torch=SimpleNamespace(tensor=lambda x,**kw:x,ones=lambda x,**kw:x,long=object(),inference_mode=nullcontext)
        with patch.dict('sys.modules',{'adapters':adapters,'transformers':transformers,'huggingface_hub':hub,'torch':torch}):
            encoder=Specter2Encoder(encoder_revision='a'*40,tokenizer_revision='b'*40,adapter_revision='c'*40)
            self.assertEqual(encoder.encode_cls([7,8]),[3.,4.])
            hub.snapshot_download.assert_called_once_with('allenai/specter2',revision='c'*40,local_files_only=True)
            model.load_adapter.assert_called_once_with('/TEST_ONLY/pinned-adapter',load_as='proximity',set_active=True)
            model.return_value.last_hidden_state.__getitem__.assert_called_once_with((0,0))
            self.assertEqual(model.call_args.kwargs['input_ids'],[[101,7,8,102]])
            with self.assertRaises(ValueError):encoder.encode_cls(list(range(7)))


if __name__=='__main__':unittest.main()
