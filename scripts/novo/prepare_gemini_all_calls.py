"""Freeze the authorized 56-call study; preparation is strictly offline."""
from pathlib import Path
import copy,json,statistics,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from NOVO.artifacts import atomic_json,read_json,file_digest
from NOVO.config import load_config
from NOVO.novo_ingest import ingest,human_measurement_sources
from NOVO.call_packets import validate_call_packet
from NOVO.proposal_generation import planning_report as proposals
from NOVO.review_generation import planning_report as reviews
from NOVO.measurement_jobs import planning_report as measurements
from NOVO.cli import plan,measure,open_run,preflight

DEST=ROOT/'data/NOVO-data/prepared/gemini_all_calls_20261120_v1'
CHECKS=ROOT/'data/NOVO-data/prepared/local_request_checks_v2'
TRIAL=lambda cid:f'novo_{cid}_gemini_primary_20261120_v1'

def save(path,data):atomic_json(path,data)
def configure(cid,stage,records_path):
 cfg=load_config(ROOT/'configs/novo/defaults_v2.yaml')
 cfg.update(analysis_version='gemini_all_calls_20261120_v1',replicate_count=1,
  eligibility_policy=str(CHECKS/'eligibility_policy.json'),call_packet_manifest=str(DEST/'call_packets.json'),
  source_manifest=str(records_path),run_id=TRIAL(cid) if stage=='generation' else f'novo_{cid}_{stage}_20261120_v1',
  source_files=[str(PATHS[cid].relative_to(ROOT))])
 cfg['runtime']={'max_attempts_per_job':1,'per_attempt_timeout_seconds':900,'ambiguous_outcome_policy':'hold',
  'provider_concurrency':{'google':1},'budget_policy':None}
 cfg['analysis']['sequential_comparison']['cap']=None
 cfg['study_format_policy']={'approved':'2026-11-20','scope_source':'archive purpose/scope',
  'format_and_criteria':'study-defined, not verified historical call requirements','numeric_scores':False,
  'length':'within-call median original main proposal text / merged human review text; soft +/-20% target',
  'call_family_inference':'not yet frozen; no multi-call confirmatory inference from this launch'}
 for model in ['gemini-3.8-flash','gemini-4-carbon']:
  cfg['provider_readiness'][model].update(account_access_verified=True,
   access_evidence='Same-account accepted pilot outputs and provider_metadata.json; new memory contract gated separately.')
 cfg['review_focus_catalog']=str(CHECKS/'review_focus_catalog.json')
 cfg['review_focus_assignments']=str(CHECKS/'review_focus_assignments.json')
 if stage!='generation':cfg['storage_trial_id']=TRIAL(cid)
 return cfg

def freeze_budget(cfg,jobs):
 total=0
 for j in jobs:
  r=j['request'];bound=r['input_token_bound']+r['max_output_tokens']
  if j['condition']=='G-sequential-different':bound+=min(20,len(j['dependencies']))*(3*6000+32)
  if bound>cfg['provider_readiness'][j['model']]['context_window_tokens']:raise ValueError('Context overflow')
  total+=bound
 cfg['runtime']['budget_policy']={'max_jobs':len(jobs),'max_submissions':len(jobs),'token_budget':total,'timeout_seconds':172800}

