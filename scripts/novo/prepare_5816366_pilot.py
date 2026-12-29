"""Reproduce the development-only, non-persona call pilot without sending API requests."""
from pathlib import Path
import json,re,statistics
from NOVO.config import load_config
from NOVO.provenance import write_json, canonical_hash, file_hash
from NOVO.novo_ingest import ingest
from NOVO.call_packets import validate_call_packet
from NOVO.review_focus import assign_focus_panels, FOCUS_CATALOG
from NOVO.cli import plan

root=Path(__file__).resolve().parents[2]
source=root/'data/NOVO-data/included-research_projects_investigator/2019_28_5816366.json'
document=json.loads(source.read_text());call=document['call'];cid=call['call_id']
base=root/'data/NOVO-data/prepared/pilot_5816366_sources'
guide_path=base/'call_guidelines.txt';guide=re.sub(r'\s+',' ',guide_path.read_text()).strip()
url='https://novonordiskfonden.dk/app/uploads/archive/Information-and-guidelines-for-applicants_PoC_20190813-v2.pdf'
assert 'August 26, 2019, 2 pm' in guide
sections=[{'section_id':k,'text':call[k]} for k in ['guideline_purpose','guideline_scope']]+[{'section_id':'official_guidelines','text':guide}]
def evidence(s,q):
 assert q in next(r['text'] for r in sections if r['section_id']==s),q
 return {'section_id':s,'quote':q}
criteria=[('team','Qualifications, commitment and ability of the project team; mark evidence unavailable if not supplied.'),
 ('originality','Significance and originality of the idea.'),('commercial','Commercial potential.'),
 ('ipr','IPR and legal situation of the underlying research; do not assume ownership or freedom to operate.'),
 ('development','The approach for further scientific and commercial development.')]
packet={'schema_version':'novo_call_packet_v1','call_id':cid,'checked':True,
 'validation_scope':'Agent source/format audit for development pilot, not external scientific adjudication',
 'source_sections':sections,'source_url':url,'source_pdf_sha256':file_hash(base/'call_guidelines.pdf'),
 'deadline':'2019-08-26','scientific_scope':call['guideline_purpose']+' '+call['guideline_scope'],
 'permitted_project_types':['Translational life-science proof of concept in biomedicine, medtech, industrial biotechnology or biotechnology; up to 12 months and DKK 1 million.'],
 'language':'English','required_sections':[
  {'section_id':'proposal_brief','heading':'Brief project description','max_characters':500,
   'instruction':'Specify the relevant medtech/biotech/pharma/industrial area. The 500-character brief cap is a development formatting choice, not a verified call limit.'},
  {'section_id':'proposal_text','heading':'Project description','max_characters':5000,
   'instruction':'Cover required scientific team expertise, available evidence versus evidence gaps, scientific/commercial feasibility and PoC activities, assumptions about IPR, scientific milestones, and commercialization vision. Do not invent credentials, successful preliminary experiments, owned IP or secured resources.'}],
 'length_limits':{'proposal_text_max_characters_including_spaces':5000,'proposal_brief_max_characters':500,
  'brief_policy_origin':'development-only common format; official brief limit not supplied','grant_months_max':12,'grant_dkk_max':1000000},
 'evaluation_criteria':[{'criterion_id':k,'description':v} for k,v in criteria],
 'score_scale':{'checked':False,'allowed_values':[],'reason':'Observed scores 1-6 do not establish direction/anchors; all pilot score fields must be null.'},
 'future_data_collection':'Future experiments/data collection may be proposed. Existing findings/IP/team credentials cannot be fabricated.',
 'evidence':{
  'scientific_scope':[evidence('guideline_scope',call['guideline_scope'])],
  'permitted_project_types':[evidence('guideline_purpose',call['guideline_purpose'])],
  'required_sections':[evidence('official_guidelines','Brief project description'),evidence('official_guidelines','Project description (maximum 5,000 characters including spaces)')],
  'length_limits':[evidence('official_guidelines','Project description (maximum 5,000 characters including spaces)')],
  'evaluation_criteria':[evidence('official_guidelines','Significance and originality of the idea'),evidence('official_guidelines','The suggested approach for further development')]}}
assert validate_call_packet(packet)['review_eligible']
reviews=[r for p in document['proposals'] for g in p['reviews'] for r in g['assessments']]
assert all(len(g['assessments'])==1 for p in document['proposals'] for g in p['reviews'])
assert all(p.get('proposal_text','').strip() and len(p['proposal_text'])>1000 for p in document['proposals'])
assert all(r.get('assessor_comment','').strip() and r['activity_type']=='Assessment' for r in reviews)
policy={'policy_id':'5816366_development_screen_v1','scope':'technical pilot only; external scientific eligibility and review-proposal linkage validation pending',
 'stage_policy_id':'sole_assessment_record_complete_or_submitted_v1','admissible_activity_statuses':['Complete','Submitted'],
 'scientific_proposals':{str(p['_id']):True for p in document['proposals']},
 'substantive_assessments':{r['review_id']:True for r in reviews},
 'screening_notes':['Main texts are substantive scientific/commercial PoC narratives; retain all 28 for provisional pilot N_c.',
 'All 83 nonempty assessments retained, including terse, Danish, repetitive or low-merit assessments; no quality-driven exclusions.',
 'At least one historical review may be mislinked: proposal 1188562 has liver fibrosis text and a tear-proteomics review. Preserve and flag for independent linkage audit; not the smoke-test target.']}
