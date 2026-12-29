"""Recorded usage estimate at the saved November 19 rate snapshot, not an invoice."""
from collections import defaultdict
from full_5816366_workflow import ROOT,O,GEN,RUNS,BRANCH,read,save,open_run,stage_run_ids
from estimate_pilot_costs import PRICES
from NOVO.cli import _run_path
PRICES={**PRICES,'gemini-3.8-flash':{'input':.75,'output':3.75,'cache_read':.075}}
def main():
    runs=[GEN,*(['novo_5816366_full_human_components_v1'] if BRANCH=='astra' else []),*[r for stage in RUNS for r in stage_run_ids(stage)]]
    rows=[];totals=defaultdict(float);models=defaultdict(float)
    for run in runs:
        if not (_run_path(run)/'runtime.sqlite').exists():continue
        s=open_run(run)
        for row in s.connection.execute("SELECT a.*,json_extract(j.spec_json,'$.model') model FROM attempts a JOIN jobs j USING(job_id)"):
            a=dict(row);p=PRICES[a['model']];item={k:a[k] for k in ('attempt_id','model','status','error_class')};item['run_id']=run
            response=read(s.run_dir/a['response_path']) if a['response_path'] else {}
            u=response.get('provider_usage',response.get('usage',{}))
            item['cost_usd']=None
            try:
                cached=w30=w12=0
                if a['model'].startswith('gemini-'):
                    inp=u['total_input_tokens'];out=u['total_output_tokens']+u['total_thought_tokens'];cached=u.get('total_cached_tokens',0);ordinary=inp-cached
                elif a['model']=='gpt-6.2-astra':
                    inp=u['input_tokens'];out=u['output_tokens'];d=u.get('input_tokens_details',{});cached=d.get('cached_tokens',0)
                    wd=d.get('cache_write_tokens_details',{});w30=wd.get('ttl_30m_tokens',0);w12=wd.get('ttl_12h_tokens',0)
                    assert w30+w12==d.get('cache_write_tokens',0);ordinary=inp-cached-w30-w12
                else:
                    inp=u['input_tokens'];out=u['output_tokens'];ordinary=inp
                    assert not u.get('cache_read_input_tokens',0) and not u.get('cache_creation_input_tokens',0)
                assert ordinary>=0
                cost=(ordinary*p['input']+out*p['output']+cached*p.get('cache_read',0)+w30*p.get('cache_write_30m',0)+w12*p.get('cache_write_12h',0))/1e6
                if response.get('execution_mode')=='batch':cost*=.5
                item['execution_mode']=response.get('execution_mode','standard')
                item.update(input_tokens=inp,output_including_reasoning=out,cost_usd=cost);totals[run]+=cost;models[a['model']]+=cost
            except (KeyError,TypeError):item['note']='No complete provider usage available; not treated as zero cost.'
            rows.append(item)
        s.close()
    result={'known_usage_estimate_usd':sum(totals.values()),'by_run_usd':dict(totals),'by_model_usd':dict(models),'attempts':rows,'missing_usage_attempts':sum(x['cost_usd'] is None for x in rows),'rate_snapshot_date':'2026-11-20 for Flash; 2026-11-19 for retained generation','prices_per_million':PRICES,'scope':'Retained generation plus current measurement branch; superseded measurements excluded.' if BRANCH=='gemini' else 'Historical Astra branch including failed v3 batch', 'limitations':'Uses the previously saved rate snapshot, not freshly verified prices or an invoice; includes failed attempts within the stated scope; excludes earlier smoke pilots, tax and other account activity. Unreported usage is unknown.'}
    save(O/'audits/cost_estimate.json',result);print({k:v for k,v in result.items() if k not in ('attempts','prices_per_million')})
if __name__=='__main__':main()
