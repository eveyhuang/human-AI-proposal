"""Validate pilot artifact identity, arithmetic and scientific-status boundaries."""
from pathlib import Path
from collections import Counter
import hashlib,json
import numpy as np
from NOVO.cli import open_run
from NOVO.measurement_pipeline import export_validation_packets
ROOT=Path(__file__).resolve().parents[2]
D=ROOT/'data/NOVO-data/prepared/pilot_5816366_downstream_v1'
O=ROOT/'results-NOVO/pilot_5816366_downstream_v1'
def read(p):return json.loads(p.read_text())
def save(p,x):p.write_text(json.dumps(x,indent=2,allow_nan=False)+'\n')
def main():
 sources=read(D/'source_records.json');counts=Counter((r['entity_kind'],r['origin']) for r in sources)
 assert counts=={('proposal','human'):28,('proposal','ai'):11,('review','human'):3,('review','ai'):18}
 assert len({r['record_id'] for r in sources})==60
 assert {r['proposal_uid'] for r in sources if r['entity_kind']=='review'}=={'novo:proposal:1187693'}
 for run,file,expected in [('novo_5816366_components_v1','component_records.json',39),('novo_5816366_review_claims_v1','review_claim_records.json',21)]:
  s=open_run(run);out=s.selected_outputs();jobs=s.jobs();assert len(jobs)==expected
  assert all(j['status'] not in ('ready','running','retryable_failed') for j in jobs)
  accepted={j['target_id']:out[j['job_id']] for j in jobs if j['job_id'] in out}
  save(D/file,accepted);s.close()
 components=read(D/'component_records.json');claims=read(D/'review_claim_records.json');audits=read(D/'component_audit_records.json') if (D/'component_audit_records.json').exists() else {}
 assert len(components)==39 and len(claims)==21
 packets=[]
 for r in sources:
  c=components[r['record_id']] if r['entity_kind']=='proposal' else claims[r['record_id']]
  assert c['verification']['structural_valid'] is True
  assert c['verification'].get('scientific_validation')!='validated'
  packets.append({'record_id':r['record_id'],'source_sections':r['sections'],'component_record':c,'audit_record':audits.get(r['record_id'])})
 validation=export_validation_packets(packets,D/'external_validation')
 for file in ['original_embeddings.json','components_embeddings.json']:
  data=read(D/file);assert not data['blocked']
  for r in data['records']:
   if r['vector'] is None:continue
   v=np.array(r['vector']);assert v.shape==(1024,) and np.isfinite(v).all() and np.isclose(np.linalg.norm(v),1)
   cache=read(Path(r['cache_path']))
   assert sum(c['assigned_count'] for c in cache['embedding']['chunks'])==r['token_count']
 assert len(read(D/'components_embeddings.json')['records'])==39*5+21*3*6
 rows=read(O/'tables/facet_results.json')
 assert all(r.get('p_value') is None for r in rows)
 for r in rows:
  if r['status']!='descriptive_pilot':continue
  assert r['n']<=min(r['ai_available'],r['human_available'])
  assert np.isclose(r['ai_over_human'],r['ai_value']/r['human_value'])
  if r['task']=='proposal' and r['representation']=='original_scientific':assert r['human_subsets']=={2:378,3:3276}[r['n']]
 for e in read(O/'tables/vendi_worked_examples.json'):
  k=np.asarray(e['cosine_similarity_matrix']);w=np.linalg.eigvalsh(k/len(k));w=w[w>1e-12]
  assert np.isclose(np.exp(-sum(w*np.log(w))),e['vendi_q1'])
 paths=[ROOT/'docs/plans/analysis_plan_NOVO.md',ROOT/'docs/plans/analysis_plan_v2.md',ROOT/'docs/drafts/2026-08-24_facet_diversity_audited_results.md']
 paths+=list((ROOT/'scripts/novo').glob('*5816366*.py'))+list(D.glob('*.json'))+list((O/'tables').glob('*.json'))
 manifest={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
 result={'status':'passed','counts':{str(k):v for k,v in counts.items()},'components':len(components),'claims':len(claims),'accepted_component_audits':len(audits),'embedding_rows':60+573,'no_external_validation_fabricated':True,'no_population_pvalues':True,'validation_packets':validation,'checks':['exact source counts and common review target','60 unique sources','terminal measurement jobs and source/schema validity','573 component/appraisal views, preserving missingness','1024-dimensional finite unit vectors','exact chunk token coverage','matched-set ratio arithmetic','exhaustive 28-choose-n human references','independent Vendi eigendecomposition'],'sha256':manifest}
 result['component_audit_status']='retired by user 2026-11-20; historical only, not a pipeline dependency'
 result['checks'][2]='P05/P10 terminal and source/schema valid; no P06 dependency'
 save(O/'audits/verification.json',result)
 print(json.dumps({k:v for k,v in result.items() if k!='sha256'},indent=2))
if __name__=='__main__':main()
