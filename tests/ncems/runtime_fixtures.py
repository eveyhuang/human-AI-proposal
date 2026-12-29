"""Synthetic-only scheduling fixtures. No provider credentials or scientific data."""
from pathlib import Path
from NOVO.proposal_memory import POLICY
ROOT=Path(__file__).resolve().parents[2]
def config(run_id='synthetic-runtime'):
 return {'study':'NCEMS','run_id':run_id,'project_root':str(ROOT),'prompt_root':str(ROOT/'prompts/ncems/v2_sequential_reviews'),
 'models':['gpt-5.6-sol','claude-opus-5-5','gemini-4-carbon'],'replicate_count':1,'proposal_memory_policy':dict(POLICY),
 'provider_settings':{'gpt-5.6-sol':{'max_output_tokens':32768,'reasoning_effort':'medium'},'claude-opus-5-5':{'max_output_tokens':32768,'effort':'medium'},'gemini-4-carbon':{'max_output_tokens':32768,'thinking_level':'medium'}},
 'runtime':{'max_attempts_per_job':1,'per_attempt_timeout_seconds':1,'budget_policy':{'max_jobs':1000,'max_submissions':3000,'token_budget':100000000}}}
def bundle(size=23,panels=None):
 panels=panels or [5]*8+[3]*15 # 85 reviews, 23 proposals
 proposals=[{'proposal_uid':f'synthetic:p:{i}','admissible_dossier':{'sections':[{'section_id':'science','heading':'Science','text':'Synthetic science only.'}]}} for i in range(size)]
 out={'calls':[{'call_id':'ncems_pooled','N_c':size}], 'proposals':proposals,'review_panels':[],
 'call_packet':{'scientific_scope':'Synthetic fixture scope','language':'English','required_sections':[{'section_id':'science','heading':'Science'}],
 'evaluation_criteria':[{'criterion_id':'merit'}],'score_scale':{'checked':True,'allowed_values':[1,2,3,4,5]}},'persona_assignments':[],'review_focus_assignments':[]}
 for slot in range(1,size+1):out['persona_assignments'].append({'task':'proposal','slot':slot,'eligible':True,'profile':{'domains':['synthetic']}})
 for i,n in enumerate(panels[:size]):
  target=proposals[i]['proposal_uid'];out['review_panels'].append({'proposal_uid':target,'R_i_text':n})
  for slot in range(1,n+1):
   out['persona_assignments'].append({'task':'review','proposal_uid':target,'slot':slot,'eligible':True,'profile':{'domains':['synthetic']}})
   out['review_focus_assignments'].append({'proposal_uid':target,'slot':slot,'focus':'Synthetic focus '+str(slot)})
 return out

def proposal_output():
 text='These eight opening words describe our synthetic proposal. Additional scientific text.'
 return {'title':'Synthetic proposal','sections':[{'section_id':'science','heading':'Science','text':text}],
 'completion_flags':[],'resource_assumptions':[],'cited_source_ids':[],
 'memory_summary':{'text':'Synthetic memory.','source_quotes':[{'section_id':'science','quote':'These eight opening words describe our synthetic proposal.'}]}}
