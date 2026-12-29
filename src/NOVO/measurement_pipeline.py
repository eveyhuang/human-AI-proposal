"""Per-record embedding artifacts and explicit external-validation interchange."""
import copy
import json
import math
from pathlib import Path
from .provenance import canonical_hash, write_json, write_jsonl, read_records

LINKAGE_FIELDS=('record_id','proposal_uid','review_uid','target_id','call_id','call_uid','call_family_uid',
                'origin','model','condition','replicate_id','component','representation','extraction_version',
                'panel_id','slot_index','eligible','eligibility_reason','R_ci','N_c','sample_uid','entity_kind','family_id','stance',
                'source_uid','target_uid','task','replicate','dataset','cohort','raw_source_hash')


def _source_hash(record):
    sections=record.get('source_sections')
    if not isinstance(sections,list) or not sections or any(not isinstance(s.get('section_id'),str) or not isinstance(s.get('text'),str) for s in sections):
        raise ValueError('Immutable source_sections are required for embedding provenance')
    if len({s['section_id'] for s in sections})!=len(sections):raise ValueError('Duplicate source section IDs')
    value=canonical_hash(sections)
    if record.get('source_hash') and record['source_hash']!=value:raise ValueError('Source hash mismatch')
    return value


def _validate_representation(record,require_external):
    if not record.get('record_id') or not record.get('component') or not record.get('representation'):
        raise ValueError('Record/component/representation identity is required')
    if not record.get('extraction_version'):raise ValueError('Explicit extraction/source version is required')
    text=record.get('text')
    if text is None:
        if record.get('component_status') not in {'not_stated','not_applicable','explicitly_absent','unresolved'}:
            raise ValueError('Missing text needs an explicit component status')
        return
    if not isinstance(text,str) or not text.strip():raise ValueError('Empty scientific text must have explicit missing status')
    verification=record.get('verification',{})
    from .measurement_acceptance import accepted
    if accepted(record) and record['representation'] in {'scientific_abstract_v1','extracted_provisional','appraisal_provisional'}:
        return  # User-authorized provisional analysis; validation flags remain truthful.
    if record['representation']=='scientific_abstract_v1' and verification.get('abstract_valid') is False:
        raise ValueError('Abstract failed its own validation; valid components do not authorize abstract embedding')
    if record['representation']=='original_scientific' and record['component']=='whole':
        if text!='\n\n'.join(s['text'] for s in record['source_sections']):
            raise ValueError('Original whole representation must exactly concatenate immutable source sections')
    else:
        if verification.get('structural_valid') is not True:raise ValueError('Representation lacks source/schema validation')
        if require_external and (verification.get('scientific_validation')!='validated' or not record.get('external_validation')):
            raise ValueError('Scientific representation requires an external validation import')
        if record['representation']=='verified_neutral' and record['component']=='whole' and verification.get('coverage_validated') is not True:
            raise ValueError('Whole neutral narrative needs external coverage/relationship validation')
    if record.get('external_validation'):
        evidence=record['external_validation']
        core={k:v for k,v in record.items() if k not in {'verification','external_validation'}}
        if evidence.get('artifact_hash')!=canonical_hash(core):raise ValueError('Scientific artifact changed after external validation')