write_json(base/'call_packet.json',{cid:packet});write_json(base/'eligibility_policy.json',policy)
write_json(base/'call_split.json',{cid:{'family_id':'BII_PoC','split':'development'}})
cfg=json.loads((root/'configs/novo/pilot_v1.yaml').read_text())
cfg.update(run_id='novo_5816366_nonpersona_smoke_v1',analysis_version='pilot_5816366_v1',
 source_files=[str(source.relative_to(root))],replicate_count=1,
 eligibility_policy=str((base/'eligibility_policy.json').relative_to(root)),
 call_packet_manifest=str((base/'call_packet.json').relative_to(root)),
 call_split_manifest=str((base/'call_split.json').relative_to(root)),
 enabled_proposal_conditions=['G-independent','G-sequential-different'],
 enabled_review_conditions=['R-independent','R-focus-diverse'],
 source_manifest='data/NOVO-data/prepared/pilot_5816366_v1',
 pilot_dispatch={'proposal_slot_cap':3,'review_target_ids':['novo:proposal:1187693'],'selection_rule':'lowest stable proposal ID, independent of score/funding/scientific merit'},
 provider_settings={'gpt-6.2-astra':{'max_output_tokens':8192,'reasoning_effort':'medium'},
 'gemini-4-carbon':{'max_output_tokens':8192,'thinking_level':'medium'},
 'claude-fable-5-2':{'max_output_tokens':8192,'effort':'medium'}},
 provider_readiness={m:{'account_access_verified':False,'metadata_access_verified':True,'context_window_tokens':limit,
  'max_serialized_proposal_bytes':10000,'source':s} for m,limit,s in [
  ('gpt-6.2-astra',922000,'https://developers.openai.com/api/docs/models/gpt-6.2-astra'),
  ('gemini-4-carbon',1048576,'https://aistudio.google.com/docs/models/gemini-4-carbon'),
  ('claude-fable-5-2',1000000,'https://platform.claude.com/docs/en/models/fable-5-2/overview')]},
 runtime={'max_attempts_per_job':2,'per_attempt_timeout_seconds':240,'ambiguous_outcome_policy':'hold',
 'provider_concurrency':{'openai':2,'google':2,'anthropic':2},
 'budget_policy':{'max_jobs':36,'max_submissions':72,'token_budget':1000000,'timeout_seconds':1800}},
 review_format_policy='Write the substantive assessment in English, approximately 40-80 words, with strengths, limitations and uncertainty as warranted; this is a shared development length policy. Provide a brief rationale for each official criterion. Numeric scale/anchors are unverified: all criterion scores and overall_score must be null, with reasons. Do not infer unavailable CVs, figures, complete IP documents or attachments.',
 pilot_limitations=['Development smoke test; not a matched-count diversity result.',
 'Current model knowledge is not restricted to the 2019 deadline.',
 'Only title, brief and project text supplied to AI reviewers; historical reviewers may have seen additional CVs/figures/budgets.',
 'No numeric score inference without independently verified anchors.','No human expert validation is claimed.'])
path=root/'configs/novo/pilot_5816366_nonpersona_v1.yaml';path.write_text(json.dumps(cfg,indent=2)+'\n')
config=load_config(path);report=ingest(config)
# Uniform dossier limitations are made explicit in prompts, not filled with invented material.
prepared=Path(report['report_path']).parent
manifest=json.loads(json.dumps(report['records']))
for p in manifest['proposals']:
 p['admissible_dossier']['limitations']=['CVs, illustrations, supporting uploads and detailed budgets are not supplied in this pilot dossier.']
# A separate enriched manifest leaves ingested source artifacts immutable.
write_json(base/'pilot_manifest.json',{'calls':manifest['calls'],'proposals':manifest['proposals']})
focuses={k:FOCUS_CATALOG[k] for k in ['novelty','feasibility','domain_concern','measurement_validity','risk_benefit']}
focuses['domain_concern']='Commercial translation and the scientific/IP assumptions supporting a life-science proof of concept; do not invent legal evidence.'
cfg['review_focus_catalog']={cid:{'checked':True,'validation_scope':'development applicability audit','focuses':focuses,'allow_repeats':False}}
cfg['review_focus_assignments']=assign_focus_panels(manifest['proposals'],list(focuses),seed=5816366,call_id=cid)
cfg['source_manifest']=str((base/'pilot_manifest.json').relative_to(root))
path.write_text(json.dumps(cfg,indent=2)+'\n');config=load_config(path)
result=plan(config,dry_run=False)
write_json(root/'results-NOVO/pilot_5816366_2026-11-19/audits/preparation.json',{'source_sha256':file_hash(source),'counts':report['counts'],'plan':result,'limitations':cfg['pilot_limitations'],'source_url':url})
print(json.dumps({'config':str(path),'counts':report['counts'],'plan':result},indent=2))
