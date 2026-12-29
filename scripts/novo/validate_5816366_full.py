"""Independent saved-artifact integrity checks for the completed development call."""
from collections import Counter
import math
import numpy as np
from full_5816366_workflow import D,E,O,GEN,RUNS,read,save,open_run,terminal,stage_run_ids
from NOVO.provenance import canonical_hash
from NOVO.diversity_inference import set_metrics

def main(snapshot=False):
    generation=read(O/'audits/generation_yield.json');jobs=generation['jobs']
    assert len(jobs)==666 and len({j['job_id'] for j in jobs})==666
    assert Counter(j['task'] for j in jobs)=={'proposal':168,'review':498}
    source=read(D/'source_records.json');lookup={r['record_id']:r for r in source}
    assert len(lookup)==len(source)
    assert Counter(r['entity_kind'] for r in source if r['origin']=='human')=={'proposal':28,'review':83}
    ai_count=len([r for r in source if r['origin']=='ai']);completed=sum(j['status']=='succeeded' for j in jobs)
    assert ai_count<=completed if snapshot else ai_count==completed
    if (D/'measurement_batches.json').exists() and not snapshot:assert read(D/'measurement_batches.json')['closed']
    for run in [GEN,*[r for stage in RUNS for r in stage_run_ids(stage)]]:
        s=open_run(run)
        if not snapshot:terminal(s)
        for j in s.jobs():
            assert j['task'] not in ('audit-components','rephrase')
        s.close()
    comp=read(D/'component_records.json')
    for rid,c in comp.items():
        assert rid in lookup and lookup[rid]['entity_kind']=='proposal'
        a=c['scientific_abstract'];assert a['coverage_status']=='source_ids_accounted'
        assert a['word_count']==len(a['text'].split())
        ids={i['item_id'] for v in c['components'].values() for i in v['items']}
        covered={i for s in a['sentences'] for i in s['source_item_ids']}
        omitted={i['item_id'] for i in a['omitted_items']}
        assert covered|omitted==ids and not covered&omitted
    manifest=read(D/'embedding_manifest.json');assert (manifest['complete'] or snapshot and len(manifest['records'])==manifest['total_views']) and not manifest['blocked']
    seen=set();vectors=0
    for r in manifest['records']:
        key=tuple(r[k] for k in ('record_id','representation','component','stance'))
        assert key not in seen;seen.add(key)
        assert r['record_id'] in lookup and not r['audited']
        artifact=read(r['cache_path']);v=r['vector']
        assert artifact['content_hash']==canonical_hash(artifact['embedding'])
        assert artifact['embedding']['vector']==v
        assert r['source_hash']==canonical_hash(lookup[r['record_id']]['sections'])
        if v is not None:
            assert len(v)==1024 and np.isfinite(v).all() and abs(np.linalg.norm(v)-1)<1e-5
            assert sum(c['assigned_count'] for c in artifact['embedding']['chunks'])==r['token_count']
            vectors+=1
        else:assert r['presence_status']!='present'
    facets=read(O/'tables/facets.json')
    for r in facets:
        assert r['matched_present_n']==min(r['human_present'],r['ai_present'])
        assert r.get('p_value') is None
        if r['ai_over_human'] is not None:
            assert math.isclose(r['ai_value']/r['human_value'],r['ai_over_human'])
    # Explain Vendi with real saved vectors, rather than pretending it counts ideas.
    examples=sorted([r for r in manifest['records'] if r['origin']=='human' and r['entity_kind']=='proposal' and r['representation']=='scientific_abstract_v1'],key=lambda r:r['record_id'])[:3]
    measured=set_metrics([r['vector'] for r in examples])
    save(O/'tables/vendi_worked_example.json',{'records':[{'record_id':r['record_id'],'abstract':comp[r['record_id']]['scientific_abstract']['text']} for r in examples],**measured,'formula':'exp(-sum(lambda * log(lambda))); lambda=eigenvalues(K/n), K=X @ X.T','meaning':'Effective diversity of this three-proposal similarity matrix; not three individual proposal scores or a literal idea count.'})
    result={'status':'passed','in_progress_snapshot':snapshot,'scheduled_generation_jobs':len(jobs),'source_records':len(source),'component_records':len(comp),'embedding_views':len(seen),'nonmissing_vectors':vectors,'metric_rows':len(facets),'scope':'Structural integrity and metric arithmetic, not experiment completion or expert scientific validation.'}
    save(O/'audits/final_integrity.json',result);print(result)
if __name__=='__main__':main()
