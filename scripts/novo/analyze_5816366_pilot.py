"""Descriptive finite-sample sensitivity analysis; never relabel smoke n as N_c."""
from pathlib import Path
from itertools import combinations
from collections import defaultdict
import json,math,sys
import numpy as np
from NOVO.diversity_inference import set_metrics,family_bootstrap
import diversity_facets as shared
ROOT=Path(__file__).resolve().parents[2];D=ROOT/'data/NOVO-data/prepared/pilot_5816366_downstream_v1';O=ROOT/'results-NOVO/pilot_5816366_downstream_v1'
METRICS=('spread','vendi_q1','vendi_q2','participation_ratio','effective_rank','nn_isolation','centroid_loo')
def stats(x):
 s=set_metrics(x);q=shared.vendi_scores(np.asarray(x),qs=(1,2))
 return {'spread':s['spread'],'vendi_q1':s['vendi_q1'],'vendi_q2':float(q[2]),'participation_ratio':float(shared.participation_ratio(np.asarray(x))),'effective_rank':float(shared.effective_rank(np.asarray(x))),'nn_isolation':float(shared.nn_isolation(np.asarray(x))),'centroid_loo':float(shared.centroid_dispersion_loo(np.asarray(x)))}
def distributions(rows,n):
 if n<2:return None
 return np.array([[v for v in stats([rows[i]['vector'] for i in idx]).values()] for idx in combinations(range(len(rows)),n)])
