"""Rebuild NCEMS reporting from frozen calculations and verify the migration."""
from pathlib import Path
import copy
import hashlib
import json
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))


def validate():
    from NCEMS.reporting import apply_policy
    out=ROOT/'results-NCEMS/figures/production'
    old=ROOT/'results-NCEMS/archive/figures/production_before_reporting_20261209'
    data=json.loads((out/'pooled_results.json').read_text())
    previous=json.loads((old/'pooled_results.json').read_text())
    registry=json.loads((out/'sampling_registry.json').read_text())
    assert (old/'sampling_registry.json').read_bytes()==(out/'sampling_registry.json').read_bytes()
    for field in ('reviews','attention','coverage','scores','yield'):
        assert data[field]==previous[field],field
    for before,after in zip(previous['proposals'],data['proposals']):
        for k,v in before.items():
            if k not in ('regions','human_regions'):assert after[k]==v,k
        if 'regions' in before:
            assert after['full_space_regions']==before['regions']
            assert after['human_full_space_regions']==before['human_regions']
    audit=json.loads((ROOT/'results-NCEMS/NCEMS'/data['metadata']['run_id']/data['metadata']['analysis_version']/'legacy_figure_audit_20261208/region_draws.json').read_text())
    checked=0
    for r in data['proposals']:
        if r['component']=='whole':
            values=audit['|'.join((r['encoder_key'],r['condition'],'archived_bertopic'))]
            np.testing.assert_allclose(values,r['regions']['draws'],atol=1e-12,rtol=0);checked+=len(values)
    again=copy.deepcopy(data);apply_policy(again,registry,ROOT);assert again==data,'Reporting policy must be idempotent'
    for i,stem in [(1,'Fig1_pooled_design'),(2,'Fig2_pooled_proposals_specter2'),(3,'Fig3_pooled_coverage_specter2'),(4,'Fig4_pooled_reviews_specter2'),(5,'Fig5_pooled_components_specter2')]:
        for ext in ('png','pdf','svg'):assert (out/f'Fig{i}.{ext}').read_bytes()==(out/f'{stem}.{ext}').read_bytes()
    assert (out/'NCEMS_main_figures.pdf').read_bytes()==(out/'NCEMS_main_figures_specter2.pdf').read_bytes()
    assert (out/'NCEMS_robustness_biolinkbert.pdf').read_bytes()==(out/'NCEMS_main_figures_biolinkbert.pdf').read_bytes()
    report={'status':'passed','sampling_registry_byte_identical':True,'unrelated_statistics_unchanged':True,
            'archived_label_draws_checked':checked,'policy_idempotent':True,'main_aliases_verified':15,
            'primary_encoder':'specter2','robustness_encoder':'biolinkbert',
            'source_code_sha256':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [ROOT/'src/NCEMS/reporting.py',ROOT/'src/NCEMS/pooled_figures.py']}}
    (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    from NCEMS.pooled_figures import build
    result=ROOT/'results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3'
    print(json.dumps(build(result,reuse_cached=True),indent=2))
    print(json.dumps(validate(),indent=2))