PATHS={}
def main():
 DEST.mkdir(exist_ok=True)
 paths=sorted(p for d in (ROOT/'data/NOVO-data').glob('*included*-research_projects_investigator') for p in d.glob('*.json'))
 docs={}
 for p in paths:
  d=read_json(p);cid=str(d['call']['call_id'])
  if cid=='5816366':continue
  if cid in docs:raise ValueError('Duplicate call')
  docs[cid]=d;PATHS[cid]=p
 old_sources=read_json(CHECKS/'human_source_records.json');packets={};lengths={}
 supplements=read_json(DEST/'scope_supplements.json')
 for cid,d in docs.items():
  c=d['call'];scope='\n\n'.join(c[k] for k in ['guideline_purpose','guideline_scope'] if c.get(k))
  scope_provenance='supplied archive purpose/scope'
  if not scope.strip() and cid=='5842539':
   scope=c['guideline_eligibility'].split('***The research project/ application must')[0]
   scope_provenance='Scientific collaboration and clinical diabetes scope in archive guideline_eligibility'
  if not scope.strip() and cid in supplements:
   scope=supplements[cid]['scientific_scope'];scope_provenance=supplements[cid]
  if not scope.strip():raise ValueError('Missing scientific scope: '+cid)
  pwords=round(statistics.median(len(p['proposal_text'].split()) for p in d['proposals']))
  rwords=round(statistics.median(sum(len(s['text'].split()) for s in r['sections']) for r in old_sources if r['call_id']==cid and r['entity_kind']=='review'))
  lengths[cid]={'proposal_main_text_median_words':pwords,'merged_review_median_words':rwords}
  protocol=(f'User-approved study protocol: write in English. Produce one full scientific research proposal, organized naturally within a Scientific proposal section, with a separate title. '
   f'Target {round(pwords*.8)}–{round(pwords*1.2)} words in the main scientific text (human median {pwords}); this is a soft study target, not a historical call limit. '
   f'Assess scientific importance and contribution, originality of the proposed approach, methodological validity, and feasibility of the scientific work. '
   f'Review text target {round(rwords*.8)}–{round(rwords*1.2)} words (human median {rwords}); free-form material strengths and weaknesses, no forced checklist. '
   'These formatting, language, length and evaluation rules are study-defined; historical numeric scoring anchors are unavailable. Return null numeric scores.')
  criteria=[{'criterion_id':key,'description':description,'provenance':'study_defined'} for key,description in [
   ('scientific_contribution','Scientific importance and intended contribution'),('originality','Originality of the proposed question or approach, without inventing literature'),
   ('methodological_validity','Validity of the proposed methods, data/materials and evaluation'),('scientific_feasibility','Feasibility of the proposed scientific work, excluding missing personal credentials')]]
  archive={'section_id':'archive_scientific_scope','text':scope};study={'section_id':'approved_study_protocol','text':protocol}
  packets[cid]={'schema_version':'novo_call_packet_v1','call_id':cid,'checked':True,'scientific_scope':scope,
   'permitted_project_types':['Scientific research projects within the supplied archive scope'],
   'language':'en','required_sections':[{'section_id':'scientific_proposal','heading':'Scientific proposal'}],
   'length_limits':{'target_min_words':round(pwords*.8),'target_max_words':round(pwords*1.2),'hard_limit':False,'provenance':'study_defined_human_main_text_median','memory_summary_serialization_rule':read_json(ROOT/'configs/novo/defaults_v2.yaml')['proposal_memory_quote_instruction']},
   'evaluation_criteria':criteria,'score_scale':{'checked':False},'source_sections':[archive,study],
   'instruction_provenance':{'scientific_scope':scope_provenance,'format_language_length_and_evaluation':'user-approved study rules; NOT verified historical call instructions','numeric_score_scale':'unavailable'},
   'evidence':{key:[{'section_id':archive['section_id'] if key in ['scientific_scope','permitted_project_types'] else study['section_id'],
                     'quote':scope if key in ['scientific_scope','permitted_project_types'] else protocol}]
               for key in ['scientific_scope','permitted_project_types','required_sections','length_limits','evaluation_criteria']}}
  assert validate_call_packet(packets[cid])['review_eligible']
 save(DEST/'call_packets.json',packets);save(DEST/'length_targets.json',lengths)
 cfg=configure(next(iter(docs)),'generation',DEST/'all_source_bundle.json')
 cfg.update(source_root=str(ROOT/'data/NOVO-data'),source_files=[str(p.relative_to(ROOT)) for p in PATHS.values()])
 normalized=ingest(cfg)['records'];save(DEST/'human_source_records.json',human_measurement_sources(normalized))
 all_sources=read_json(DEST/'human_source_records.json');inventory=[]
 for cid in sorted(docs):
  folder=DEST/cid;folder.mkdir(exist_ok=True)
  bundle={key:[r for r in normalized[key] if str(r['call_id'])==cid] for key in ['calls','proposals']}
  save(folder/'source_bundle.json',bundle)
  sources=[r for r in all_sources if r['call_id']==cid];save(folder/'human_sources.json',sources)
  p05=[r for r in sources if r['entity_kind']=='proposal'];save(folder/'human_p05_inputs.json',p05)
  gen=configure(cid,'generation',folder/'source_bundle.json');rw=lengths[cid]['merged_review_median_words']
  gen['review_format_policy']=f'Write one free-form scientific review in English. Soft study target: {round(rw*.8)}–{round(rw*1.2)} words, matched to this call’s human review median. Select material strengths, weaknesses and uncertainties. No required criterion headings. The evaluation criteria are study-defined, not verified historical rubric criteria. Numeric anchors are unavailable: return null scores and fixed unverified_call_scale codes. Exclude missing-CV and applicant-identity boilerplate from the assessment.'
  reports=[proposals(gen,bundle),reviews(gen,bundle)];blocked=[x for r in reports for x in r['blocked']]
  if blocked:raise ValueError({'call':cid,'blocked':blocked[:3]})
  jobs=[j for r in reports for j in r['jobs']];freeze_budget(gen,jobs)
  save(folder/'generation_config.json',gen)
  g=plan(gen,folder/'source_bundle.json',dry_run=False)
  p5=configure(cid,'human_p05',folder/'human_p05_inputs.json')
  report=measurements(p5,'extract-components',p05)
  if report['blocked']:raise ValueError(report['blocked'])
  freeze_budget(p5,report['jobs']);save(folder/'human_p05_config.json',p5)
  m=measure(p5,'extract-components',folder/'human_p05_inputs.json',dry_run=False)
  for run in [g,m]:
   store=open_run(run['run_dir']);check=preflight(store,require_context=True);store.close()
   if not check['valid']:raise ValueError(check['errors'])
  inventory.append({'call_id':cid,'generation':g,'human_p05':m,'source_folder':str(folder),'native_proposals':len(p05),
                    'human_reviews':sum(r['entity_kind']=='review' for r in sources)})
  print(json.dumps({'prepared':cid,'generation_jobs':len(jobs),'human_p05':len(p05)}),flush=True)
 manifest={'schema_version':'novo_all_calls_launch_v1','calls':inventory,'existing_call_5816366':'retained; not regenerated',
  'authorized_scope':'56 remaining calls; Gemini Carbon generation, Flash P05/P10; non-persona conditions; study format approved 2026-11-20',
  'generation_gate':'inspect two current P01 outputs and memory summaries before bulk generation',
  'human_extraction_gate':'four existing Flash pilot outputs passed source/schema checks; not expert validation',
  'defaults_hash':file_digest(ROOT/'configs/novo/defaults_v2.yaml')}
 save(DEST/'launch_manifest.json',manifest)
 print(json.dumps({'calls':len(inventory),'generation_jobs':sum(x['generation']['scheduled_jobs'] for x in inventory),'human_p05_jobs':sum(x['human_p05']['scheduled_jobs'] for x in inventory)}))

if __name__=='__main__':main()