def save(p,x):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def main():
 allrows=[]
 for file in ['original_embeddings.json','legacy512_embeddings.json','components_embeddings.json']:
  if (D/file).exists():
   data=json.loads((D/file).read_text());assert not data['blocked'],data['blocked'];allrows+=data['records']
 groups=defaultdict(list)
 for r in allrows:groups[(r['entity_kind'],r['representation'],r['component'],r.get('stance','whole'))].append(r)
 results=[];presence=[];examples=[];history=[];displacement=[]
 for (task,representation,component,stance),rows in groups.items():
  h_all=[r for r in rows if r['origin']=='human'];h=[r for r in h_all if r.get('vector') is not None]
  cells=defaultdict(list)
  for r in rows:
   if r['origin']=='ai':cells[(r['model'],r['condition'])].append(r)
  hc={}
  for (model,condition),a_all in cells.items():
   a=[r for r in a_all if r.get('vector') is not None];n=min(len(a),len(h))
   base=dict(task=task,representation=representation,component=component,stance=stance,model=model,condition=condition)
   presence.append({**base,'human_present':len(h),'human_observed':len(h_all),'ai_present':len(a),'ai_observed':len(a_all),'human_native':28 if task=='proposal' else 3,'ai_native':28 if task=='proposal' else 3,'matched_present_n':n})
   if n<2:
    results.append({**base,'status':'insufficient_present_support','n':n});continue
   if n not in hc:hc[n]=distributions(h,n)
   hd=hc[n];ad=distributions(a,n)
   # Descriptive displacement only: fixed sigma=1, unbiased RBF MMD^2,
   # retaining negative finite-sample estimates rather than clipping them.
   if component=='whole' and representation=='original_scientific':
    hx=np.asarray([r['vector'] for r in h]);ax=np.asarray([r['vector'] for r in a])
    def kernel(x,y):return np.exp(-np.maximum(0,((x[:,None,:]-y[None,:,:])**2).sum(2))/2)
    kh=kernel(hx,hx);ka=kernel(ax,ax);cross=kernel(hx,ax)
    aa=(ka.sum()-np.trace(ka))/(len(a)*(len(a)-1));vals=[]
    for ids in combinations(range(len(h)),n):
     ids=list(ids);hh=kh[np.ix_(ids,ids)]
     vals.append((hh.sum()-np.trace(hh))/(n*(n-1))+aa-2*cross[ids].mean())
    displacement.append({**base,'n':n,'rbf_sigma':1.0,'unbiased_mmd2':float(np.mean(vals)),'p_value':None,'interpretation':'Uncalibrated displacement diagnostic; negative finite-sample values retained. Not a diversity/compression score.'})
   for j,metric in enumerate(METRICS):
    hm=float(hd[:,j].mean());am=float(ad[:,j].mean())
    if not (math.isfinite(hm) and math.isfinite(am)):
     results.append({**base,'status':'undefined_degenerate_metric','metric':metric,'n':n});continue
    ratios=am/hd[:,j] if hm>0 and np.all(hd[:,j]>0) else None
    results.append({**base,'status':'descriptive_pilot','metric':metric,'n':n,'human_available':len(h),'ai_available':len(a),'human_subsets':len(hd),'ai_subsets':len(ad),'human_value':hm,'ai_value':am,'ai_over_human':am/hm if hm>0 else None,'human_subset_variation_ratio_interval':np.quantile(ratios,[.025,.975]).tolist() if ratios is not None else None,'p_value':None,'interval_interpretation':'variation across human subsets, not a confidence interval or between-call uncertainty'})
   if task=='proposal' and component=='whole' and representation=='original_scientific':
    for k in range(2,len(a)+1):
     if k not in hc:hc[k]=distributions(h,k)
     if condition=='G-sequential-different':
      aset=sorted(a,key=lambda r:r['slot_index'])[:k];av=stats([r['vector'] for r in aset])['vendi_q1'];method='chronological_prefix'
     else:av=float(distributions(a,k)[:,1].mean());method='all_generated_subsets'
     history.append({**base,'generated_n':k,'ai_vendi_q1':av,'human_matched_vendi_q1':float(hc[k][:,1].mean()),'method':method,'literal_idea_count':None,'status':'observed_small_budget_only'})
    if len(a)>=2:
     m=set_metrics([r['vector'] for r in a]);examples.append({**base,'record_ids':[r['record_id'] for r in a],'cosine_similarity_matrix':m['kernel'],'normalized_kernel_eigenvalues':m['eigenvalues'],'vendi_q1':m['vendi_q1'],'formula':'exp(-sum(lambda*log(lambda))) for eigenvalues of cosine Gram matrix / n; not literal ideas'})
 # Condition comparison on common chronological n=2 removes the Gemini missing-slot imbalance.
 contrast=[]
 for task in ['proposal','review']:
  rows=[r for r in allrows if r['entity_kind']==task and r['representation']=='original_scientific' and r['component']=='whole']
  for model in sorted({r['model'] for r in rows if r['origin']=='ai'}):
   left='G-independent' if task=='proposal' else 'R-independent';right='G-sequential-different' if task=='proposal' else 'R-focus-diverse'
   a=sorted([r for r in rows if r['model']==model and r['condition']==left],key=lambda r:r.get('slot_index',0))
   b=sorted([r for r in rows if r['model']==model and r['condition']==right],key=lambda r:r.get('slot_index',0))
   n=min(len(a),len(b),2 if task=='proposal' else 3)
   if n<2:continue
   aa=stats([r['vector'] for r in a[:n]]);bb=stats([r['vector'] for r in b[:n]])
   contrast.append({'task':task,'model':model,'comparison':right+' / '+left,'n':n,'spread_ratio':bb['spread']/aa['spread'],'vendi_ratio':bb['vendi_q1']/aa['vendi_q1'],'note':'descriptive, no cross-call inference; proposal uses common first-two slots'})
 save(O/'tables/facet_results.json',results);save(O/'tables/component_presence.json',presence);save(O/'tables/condition_contrasts.json',contrast);save(O/'tables/vendi_worked_examples.json',examples);save(O/'tables/observed_vendi_accumulation.json',history)
 save(O/'tables/displacement_diagnostics.json',displacement)
 save(O/'audits/inference_limit.json',{'call_family_inference':family_bootstrap([{'call_id':'5816366','family_id':'BII_PoC','effect':0.0}]),'note':'Single family cannot support population inference. No p-values assigned to exploratory subset comparisons.','omitted_endpoints':{'primary_verified_neutral':'missing external scientific validation and neutral coverage validation','native_proposal_panels':'need28 per model/condition; observed2-3','geometric_coverage':'matched reference n2-3 below k3 neighborhood support n>=4','evenness_ripley_excess':'no independently calibrated reference/null and too little support','core_edge_scientific_omission':'missing disjoint calibration and validated scientific matches','literal_idea_census':'missing expert idea incidence/codebook','scaling_to_human_richness':'generation budget2-3; cannot extrapolate crossing','quality_and_distinctive_edge_scores':'no blinded expert scores for generated proposals','funding_auc':'one AI review target; score anchors unverified; no AI scores','review_recognition_accuracy':'no expert strengths/weaknesses opportunity/ground-truth set'}})
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 (O/'figures').mkdir(exist_ok=True)
 fig,axs=plt.subplots(2,2,figsize=(12,7.6))
 for i,task in enumerate(['proposal','review']):
  for j,metric in enumerate(['spread','vendi_q1']):
   rs=[r for r in results if r['task']==task and r['representation']=='original_scientific' and r.get('metric')==metric]
   ax=axs[i,j];labels=[r['model'].replace('gpt-6.2-astra','GPT').replace('gemini-4-carbon','Gemini').replace('claude-opus-5-5','Opus')+' / '+r['condition'].replace('G-','').replace('R-','')+f" (n={r['n']})" for r in rs]
   vals=[r['ai_over_human'] for r in rs];ax.barh(range(len(rs)),vals,color=['#355c7d' if 'independent' in r['condition'] else '#c06c84' for r in rs]);ax.set_yticks(range(len(rs)),labels,fontsize=8);ax.invert_yaxis();ax.axvline(1,color='black',linestyle='--',linewidth=1)
   ax.set_title(task.title()+' '+('spread' if metric=='spread' else 'effective richness (Vendi)'));ax.set_xlabel('AI / size-matched human');ax.set_xlim(0,max(1.2,max(vals,default=1)*1.12))
 fig.suptitle('NOVO call 5816366: exploratory original-text comparisons\nOne call; proposal n=2–3; reviews target one human proposal',fontsize=13)
 fig.tight_layout(rect=[0,0,1,.94]);fig.savefig(O/'figures/whole_text_comparison.png',dpi=180);fig.savefig(O/'figures/whole_text_comparison.pdf');plt.close(fig)
 # Save original human/AI pairwise matrices for transparent inspection.
 for task in ['proposal','review']:
  rr=[r for r in allrows if r['entity_kind']==task and r['representation']=='original_scientific'];x=np.asarray([r['vector'] for r in rr]);x=x/np.linalg.norm(x,axis=1,keepdims=True)
  save(O/f'tables/{task}_cosine_distances.json',{'record_ids':[r['record_id'] for r in rr],'matrix':(1-x@x.T).tolist()})
 print(json.dumps({'result_rows':len(results),'whole_original':[{k:r[k] for k in ['task','model','condition','metric','n','ai_over_human']} for r in results if r['representation']=='original_scientific' and r.get('metric') in ('spread','vendi_q1')]}))
if __name__=='__main__':main()
