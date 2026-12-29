"""Offline source discovery and readiness manifest; never assumes checked inputs."""
import hashlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))
from NOVO.call_packets import candidate_packet,validate_call_packet
from NOVO.proposal_memory import POLICY


def main():
    defaults=json.loads((ROOT/'configs/novo/defaults_v2.yaml').read_text())
    local_check_path=ROOT/'data/NOVO-data/prepared/local_request_checks_v2/summary.json'
    local_check=json.loads(local_check_path.read_text()) if local_check_path.exists() else None
    paths=sorted({p.resolve() for d in (ROOT/'data/NOVO-data').glob('*included*-research_projects_investigator') if d.is_dir() for p in d.glob('*.json')})
    destination=ROOT/'data/NOVO-data/prepared/gemini_random_memory20_v9_readiness'
    destination.mkdir(parents=True,exist_ok=True)
    packets={};rows=[];seen=set()
    checked={}
    for p in (ROOT/'data/NOVO-data/prepared').rglob('call_packet.json'):
        try: items=json.loads(p.read_text())
        except ValueError:continue
        if isinstance(items,dict):
            for cid,packet in items.items():
                if isinstance(packet,dict) and validate_call_packet(packet)['review_eligible']:checked[str(cid)]=packet
    for path in paths:
        raw=json.loads(path.read_text());cid=str(raw['call']['call_id'])
        if cid in seen:raise ValueError('Duplicate call across matched source directories: '+cid)
        seen.add(cid)
        if cid=='5816366':continue  # Existing full call is retained, never regenerated here.
        packet=checked.get(cid,candidate_packet(raw['call']));packets[cid]=packet
        check=validate_call_packet(packet);n=len(raw['proposals']);r=sum(len(p['reviews']) for p in raw['proposals'])
        rows.append({'call_id':cid,'source_path':str(path.relative_to(ROOT)),
            'source_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'source_proposals':n,
            'source_reviewer_groups':r,'multiple_assessment_version_groups':sum(len(g['assessments'])>1 for p in raw['proposals'] for g in p['reviews']),
            'planned_counts_before_eligibility_freeze':{'G-independent':n,'G-sequential-different':n,'R-independent':r,'R-focus-diverse':r},
            'call_packet_errors':sorted(set(check['errors']+check['review_errors'])),
            'other_required_inputs':(['freeze_prepared_merge_and_focus_policies'] if local_check else ['eligibility_and_assessment_version_policy','review_focus_catalog_and_assignments'])+['call_family_split','source_manifest','verified_provider_readiness','per_call_token_and_submission_budget'],
            'live_ready':False})
    result={'schema_version':'novo_remaining_call_readiness_v1','excluded_existing_call':'5816366',
        'source_pattern':'data/NOVO-data/*included*-research_projects_investigator/*.json',
        'model':'gemini-4-carbon','measurement_model':'gemini-3.8-flash','prompt_root':defaults['prompt_root'],
        'local_checks_report':str(local_check_path.relative_to(ROOT)) if local_check else None,
        'assessment_version_resolution':'merge_same_reviewer_proposal; conflicts missing for scores' if local_check else 'pending',
        'proposal_memory_policy':POLICY,'sequential_transport':'standard','independent_and_measurement_transport':'google_batch',
        'call_count':len(rows),'calls':rows,'live_ready':False,
        'totals':{k:sum(r['planned_counts_before_eligibility_freeze'][k] for r in rows) for k in ['G-independent','G-sequential-different','R-independent','R-focus-diverse']}}
    (destination/'call_packets.json').write_text(json.dumps(packets,indent=2,ensure_ascii=False)+'\n')
    (destination/'readiness.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'calls':len(rows),'totals':result['totals'],'unchecked_packets':sum(bool(r['call_packet_errors']) for r in rows),'multiple_version_groups':sum(r['multiple_assessment_version_groups'] for r in rows),'live_ready':False,'report':str(destination/'readiness.json')},indent=2))

if __name__=='__main__':main()
