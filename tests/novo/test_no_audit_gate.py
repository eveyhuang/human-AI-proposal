import copy
import tempfile
import unittest
from NOVO.measurement_acceptance import POLICY
from NOVO.measurement_pipeline import embed_records
from NOVO.panel_analysis import validate_embedding_records


class Encoder:
    model_id='test-only';encoder_revision='a'*40;tokenizer_revision='b'*40
    def embed(self,text,**kwargs):
        return {'vector':[.6,.8],'token_count':1,'chunks':[{'assigned_count':1}],'status':'complete'}


def row():
    return {'record_id':'test-p','sample_uid':'test-p','proposal_uid':'test-p','entity_kind':'proposal',
        'call_id':'test-c','family_id':'test-family','origin':'human','representation':'extracted_provisional',
        'component':'methods','stance':'whole','extraction_version':'P05-test',
        'source_sections':[{'section_id':'s','text':'Observed source'}],'text':'Returned scientific statement',
        'verification':{'accepted_for_analysis':True,'acceptance_policy':POLICY,
                        'structural_valid':False,'scientific_validation':'unverified'}}


class NoAuditTests(unittest.TestCase):
    def test_novo_default_allows_unverified_without_faking_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=embed_records([row()],Encoder(),tmp)
            self.assertFalse(result['blocked']);self.assertFalse(result['scientific_validation_required'])
            self.assertFalse(result['records'][0]['audited'])
            validate_embedding_records(result['records'])
            with self.assertRaises(ValueError):validate_embedding_records(result['records'],require_scientific_audit=True)
            historical=row();historical['verification'].pop('acceptance_policy')
            self.assertTrue(embed_records([historical],Encoder(),tmp,require_scientific_validation=True)['blocked'])

    def test_invalid_vectors_and_source_identity_remain_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=embed_records([row()],Encoder(),tmp)['records']
            for vector in ([0,0],[float('nan'),1]):
                bad=copy.deepcopy(result);bad[0]['vector']=vector
                with self.assertRaises(ValueError):validate_embedding_records(bad)
            bad=row();bad['source_hash']='wrong'
            self.assertTrue(embed_records([bad],Encoder(),tmp)['blocked'])
            bad=copy.deepcopy(result);extra=copy.deepcopy(bad[0]);extra.update(component='datasets',proposal_uid='wrong-target');bad.append(extra)
            with self.assertRaises(ValueError):validate_embedding_records(bad)


if __name__=='__main__':unittest.main()
