"""Read-only scientific/readiness audit; writes summaries, never calls APIs."""
from pathlib import Path
from collections import Counter,defaultdict
import json,re,statistics,hashlib,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from NOVO.cli import open_run
from NOVO.review_components import validate_review_claims
OUT=ROOT/'results-NOVO/5816366/full_nonpersona_v2/audits/scale_readiness_2026-11-20'
def read(p):return json.loads((ROOT/p).read_text())
def text(r):return '\n\n'.join(s['text'] for s in r['sections'])
def dump(name,value):
 OUT.mkdir(parents=True,exist_ok=True);(OUT/name).write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def main():
 base='data/NOVO-data/generated/5816366/full_nonpersona_v2/tables/'
 proposals=read(base+'proposals.json');reviews=read(base+'reviews.json')
 human=read('data/NOVO-data/prepared/full_5816366_flash_batch_v2/human_sources.json')
 groups=defaultdict(list)
 for r in proposals:groups[r['model'],r['condition']].append(r)
 prop=[]
 for key,rs in groups.items():
  titles=[r['title'].lower() for r in rs];bodies=[text(r) for r in rs]
  prop.append({'model':key[0],'condition':key[1],'n':len(rs),'median_words':statistics.median(len(t.split()) for t in bodies),'unique_exact_bodies':len(set(bodies)),
   'title_screen_counts_not_expert_idea_census':{'electrochemical':sum('electrochemical' in t for t in titles),'drug_monitoring_or_monitoring_beta_lactam':sum(bool(re.search(r'(therapeutic.*monitor|beta.lactam.*monitor|monitor.*beta.lactam|bedside.*(meropenem|vancomycin))',t)) for t in titles),'compression_or_bandag':sum(bool(re.search(r'compression|bandag',t)) for t in titles),'ostomy_or_ileostomy':sum('ostomy' in t for t in titles),'wound_or_dressing':sum(bool(re.search(r'wound|dressing',t)) for t in titles)},
   'records':[{'record_id':r['record_id'],'slot':r['slot_index'],'title':r['title']} for r in sorted(rs,key=lambda r:r['slot_index'])]})
 rgroups=defaultdict(list)
 for r in human:
  if r['entity_kind']=='review':rgroups['human','human'].append({'record_id':r['record_id'],'assessment_text':text(r)})
 for r in reviews:rgroups[r['model'],r['condition']].append(r)
 review_lengths=[]
 for key,rs in rgroups.items():
  texts=[r['assessment_text'] for r in rs];wc=[len(t.split()) for t in texts]
  review_lengths.append({'model':key[0],'condition':key[1],'n':len(rs),'min_words':min(wc),'median_words':statistics.median(wc),'max_words':max(wc),'less_than_20_words':sum(w<20 for w in wc),'source_locator_label':sum(bool(re.search(r'proposal_text|proposal_brief',t)) for t in texts),'credential_keyword_screen_not_adjudicated':sum(bool(re.search(r'\b(applicant|professor|qualified|fellow|yrs|post.?doc)\b',t,re.I)) for t in texts)})
 hist='data/NOVO-data/prepared/full_5816366_v1/in_progress/'
 claims=read(hist+'review_claim_records.json');meta={r['record_id']:r for r in read(hist+'source_records.json')}
 claimstats=[]
 for origin in ('human','ai'):
  vals=[r for rid,r in claims.items() if meta[rid]['origin']==origin];cs=[c for r in vals for c in r['claims']]
  claimstats.append({'origin':origin,'records':len(vals),'claims':len(cs),'stance_counts':dict(Counter(c['stance'] for c in cs)),'component_label_counts':dict(Counter(k for c in cs for k in c['component_types'])),'without_strength':sum(not any(c['stance']=='strength' for c in r['claims']) for r in vals),'without_weakness':sum(not any(c['stance']=='weakness' for c in r['claims']) for r in vals)})
 facets=read('results-NOVO/5816366/full_nonpersona_v2/analyses/astra_interim/tables/facets.json');support=[]
 for model in sorted({r['model'] for r in facets}):
  for condition in ('R-independent','R-focus-diverse'):
   sets={}
   for stance in ('strength','weakness'):
    ss=[r for r in facets if r['task']=='review' and r['representation']=='appraisal_provisional' and r['component']=='whole' and r['stance']==stance and r['model']==model and r['condition']==condition and r.get('metric')=='spread' and r['native_observation_complete'] and r.get('ai_over_human') is not None and r['proposal_uid']!='novo:proposal:1188562']
    sets[stance]={r['proposal_uid'] for r in ss}
   support.append({'model':model,'condition':condition,'strength_targets':len(sets['strength']),'weakness_targets':len(sets['weakness']),'common_targets':len(sets['strength']&sets['weakness'])})
 s=open_run('novo_5816366_full_nonpersona_v2');jobs=s.jobs();counts=Counter((j['model'],j['condition'],j['status']) for j in jobs);requests=defaultdict(list)
 for j in jobs:
  if j['status']=='succeeded' and j['condition']=='G-independent':
   a=s.get_attempt(j['selected_attempt']);req=json.loads((s.run_dir/a['request_path']).read_text());resp=json.loads((s.run_dir/a['response_path']).read_text());requests[j['model']].append((hashlib.sha256(req['prompt'].encode()).hexdigest(),resp.get('request_id'),hashlib.sha256(resp['raw_response'].encode()).hexdigest()))
 s.close()
 ids=[]
 for model,rs in requests.items():ids.append({'model':model,'n':len(rs),'unique_prompt_texts':len(set(r[0] for r in rs)),'unique_provider_request_ids':len(set(r[1] for r in rs)),'unique_response_texts':len(set(r[2] for r in rs))})
 c={'claims':[{'claim_id':'x','appraisal_text':'Bad data.','stance':'weakness','component_types':['invented_dimension'],'target_item_ids':[],'target_is_missing_component':False,'review_evidence':[{'section_id':'s','quote':'Bad data.'}],'mapping_status':'mapped'}]}
 bug=validate_review_claims(c,[{'section_id':'s','text':'Bad data.'}])['verification']
 files=sorted((ROOT/'data/NOVO-data/included-research_projects_investigator').glob('*.json'));docs=[json.loads(f.read_text()) for f in files];ps=[p for d in docs for p in d['proposals']];rv=[g for p in ps for g in p['reviews']]
 inventory={'calls':len(docs),'proposals':len(ps),'reviewer_groups':len(rv),'distinct_reviewers':len({g['reviewer_id'] for g in rv}),'min_call_n':min(len(d['proposals']) for d in docs),'max_call_n':max(len(d['proposals']) for d in docs),'instrument_counts':dict(Counter(p.get('Instrument type') or 'missing' for p in ps)), 'call_review_panel_sizes':dict(Counter(len(p['reviews']) for d in docs if str(d['call']['call_id'])=='5816366' for p in d['proposals']))}
 result={'scope':'All accepted texts screened mechanically; titles inspected and representative passages/paired reviews read. Not an expert scientific-validity or literal-idea census. Historical P05/P10 results are Astra, not current Flash. No network calls.','inventory':inventory,'generation_yield':[dict(model=k[0],condition=k[1],status=k[2],n=v) for k,v in counts.items()], 'proposal_content':prop,'review_content':review_lengths,'independent_request_identity':ids,'historical_p10':claimstats,'historical_h5_support':support,'p10_unknown_ontology_probe':bug,'section_policy':{'human':dict(Counter('|'.join(s['section_id'] for s in r['sections']) for r in human if r['entity_kind']=='proposal')),'ai':dict(Counter('|'.join(s['section_id'] for s in r['sections']) for r in proposals))},'planned_two_nonpersona_conditions_if_all_current_records_eligible':{'AI_proposals':len(ps)*6,'AI_reviews':len(rv)*6,'P05_human_plus_AI':len(ps)*7,'P10_human_plus_AI':len(rv)*7},'input_hashes':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/(base+'proposals.json'),ROOT/(base+'reviews.json'),ROOT/(hist+'review_claim_records.json'),ROOT/'scripts/novo/analyze_5816366_full.py',ROOT/'src/NOVO/review_components.py']}}
 human_proposal_words=[len(text(r).split()) for r in human if r['entity_kind']=='proposal']
 result['human_proposal_words']={'min':min(human_proposal_words),'median':statistics.median(human_proposal_words),'max':max(human_proposal_words),'n':len(human_proposal_words)}
 dump('evidence.json',result)
 print(json.dumps({k:v for k,v in result.items() if k not in ('proposal_content','input_hashes')},indent=2))
if __name__=='__main__':main()
