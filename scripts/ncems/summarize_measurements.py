"""Save technical extraction diagnostics without filtering accepted measurements."""
import argparse,json,sys
from collections import Counter,defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from NCEMS.runtime import open_run
from NCEMS.cli import collected_measurements,result_path,analysis_config
from NOVO.artifacts import atomic_json,file_digest


def summarize(store,config=None):
    result={'acceptance_policy':'accept_all_returned_v1','scientific_validation':'unverified','stages':{}}
    for stage in ('P05','P10'):
        from NCEMS.recovery_sources import measurements as analysis_measurements
        records=analysis_measurements(store,stage,config or store.manifest['config']);details=[];groups=defaultdict(list)
        for r in records:
            m=r.get('measurement') or {};verification=m.get('verification',{})
            abstract=m.get('analysis_views',{}).get('abstract') or ''
            claims=m.get('claims',[])
            row={'source_uid':r['source_uid'],'origin':r.get('origin','human'),'model':r.get('model'),
                 'condition':r.get('condition'),'status':r['measurement_status'],
                 'source_hash':r['source_hash'],'measurement_hash':r['measurement_hash'],
                 'structural_valid':verification.get('structural_valid'),
                 'technical_warnings':verification.get('errors',[]),
                 'syntax_repaired':m.get('json_repair',{}).get('syntax_repaired',False),
                 'unparsed_returned_text':bool(m.get('unparsed_returned_text')),
                 'source_words':sum(len(s['text'].split()) for s in r['source_sections']),
                 'abstract_words':len(abstract.split()) if stage=='P05' else None,
                 'claim_n':len(claims) if stage=='P10' else None,
                 'substantive_claim_n':sum(bool(c.get('appraisal_text','').strip()) for c in claims) if stage=='P10' else None}
            details.append(row);groups[(row['origin'],row['model'],row['condition'])].append(row)
        summary=[]
        for key,rows in sorted(groups.items(),key=str):
            summary.append(dict(zip(('origin','model','condition'),key),n=len(rows),
                accepted_n=sum(r['status']=='accepted_unverified' for r in rows),
                structural_warning_n=sum(r['structural_valid'] is False for r in rows),
                unparsed_n=sum(r['unparsed_returned_text'] for r in rows)))
        result['stages'][stage]={'n':len(records),'status_counts':dict(Counter(r['status'] for r in details)),
            'structural_warning_n':sum(r['structural_valid'] is False for r in details),
            'warning_categories':dict(Counter(e.split(': ',1)[-1] for r in details for e in r['technical_warnings'])),
            'syntax_repair_n':sum(r['syntax_repaired'] for r in details),
            'unparsed_n':sum(r['unparsed_returned_text'] for r in details),
            'abstract_below_soft_target_n':sum(r['abstract_words'] is not None and r['abstract_words']<300 for r in details),
            'abstract_word_range':[min(r['abstract_words'] for r in details),max(r['abstract_words'] for r in details)] if stage=='P05' else None,
            'groups':summary,'records':details}
        if stage=='P10':
            from NCEMS.measurement import REVIEW_COMPONENT_ALIASES
            aliases=[]
            for label,canonical in REVIEW_COMPONENT_ALIASES.items():
                affected=[r for r in records if any(label in c.get('component_types',[]) for c in (r.get('measurement') or {}).get('claims',[]))]
                aliases.append({'raw_label':label,'canonical_label':canonical,'review_n':len(affected),
                    'claim_n':sum(label in c.get('component_types',[]) for r in affected for c in r['measurement'].get('claims',[]))})
            result['stages'][stage]['component_label_aliases']=aliases
            result['stages'][stage]['derived_label_policy']=(config or {}).get('analysis',{}).get('review_component_label_policy','literal_v1')
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);p.add_argument('--analysis',required=True);args=p.parse_args()
    store=open_run(ROOT/'data/NCEMS-data/generated'/args.run)
    try:
        config=analysis_config(store.manifest['config'],args.run,args.analysis)
        report=summarize(store,config)
        report['measurement_registry_sha256']=file_digest(store.run_dir/'measurements/registry.json')
        destination=result_path(config,args.run,args.analysis)/'measurement_diagnostics.json'
        atomic_json(destination,report,overwrite=True)
        print(json.dumps({'path':str(destination),'stages':{k:{x:v[x] for x in ('n','status_counts','structural_warning_n','warning_categories','unparsed_n')} for k,v in report['stages'].items()}},indent=2))
    finally:store.close()


if __name__=='__main__':main()
