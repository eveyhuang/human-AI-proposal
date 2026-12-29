"""Offline intake, merged-review provenance, focus assignments and wire-size audit.

No provider client is constructed. Generation previews with unresolved call rules
are expressly not dispatchable; P10 awaits actual P05 component artifacts.
"""
from pathlib import Path
import copy,hashlib,json,statistics,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from NOVO.config import load_config
from NOVO.novo_ingest import ingest,human_measurement_sources
from NOVO.call_packets import candidate_packet
from NOVO.review_focus import assign_focus_panels,FOCUS_CATALOG
from NOVO.proposal_generation import _request,build_request
from NOVO.measurement_jobs import planning_report as measure
from NOVO.gemini_batch import payload,uses_batch
from NOVO.ai_models_interface import validate_request
from NOVO.artifacts import canonical_json
from NOVO.provenance import canonical_hash
from NOVO.prompt_templates import PromptManager
from google.genai import types

DEST=ROOT/'data/NOVO-data/prepared/local_request_checks_v2'

def save(name,value):
 p=DEST/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n')

def main():
 cfg=load_config(ROOT/'configs/novo/defaults_v2.yaml');base_root=ROOT/'prompts/novo/v9'
 cfg.update(prompt_root=str(ROOT/'prompts/novo/v9_cost_cleanup'),run_id='offline-local-request-checks',analysis_version='local_request_checks_ingest_v2',replicate_count=1)
 paths=sorted(p for d in (ROOT/'data/NOVO-data').glob('*included*-research_projects_investigator') for p in d.glob('*.json'))
 docs=[(p,json.loads(p.read_text())) for p in paths];docs=[(p,d) for p,d in docs if str(d['call']['call_id'])!='5816366']
 assert len({str(d['call']['call_id']) for _,d in docs})==len(docs),'Duplicate call IDs'
 policy={'policy_id':'included_source_cohort_merge_v2','stage_policy_id':'merge_included_same_reviewer_proposal_v1',
         'merge_review_versions':True,'admissible_activity_statuses':['Complete','Submitted','Historic'],
         'scientific_proposals':{},'substantive_assessments':{},
         'scope':'Retain the supplied included cohort including Historic records; status labels do not establish chronology. No merit/quality filtering or expert-validation assertion.'}
 packets={};instructions=[]
 for path,d in docs:
  c=d['call'];cid=str(c['call_id']);packets[cid]=candidate_packet(c)
  instructions.append({'call_id':cid,'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
   'source_scope_present':bool(c.get('guideline_purpose') and c.get('guideline_scope')),
   'scope_source_fields':['guideline_purpose','guideline_scope'],
   'unverified_fields':['required_sections','proposal_length_limits','review_criteria','score_scale','output_language'],
   'retrieved_description_status':c.get('call_description_fetch_status'),
   'guideline_length_chars_is_document_length_not_proposal_limit':True,'launch_ready':False})
  for p in d['proposals']:
   policy['scientific_proposals'][str(p['_id'])]=bool(p.get('proposal_text','').strip())
   for g in p['reviews']:
    for a in g['assessments']:policy['substantive_assessments'][str(a['review_id'])]=bool(a.get('assessor_comment','').strip())
 save('eligibility_policy.json',policy);save('call_packets_candidate.json',packets);save('call_instruction_checks.json',instructions)
 cfg.update(source_files=[str(p.relative_to(ROOT)) for p,_ in docs],eligibility_policy=str(DEST/'eligibility_policy.json'),call_packet_manifest=str(DEST/'call_packets_candidate.json'))
 normalized=ingest(cfg)['records']
 selected={r['assessment_uid']:r for r in normalized['selected_assessments']}
 proposals={r['proposal_uid']:r for r in normalized['proposals']}
 call_docs={str(d['call']['call_id']):d for _,d in docs}
 catalogs={};assignments=[]
 definitions={
  'novelty':'Novelty of the proposed scientific question or approach, without inventing prior literature.',
  'feasibility':'Feasibility of the proposed methods and required resources; do not infer missing credentials are weaknesses.',
  'generalizability':'Boundaries within which the proposed conclusions would hold; assess transfer only where relevant.',
  'reproducibility':'Transparency and reproducibility of the proposed experimental, computational or theoretical work.',
  'measurement_validity':'Validity of measurements, models or inferential reasoning actually proposed; do not demand experiments from a theoretical study.'}
 for cid in sorted(call_docs):
  catalogs[cid]={'checked':True,'allow_repeats':True,'focuses':definitions,
                'scope':'General scientific evaluation priorities, not claims about the official call rubric.',
                'applicability_evidence':{'source_fields':['guideline_purpose','guideline_scope'],'call_packet_hash':canonical_hash(packets[cid])}}
  targets=[{'proposal_uid':p['proposal_uid'],'R_ci':p['R_ci']} for p in proposals.values() if p['call_id']==cid]
  assignments.extend(assign_focus_panels(targets,list(definitions),seed=20261120,allow_repeats=True,call_id=cid))
 save('review_focus_catalog.json',catalogs);save('review_focus_assignments.json',{'assignments':assignments})
 focus={(a['call_id'],a['proposal_uid'],a['slot_id']):a['focus_id'] for a in assignments}
 cfg.update(review_focus_catalog=catalogs,review_focus_assignments=assignments)
 audited=[];savings=[];partitions={};current={};budgets={};source_records=[]
 def audit(req,cid,stage,count=1,status='source_ready_format_only'):
  validate_request(req)
  job={'model':req['model'],'task':req['task'],'condition':stage}
  route='google_batch' if uses_batch(cfg,job) else 'standard'
  b=len(req['prompt'].encode());cap=cfg['provider_readiness'][req['model']]['context_window_tokens']
  valid=b+req['max_output_tokens']<=cap
  wirebytes=None
  if route=='google_batch':
   wire=payload(req,'k'*64);types.InlinedRequest.model_validate(wire)
   wirebytes=len(canonical_json(wire).encode())
   key=(cid,req['model'],stage);current.setdefault(key,[0,2])
   for _ in range(count):
    if current[key][1]+wirebytes+1>18_000_000:
     partitions.setdefault(key,[]).append(current[key]);current[key]=[0,2]
    current[key][0]+=1;current[key][1]+=wirebytes+1
  record={'call_id':cid,'stage':stage,'logical_requests':count,'prompt_hash':req['prompt_hash'],
          'prompt_bytes':b,'output_token_limit':req['max_output_tokens'],'conservative_input_plus_output':b+req['max_output_tokens'],
          'context_capacity':cap,'fits_conservative_context':valid,'route':route,'sdk_batch_schema_valid':route=='google_batch',
          'wire_bytes':wirebytes,'status':status}
  audited.append(record)
  budgets.setdefault(cid,{}).setdefault(stage,{'max_submissions':0,'reserved_token_upper_bound':0})
  budgets[cid][stage]['max_submissions']+=count;budgets[cid][stage]['reserved_token_upper_bound']+=count*(b+req['max_output_tokens'])
  original=PromptManager(base_root).render(req['prompt_id'],req['_payload'])
  savings.append({'stage':stage,'logical_requests':count,'before_bytes':len(original['prompt'].encode()),'after_bytes':b})
 for cid,d in sorted(call_docs.items()):
  c=d['call'];n=len(d['proposals'])
  visible={'scientific_scope':c.get('guideline_purpose','')+'\n'+c.get('guideline_scope',''),
           'permitted_project_types':'UNRESOLVED_CALL_INSTRUCTION','language':'UNRESOLVED_CALL_INSTRUCTION',
           'evaluation_criteria':[],'score_scale':None}
  proposal_payload={'CALL_PACKET':visible,'BACKGROUND_PACKET_OR_EMPTY':'','OUTPUT_LANGUAGE':'UNRESOLVED_CALL_INSTRUCTION',
                    'PROPOSAL_FORMAT_AND_LENGTH_RULES':{'status':'UNRESOLVED_CALL_INSTRUCTION'}}
  req=_request(cfg,'gemini-4-carbon','proposal','P01',proposal_payload,memory_policy=cfg['proposal_memory_policy'])
  audit(req,cid,'G-independent',n,'candidate_preview_missing_checked_call_rules')
  # Size bound only: unseen generated memory text cannot be validated locally.
  history_bound=min(20,max(0,n-1))*(3*cfg['proposal_memory_policy']['max_serialized_bytes']+32)
  budgets[cid]['G-sequential-different']={'max_submissions':n,'reserved_token_upper_bound':n*(len(req['prompt'].encode())+req['max_output_tokens']+history_bound+8000),
     'status':'provisional_max_history_plus_8000_byte_instruction_allowance; rebuild_exact_requests_before_dispatch'}
 for p in proposals.values():
  cid=p['call_id'];sections=p['admissible_dossier']['sections']
  source={'record_id':p['proposal_uid'],'proposal_uid':p['proposal_uid'],'call_id':cid,'sections':sections,'origin':'human','entity_kind':'proposal'}
  source_records.append(source)
  report=measure(cfg,'extract-components',[source]);assert not report['blocked'],report['blocked']
  req=build_request(report['jobs'][0],{});audit(req,cid,'extract-components')
  c=call_docs[cid]['call'];visible={'scientific_scope':c.get('guideline_purpose','')+'\n'+c.get('guideline_scope',''),
           'evaluation_criteria':[],'score_scale':None,'criteria_status':'UNRESOLVED_CALL_INSTRUCTION'}
  common={'CALL_PACKET':visible,'PROPOSAL_DOSSIER':{'sections':sections},
          'REVIEW_FORMAT_POLICY':'UNRESOLVED_FROZEN_CALL_REVIEW_FORMAT'}
  req=_request(cfg,'gemini-4-carbon','review','P08',common,criterion_ids=[],allowed_scores=[])
  audit(req,cid,'R-independent',p['R_ci'],'candidate_preview_missing_checked_call_rules')
  for slot in range(1,p['R_ci']+1):
   role=focus[(cid,p['proposal_uid'],slot)]
   req=_request(cfg,'gemini-4-carbon','review','P13',{**common,'FOCUS_NAME_AND_OPERATIONAL_DEFINITION':{'name':role,'operational_definition':definitions[role]}},criterion_ids=[],allowed_scores=[])
   audit(req,cid,'R-focus-diverse',1,'candidate_preview_missing_checked_call_rules')
 source_records=human_measurement_sources(normalized)
 save('human_source_records.json',source_records)
 merged=[r for r in selected.values() if r.get('merged_from')]
 save('merged_review_provenance.json',merged)
 save('request_checks.json',audited)
 parts=[]
 for key,partial in current.items():
  for count,b in partitions.get(key,[])+[partial]:parts.append({'call_id':key[0],'model':key[1],'stage':key[2],'requests':count,'wire_bytes_upper_bound':b})
 save('batch_partitions.json',parts)
 save('provisional_budgets.json',{'live_frozen':False,'reason':'Generation call instructions and actual future P05/P10 outputs unresolved; revalidate before freeze.','by_call':budgets})
 totals={}
 for row in audited:
  st=row['stage'];totals.setdefault(st,{'logical_requests':0,'unique_previews':0,'max_prompt_bytes':0,'context_failures':0})
  x=totals[st];x['logical_requests']+=row['logical_requests'];x['unique_previews']+=1;x['max_prompt_bytes']=max(x['max_prompt_bytes'],row['prompt_bytes']);x['context_failures']+=int(not row['fits_conservative_context'])
 for st,x in totals.items():
  group=[r for r in savings if r['stage']==st];before=sum(r['logical_requests']*r['before_bytes'] for r in group);after=sum(r['logical_requests']*r['after_bytes'] for r in group)
  x['prompt_byte_reduction_fraction']=1-after/before if before else 0
 summary={'offline_only':True,'live_ready':False,'calls':len(docs),'source_files_unchanged':True,
          'prompt_root':cfg['prompt_root'],'memory_policy':cfg['proposal_memory_policy'],'stages':totals,
          'merged_reviewer_groups':len(merged),'merged_score_conflicts':sum(r['score_conflict'] for r in merged),
          'human_review_records':sum(r['entity_kind']=='review' for r in source_records),'human_proposal_records':sum(r['entity_kind']=='proposal' for r in source_records),
          'max_batch_bytes':max(r['wire_bytes_upper_bound'] for r in parts),'batch_partitions':len(parts),
          'P10_status':'All remaining-call requests deferred: accepted P05 component records do not yet exist; schema/routing/context guards tested offline.',
          'blocked_call_packets':len(instructions),'remaining_gaps':['checked_call_rules_and_review_format','frozen_call_family_split','actual_future_generated_text_and_P05_for_downstream_checks','final_budgets_and_bounded_provider_schema_check'],
          'base_bundle_source_hashes':json.loads((ROOT/'prompts/novo/v9_cost_cleanup/prompt_manifest.json').read_text())['source_bundle_hashes']}
 save('summary.json',summary);print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
