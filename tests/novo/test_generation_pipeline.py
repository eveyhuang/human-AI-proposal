import copy
import json
from pathlib import Path
import tempfile
import unittest
from NOVO.measurement_pipeline import embed_records,export_validation_packets,import_validation_decisions


class FakeEncoder:
    model_id='test-only-encoder'
    encoder_revision='a'*40
    tokenizer_revision='b'*40
    def __init__(self):self.calls=0
    def embed(self,text,**kwargs):
        self.calls+=1
        return {'vector':[0.6,0.8],'token_count':len(text),'chunks':[{'start':0,'end':len(text),'assigned_start':0,'assigned_count':len(text)}],'status':'complete'}


def record():
    return {'record_id':'p:whole:original_scientific','proposal_uid':'p','call_id':'c','call_family_uid':'f','origin':'applicant',
        'source_sections':[{'section_id':'s','text':'Source science.'}],'text':'Source science.',
        'representation':'original_scientific','component':'whole','extraction_version':'source-v1','source_audited':True}


class PipelineTests(unittest.TestCase):
    def test_cache_native_panel_identity_and_source_gates(self):
        with tempfile.TemporaryDirectory() as tmp:
            encoder=FakeEncoder();row=record()
            result=embed_records([row],encoder,tmp)
            self.assertEqual(result['blocked'],[]);self.assertEqual(encoder.calls,1)
            vector=result['records'][0]
            self.assertEqual(vector['sample_uid'],'p');self.assertEqual(vector['family_id'],'f');self.assertTrue(vector['audited'])
            self.assertEqual(vector['provenance']['model_id'],'test-only-encoder')
            self.assertEqual(embed_records([row],encoder,tmp)['records'],result['records']);self.assertEqual(encoder.calls,1)
            encoder.model_id='another-test-only-encoder'
            changed=embed_records([row],encoder,tmp)
            self.assertNotEqual(changed['records'][0]['cache_key'],vector['cache_key']);self.assertEqual(encoder.calls,2)
            row['text']='Silently modified science.'
            self.assertTrue(embed_records([row],encoder,tmp)['blocked'])
            data=json.loads(Path(vector['cache_path']).read_text());data['embedding']['vector']=[1,0]
            Path(vector['cache_path']).write_text(json.dumps(data))
            encoder.model_id='test-only-encoder'
            self.assertTrue(embed_records([record()],encoder,tmp)['blocked'])

    def test_external_validation_import_and_changed_artifact_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            row=record();row.update(record_id='p:whole:neutral',representation='verified_neutral',verification={'structural_valid':True,'scientific_validation':'awaiting_external_validation','coverage_validated':False})
            encoder=FakeEncoder()
            self.assertTrue(embed_records([row],encoder,Path(tmp)/'cache')['blocked'])
            export=export_validation_packets([row],Path(tmp)/'expert')
            packets=[json.loads(line) for line in Path(export['packets']).read_text().splitlines()]
            self.assertNotIn('applicant',json.dumps(packets))
            packets[0].update(decision='validated',coverage_validated=True,reason='Items and relationships retained.',reviewer_id='expert-1')
            imported=import_validation_decisions([row],packets,export['linkage'],validation_version='expert-v1')
            result=embed_records(imported,encoder,Path(tmp)/'cache')
            self.assertEqual(result['blocked'],[]);self.assertTrue(result['records'][0]['audited'])
            imported[0]['text']='Changed after validation.'
            self.assertTrue(embed_records(imported,encoder,Path(tmp)/'cache')['blocked'])
            row['text']='Changed before import.'
            with self.assertRaises(ValueError):import_validation_decisions([row],packets,export['linkage'],validation_version='v2')

    def test_missing_components_stay_null_without_encoder_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            row=record();row.update(record_id='p:hypothesis',component='hypothesis',representation='extractive',text=None,component_status='not_stated')
            encoder=FakeEncoder();result=embed_records([row],encoder,tmp)
            self.assertEqual(result['blocked'],[]);self.assertEqual(encoder.calls,0)
            self.assertIsNone(result['records'][0]['vector']);self.assertEqual(result['records'][0]['presence_status'],'absent')
            self.assertFalse(result['records'][0]['audited'])


if __name__=='__main__':unittest.main()