def embed_records(records,encoder,cache_root,*,content_tokens=448,overlap=64,require_scientific_validation=False,manifest_path=None):
    """Cache one vector per text; no cross-call/global pairwise matrix is built.

`records` may be an iterator. Invalid records are returned as blocked; absent
components remain explicit null-vector rows, never sentinel-text embeddings.
Pass a pinned encoder in production; tests may inject a declared test encoder.
"""
    root=Path(cache_root);rows=[];blocked=[]
    descriptor=encoder.descriptor() if callable(getattr(encoder,'descriptor',None)) else None
    if descriptor is not None:
        required=('model_id','encoder_revision','tokenizer_revision','pooling','special_token_policy',
                  'hidden_layer','normalization','input_policy','chunk_policy','encoder_key')
        if not isinstance(descriptor,dict) or any(not descriptor.get(k) for k in required):
            raise ValueError('Incomplete explicit encoder descriptor')
        descriptor=copy.deepcopy(descriptor)
    for record in records:
        try:
            source_hash=_source_hash(record);_validate_representation(record,require_scientific_validation)
            identity={'schema_version':'novo_embedding_identity_v1','model_id':encoder.model_id,
                'encoder_revision':encoder.encoder_revision,'tokenizer_revision':encoder.tokenizer_revision,
                'source_hash':source_hash,'text_hash':canonical_hash(record.get('text')),
                'representation':record['representation'],'component':record['component'],
                'extraction_version':record['extraction_version'],'content_tokens':content_tokens,'overlap':overlap,
                'hidden_layer':'last','special_token_policy':'content_only','pooling':'assigned_token_weighted_mean_l2'}
            if descriptor is not None:
                identity.update(schema_version='study_embedding_identity_v2',encoder_descriptor=descriptor,
                    descriptor_hash=canonical_hash(descriptor),pooling=descriptor['pooling'],
                    special_token_policy=descriptor['special_token_policy'],hidden_layer=descriptor['hidden_layer'])
            if record.get('verification',{}).get('acceptance_policy'):
                identity['acceptance_policy']=record['verification']['acceptance_policy']
                identity['acceptance_version']=record['verification'].get('acceptance_version')
            if record.get('measurement_hash'):
                identity['measurement_hash']=record['measurement_hash']
            if record.get('measurement_provenance'):
                identity['measurement_provenance_hash']=canonical_hash(record['measurement_provenance'])
            key=canonical_hash(identity);path=root/key[:2]/(key+'.json')
            if path.exists():
                artifact=json.loads(path.read_text())
                if artifact.get('identity')!=identity or artifact.get('content_hash')!=canonical_hash(artifact.get('embedding')):
                    raise ValueError('Embedding cache integrity failure')
                embedded=artifact['embedding']
            elif record.get('text') is None:
                embedded={'vector':None,'token_count':0,'chunks':[],'status':'missing_component'}
                write_json(path,{'identity':identity,'embedding':embedded,'content_hash':canonical_hash(embedded)})
            else:
                embedded=encoder.embed(record['text'],representation=record['representation'],extraction_version=record['extraction_version'],
                    component=record['component'],content_tokens=content_tokens,overlap=overlap)
                vector=embedded.get('vector')
                if embedded.get('status')!='complete' or not isinstance(vector,list) or not vector or any(not math.isfinite(v) for v in vector):
                    raise ValueError('Encoder did not return a complete finite scientific vector')
                if abs(sum(v*v for v in vector)-1)>1e-5:raise ValueError('Embedding vector is not unit normalized')
                if sum(c['assigned_count'] for c in embedded.get('chunks',[]))!=embedded.get('token_count'):
                    raise ValueError('Embedding trace does not cover every source token once')
                write_json(path,{'identity':identity,'embedding':embedded,'content_hash':canonical_hash(embedded)})
            if record.get('text') is not None:
                vector=embedded.get('vector')
                if embedded.get('status')!='complete' or not isinstance(vector,list) or not vector or any(type(v) not in (int,float) or not math.isfinite(v) for v in vector):
                    raise ValueError('Cached or fresh embedding must be a complete finite vector')
                if abs(sum(v*v for v in vector)-1)>1e-5:
                    raise ValueError('Cached or fresh embedding is not unit normalized')
                if sum(c['assigned_count'] for c in embedded.get('chunks',[]))!=embedded.get('token_count'):
                    raise ValueError('Cached or fresh trace does not cover source tokens')
            row={k:record[k] for k in LINKAGE_FIELDS if k in record}
            row.update(source_hash=source_hash,cache_key=key,cache_path=str(path.resolve()),vector=embedded['vector'],
                token_count=embedded['token_count'],status=embedded['status'],component_status=record.get('component_status'),
                verification=record.get('verification',{}),external_validation=record.get('external_validation'))
            row['sample_uid']=record.get('sample_uid',record.get('review_uid',record.get('proposal_uid',record['record_id'])))
            row['entity_kind']=record.get('entity_kind','review' if record.get('review_uid') else 'proposal')
            row['family_id']=record.get('family_id',record.get('call_family_uid'))
            row['stance']=record.get('stance','whole')
            row['presence_status']='present' if record.get('text') is not None else {'not_stated':'absent','explicitly_absent':'absent','not_applicable':'not_applicable','unresolved':'unresolved'}[record['component_status']]
            row['presence_state']=row['presence_status']
            verification=record.get('verification',{})
            source_only=record['representation']=='original_scientific' and record['component']=='whole'
            row['audited']=bool(record.get('source_audited') is True if source_only else verification.get('scientific_validation')=='validated' and record.get('external_validation'))
            row['provenance']={k:identity[k] for k in ('model_id','encoder_revision','tokenizer_revision','pooling','extraction_version','source_hash','content_tokens','overlap','special_token_policy','hidden_layer')}
            row['provenance']['vector_hash']=canonical_hash(embedded['vector'])
            for field in ('measurement_hash','measurement_provenance_hash'):
                if field in identity:row['provenance'][field]=identity[field]
            if descriptor is not None:
                row['encoder_key']=descriptor['encoder_key']
                row['provenance'].update(encoder_descriptor=descriptor,descriptor_hash=identity['descriptor_hash'],
                    adapter_id=descriptor.get('adapter_id'),adapter_revision=descriptor.get('adapter_revision'),
                    input_policy=descriptor['input_policy'],normalization=descriptor['normalization'])
            rows.append(row)
        except (ValueError,KeyError,TypeError) as exc:blocked.append({'record_id':record.get('record_id'),'component':record.get('component'),'reason':str(exc)})
    report={'schema_version':'novo_embedding_manifest_v1','records':rows,'blocked':blocked,
            'scientific_validation_required':require_scientific_validation,'manifest_hash':canonical_hash(rows)}
    if manifest_path:write_json(manifest_path,report)
    return report


