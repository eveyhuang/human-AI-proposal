"""Small complete pipeline fixture with conspicuously synthetic identities."""
import hashlib
import math
from NOVO.component_embeddings import token_chunks
from NCEMS.measurement import plan_sources,import_results


class FixtureEncoder:
    """Arithmetic test double, NOT BioLinkBERT or SPECTER2 model output."""
    model_id='TEST_ONLY_NOT_A_SCIENTIFIC_MODEL'
    encoder_revision='a'*40
    tokenizer_revision='b'*40

    def __init__(self,encoder_key='biolinkbert'):
        self.encoder_key=encoder_key;self.calls=0

    def descriptor(self):
        return {'schema_version':'study_encoder_v1','encoder_key':self.encoder_key,
            'model_id':self.model_id,'encoder_revision':self.encoder_revision,
            'tokenizer_id':self.model_id,'tokenizer_revision':self.tokenizer_revision,
            'adapter_id':'TEST_ONLY_ADAPTER' if self.encoder_key=='specter2' else None,
            'adapter_revision':'c'*40 if self.encoder_key=='specter2' else None,
            'hidden_layer':'last','special_token_policy':'test_only','pooling':'test_only_hash_l2',
            'normalization':'l2','input_policy':'same_scientific_text_v1','chunk_policy':'test_only',
            'fixture_only':True}

    def embed(self,text,*,content_tokens=448,overlap=64,**kwargs):
        self.calls+=1
        tokens=text.split()
        values=list(hashlib.sha256((self.encoder_key+text).encode()).digest()[:4 if self.encoder_key=='biolinkbert' else 6])
        values=[x+1 for x in values];norm=math.sqrt(sum(x*x for x in values))
        chunks=token_chunks(list(range(len(tokens))),content_tokens,overlap)
        return {'vector':[x/norm for x in values],'token_count':len(tokens),'status':'complete',
            'chunks':[{'start':c.start,'end':c.end,'assigned_start':c.assigned_start,
                       'assigned_count':c.end-c.assigned_start} for c in chunks], 'fixture_only':True}


def p05_payload(text,*,absent_hypothesis=False):
    names=['research_question','hypothesis','methods','datasets','contribution']
    components={}
    for i,name in enumerate(names):
        absent=absent_hypothesis and name=='hypothesis'
        components[name]={'status':'not_stated' if absent else 'present','items':[] if absent else [
            {'item_id':name+'-1','aim_ids':['a1'],'scientific_text':name+': '+text,
             'knowledge_status':'proposed_work','evidence':[{'section_id':'science','quote':text}]}]}
    return {'schema_version':'novo_components_abstract_v1','aims':[{'aim_id':'a1','scientific_text':text}],
        'components':components,'links':[],'unresolved':[],
        'scientific_abstract':{'sentences':[{'text':text,'source_item_ids':[name+'-1' for name in names if components[name]['items']]}],
            'omitted_items':[],'citations':[],'unresolved':[]}}


def p10_payload(text,index=0):
    return {'claims':[{'claim_id':'claim1','appraisal_text':text,
        'stance':'strength' if index%2==0 else 'weakness','component_types':['methods','datasets'],
        'target_item_ids':[],'target_is_missing_component':False,
        'review_evidence':[{'section_id':'merit','quote':text}],
        'proposal_evidence':[],'mapping_status':'unmapped'}], 'administrative_content':[],'unresolved':[]}


def fixture_bundle():
    proposals=[];reviews=[];p05={};p10={}
    model='gpt-5.6-sol'
    for origin in ['human','ai']:
        for i in range(4):
            uid=f'TEST_ONLY:{origin}:proposal:{i}'
            text=f'Synthetic {origin} project {i} measures marker {i+2} in {10+i} samples.'
            row={'proposal_uid':uid,'origin':origin,'call_id':'ncems_pooled','dataset':'NCEMS',
                 'source_sections':[{'section_id':'science','text':text}],'fixture_only':True}
            if origin=='ai':row.update(model=model,condition='G-independent',replicate_id=1,slot_index=i+1)
            proposals.append(row);p05[uid]=p05_payload(text,absent_hypothesis=i==0)
    for i in range(4):
        target=f'TEST_ONLY:human:proposal:{i}'
        for origin in ['human','ai']:
            for j in range(2):
                uid=f'TEST_ONLY:{origin}:review:{i}:{j}'
                text=f'Synthetic {origin} appraisal {j} of project {i}: the design uses {10+i} samples.'
                row={'review_uid':uid,'proposal_uid':target,'origin':origin,'call_id':'ncems_pooled',
                     'review_sections':[{'section_id':'merit','criterion_id':'merit','text':text}],
                     'criterion_scores':{'merit':j+2},'overall_score':j+2,'fixture_only':True}
                if origin=='ai':row.update(model=model,condition='R-independent',replicate_id=1,slot_index=j+1)
                reviews.append(row);p10[uid]=p10_payload(text,j)
    sources=plan_sources(proposals,reviews)
    return {'fixture_only':True,'proposals':proposals,'reviews':reviews,'sources':sources,
        'p05_payloads':p05,'p10_payloads':p10,
        'proposal_measurements':import_results(sources['P05'],p05,'P05'),
        'review_measurements':import_results(sources['P10'],p10,'P10')}
