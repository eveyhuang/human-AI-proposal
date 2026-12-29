"""Explicit reporting policy, independent of frozen execution configurations."""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd


def policy(root):
    return json.loads((Path(root)/'configs/ncems/reporting_20261209.json').read_text())


def apply_policy(data, registry, root):
    """Recalculate region statistics from source labels, preserving other results.

    Preserve full-space region values as a partition sensitivity. Never infer new
    sample memberships or mix legacy vectors with the current encoder geometry.
    """
    from .pooled_figures import _array_records, _summary
    from .legacy_figure_audit import core_edge_from_distances, effective_regions
    root=Path(root);p=policy(root);path=root/p['literature_labels']
    assert hashlib.sha256(path.read_bytes()).hexdigest()==p['literature_labels_sha256'],'Frozen article labels changed'
    labels=pd.read_csv(path,dtype={'pmid':str}).set_index('pmid')['bertopic_topic'].to_dict()
    assert len(labels)==39538
    meta=data['metadata'];prepared=root/'data/NCEMS-data/prepared'/meta['analysis_version']/meta['run_id']
    all23={};assignments=[]
    for encoder in [p['primary_encoder'],*p['robustness_encoders']]:
        records={r['sample_uid']:r for r in _array_records(prepared/encoder/'proposals/embeddings.json')
                 if r['component']=='whole' and r['stance']=='whole' and r.get('vector') is not None}
        cross={};draws={};hid=None;H=None
        for row in data['proposals']:
            if row['encoder_key']!=encoder or row['component']!='whole':continue
            support=registry[row['support_key']]
            if hid is None:
                hid=support['human_ids'];H=np.array([records[u]['vector'] for u in hid])
                H/=np.linalg.norm(H,axis=1,keepdims=True)
            assert support['human_ids']==hid and len(hid)==23
            aid=support['ai_pool_ids'];ix=np.asarray(support['ai_panel_indices'])
            assert ix.shape==(1000,23)
            hlabels=[labels[records[u]['literature_nearest_pmids'][0]] for u in hid]
            alabels=np.array([labels[records[u]['literature_nearest_pmids'][0]] for u in aid])
            if 'full_space_regions' not in row:
                assert row.get('region_policy') is None,'Missing sensitivity provenance'
                row['full_space_regions']=row['regions'];row['human_full_space_regions']=row['human_regions']
            row['human_regions']=effective_regions(hlabels)
            row['regions']=_summary([effective_regions(alabels[d]) for d in ix])
            row['region_policy']=p['literature_region_policy']
            A=np.array([records[u]['vector'] for u in aid]);A/=np.linalg.norm(A,axis=1,keepdims=True)
            cross[row['condition']]=1-np.clip(H@A.T,-1,1);draws[row['condition']]=ix
        hh=1-np.clip(H@H.T,-1,1);np.fill_diagonal(hh,0)
        all23[encoder]=core_edge_from_distances(hh,cross,draws)
        all23[encoder]['human_ids']=hid
        for uid,r in records.items():
            pmid=r['literature_nearest_pmids'][0]
            assignments.append({'encoder':encoder,'sample_uid':uid,'origin':r['origin'],'condition':r.get('condition'),
                                'nearest_pmid':pmid,'reported_region':labels[pmid],'full_space_region':r['region_id']})
    data['all23_core_edge']=all23
    data['reporting']={**p,'labels_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                       'encoder_order':[p['primary_encoder'],*p['robustness_encoders']]}
    return assignments