def export_validation_packets(records,output_dir):
    """Export source-grounded packets and blank expert decisions without origin labels."""
    output=Path(output_dir);packets=[];linkage=[];seen=set()
    for record in records:
        if not record.get('record_id') or record['record_id'] in seen:raise ValueError('Validation targets need unique stable record_id values')
        seen.add(record['record_id'])
        core={k:v for k,v in record.items() if k not in {'verification','external_validation'}}
        artifact_hash=canonical_hash(core);packet_id='validation-'+artifact_hash[:24]
        visible={k:record[k] for k in ('source_sections','component','representation','text','component_record','audit_record','components','aims','links','claims','items','whole_scientific_text') if k in record}
        packets.append({'packet_id':packet_id,'scientific_material':visible,'decision':None,'coverage_validated':None,'reason':None,'reviewer_id':None})
        linkage.append({'packet_id':packet_id,'record_id':record['record_id'],'artifact_hash':artifact_hash})
    write_jsonl(output/'packets.jsonl',packets);write_jsonl(output/'restricted_linkage.jsonl',linkage)
    return {'packets':str((output/'packets.jsonl').resolve()),'linkage':str((output/'restricted_linkage.jsonl').resolve()),'count':len(packets)}


def import_validation_decisions(records,decisions,linkage,*,validation_version):
    """An explicit external import sets scientific status; API output cannot do so."""
    if not validation_version:raise ValueError('External validation version is required')
    if isinstance(decisions,(str,Path)):decisions=read_records(decisions)
    if isinstance(linkage,(str,Path)):linkage=read_records(linkage)
    mapping={r['packet_id']:r for r in linkage};by_record={};seen=set()
    for decision in decisions:
        pid=decision.get('packet_id')
        if pid in seen or pid not in mapping:raise ValueError('Unknown/duplicate external validation packet')
        seen.add(pid)
        if decision.get('decision') not in {'validated','rejected','unresolved'} or not decision.get('reviewer_id') or not decision.get('reason'):
            raise ValueError('External decisions require reviewer, reason and explicit status')
        if type(decision.get('coverage_validated')) is not bool:raise ValueError('Explicit coverage decision required')
        by_record[mapping[pid]['record_id']]=(decision,mapping[pid])
    result=[]
    for original in records:
        record=copy.deepcopy(original)
        if record['record_id'] in by_record:
            decision,identity=by_record[record['record_id']]
            core={k:v for k,v in record.items() if k not in {'verification','external_validation'}}
            if canonical_hash(core)!=identity['artifact_hash']:raise ValueError('Validation artifact changed since export')
            if record.get('verification',{}).get('structural_valid') is not True:raise ValueError('Scientific validation cannot bypass failed source/schema checks')
            record['verification'].update(scientific_validation=decision['decision'],coverage_validated=decision['coverage_validated'])
            record['external_validation']={'validation_version':validation_version,'packet_id':identity['packet_id'],
                'artifact_hash':identity['artifact_hash'],'decision_hash':canonical_hash(decision),'reviewer_id':decision['reviewer_id']}
        result.append(record)
    return result
