"""Reconcile recorded pilot token usage against 2026-11-19 standard API rates."""
from collections import defaultdict
from pathlib import Path
import json
from NOVO.cli import open_run
from NOVO.artifacts import read_json
ROOT=Path(__file__).resolve().parents[2]
RUNS=['novo_5816366_nonpersona_smoke_v1','novo_5816366_nonpersona_smoke_v2','novo_5816366_nonpersona_smoke_v3','novo_5816366_openai_opus_reviews_v4']
PRICES={
 'gpt-6.2-astra':{'input':8,'output':40,'cache_read':.4,'cache_write_30m':10,'cache_write_12h':20,'source':'https://developers.openai.com/api/docs/models/gpt-6.2-astra'},
 'gemini-4-carbon':{'input':2,'output':10,'cache_read':.1,'source':'https://aistudio.google.com/docs/pricing#gemini-4-carbon'},
 'claude-fable-5-2':{'input':8,'output':40,'source':'https://platform.claude.com/docs/en/models/fable-5-2/overview'},
 'claude-opus-5-5':{'input':4,'output':20,'source':'https://platform.claude.com/docs/en/models/opus-5-5/overview'},
}

def main():
 rows=[];by_run=defaultdict(float);by_model=defaultdict(float);failed=0;timeout_bound=0
 for run in RUNS:
  s=open_run(run)
  for row in s.connection.execute("SELECT a.*,json_extract(j.spec_json,'$.model') model FROM attempts a JOIN jobs j USING(job_id)"):
   a=dict(row);p=PRICES[a['model']]
   item={k:a[k] for k in ('attempt_id','model','status','error_class')};item['run_id']=run
   if not a['response_path']:
    item['cost_usd']=None
    item['note']='No provider usage returned; excluded from known-usage estimate.'
    if a['model']=='gemini-4-carbon':
     req=read_json(s.run_dir/a['request_path']);bound=(req['input_token_bound']*p['input']+req['max_output_tokens']*p['output'])/1e6
     item['conservative_request_cost_bound_usd']=bound;timeout_bound+=bound
     item['bound_note']='Assumes all reserved input-bound tokens billed uncached and full output allowance consumed; not actual usage or a bill.'
    rows.append(item);continue
   response=read_json(s.run_dir/a['response_path']);u=response.get('provider_usage',response.get('usage',{}))
   cached=write30=write12=0
   if a['model']=='gemini-4-carbon':
    inp=u['total_input_tokens'];out=u['total_output_tokens']+u['total_thought_tokens'];cached=u.get('total_cached_tokens',0)
    ordinary=inp-cached
   elif a['model']=='gpt-6.2-astra':
    inp=u['input_tokens'];out=u['output_tokens'];d=u.get('input_tokens_details',{});cached=d.get('cached_tokens',0)
    wd=d.get('cache_write_tokens_details',{});write30=wd.get('ttl_30m_tokens',0);write12=wd.get('ttl_12h_tokens',0)
    assert write30+write12==d.get('cache_write_tokens',0)
    ordinary=inp-cached-write30-write12
   else:
    inp=u['input_tokens'];out=u['output_tokens'];ordinary=inp
    assert not u.get('cache_read_input_tokens',0) and not u.get('cache_creation_input_tokens',0)
   assert ordinary>=0
   cost=(ordinary*p['input']+out*p['output']+cached*p.get('cache_read',0)+write30*p.get('cache_write_30m',0)+write12*p.get('cache_write_12h',0))/1e6
   item.update(input_tokens=inp,output_including_reasoning=out,cache_read_tokens=cached,cache_write_30m_tokens=write30,cache_write_12h_tokens=write12,cost_usd=cost,finish_reason=response.get('finish_reason'))
   by_run[run]+=cost;by_model[a['model']]+=cost
   if a['status']!='succeeded':failed+=cost
   rows.append(item)
  s.close()
 total=sum(by_model.values())
 audit={'price_date':'2026-11-19','currency':'USD','prices_per_million':PRICES,'scope':'All recorded generation attempts in the four pilot runs, not just the current selected panel; excludes subscription fees, tax, account credits/discounts and other activity.',
        'known_usage_estimate_usd':total,'by_run_usd':dict(by_run),'by_model_usd':dict(by_model),'known_unsuccessful_attempts_cost_usd':failed,
        'timeout_extra_conservative_bound_usd':timeout_bound,'known_plus_timeout_bound_usd':total+timeout_bound,
        'missing_usage_attempts':sum(r['cost_usd'] is None for r in rows),'attempts':rows,
        'limitations':['Twenty OpenAI credit-rejected attempts returned no usage and contribute no estimated charge; confirm actual billing in provider dashboards.','One Gemini timeout has unknown server outcome and usage; its conservative request-budget bound is shown separately.','Output totals include reasoning. Recorded cache reads and OpenAI cache writes use their separate published rates.','This is an estimate, not a provider invoice.']}
 out=ROOT/'results-NOVO/pilot_5816366_current';(out/'audits/cost_estimate.json').write_text(json.dumps(audit,indent=2)+'\n')
 md=['# Pilot API cost estimate','',f'Known reported usage across all four runs: **${total:.4f} USD**. Allowing the full conservative budget of the unresolved timeout gives **${total+timeout_bound:.4f} USD**.','',
 '| Model | Estimated cost |','|---|---:|']
 md += [f'| [{m}]({PRICES[m]["source"]}) | ${v:.4f} |' for m,v in by_model.items()]
 md += ['', '| Run | Estimated cost |','|---|---:|']+[f'| {r} | ${v:.4f} |' for r,v in by_run.items()]
 md += ['',f'Included unsuccessful attempts with reported usage: **${failed:.4f}** (part of the total, not additional).','',*['- '+x for x in audit['limitations']], '', 'Rates are standard API prices applicable November 19, 2026; Gemini uses its November introductory rates. This includes all archived prompt/model versions, not only the 29 current selected outputs. Account deposits are not API consumption costs.','', '[Per-attempt calculation](audits/cost_estimate.json).']
 (out/'cost_estimate.md').write_text('\n'.join(md)+'\n')
 print(json.dumps({k:v for k,v in audit.items() if k not in ('attempts','prices_per_million','scope','limitations')},indent=2))
if __name__=='__main__':main()
