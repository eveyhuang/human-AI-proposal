"""Attach frozen literature-only region and neighbour metadata to vectors."""
import json
from pathlib import Path
import numpy as np
from NOVO.provenance import canonical_hash, write_json


def attach(report, manifest_path, output_dir=None):
    manifest = json.loads(Path(manifest_path).read_text())
    if manifest['encoder_key'] != report['encoder_key']:
        raise ValueError('Literature and proposal encoders must match')
    literature = np.load(manifest['files']['vectors.npy'], mmap_mode='r')
    regions = np.load(manifest['files']['regions.npy'])
    index = json.loads(Path(manifest['article_index']).read_text())
    if len(literature) != len(regions) or len(index) != len(regions):
        raise ValueError('Literature map identity mismatch')
    rows = [r for r in report['embeddings'] if r.get('vector') is not None]
    k = min(10, len(literature))
    for start in range(0, len(rows), 64):
        group = rows[start:start+64]
        queries = np.asarray([r['vector'] for r in group], dtype=np.float32)
        if queries.shape[1] != literature.shape[1]:
            raise ValueError('Incompatible literature vector dimensions')
        queries /= np.linalg.norm(queries, axis=1, keepdims=True)
        scores = queries @ literature.T
        for row, similarities in zip(group, scores):
            nearest = np.argpartition(-similarities, k-1)[:k]
            nearest = nearest[np.lexsort((nearest, -similarities[nearest]))]
            row.update(region_id=int(regions[nearest[0]]),
                       mesh_terms=sorted({term for i in nearest for term in index[i]['mesh_terms']}),
                       literature_nearest_pmids=[index[i]['pmid'] for i in nearest],
                       literature_nearest_distances=[float(1-similarities[i]) for i in nearest],
                       literature_corpus_hash=manifest['corpus_hash'], literature_map_hash=manifest['map_hash'])
    report['literature_mapping'] = {k: manifest[k] for k in
        ('encoder_key','corpus_hash','map_hash','n_regions_total','policy')}
    report['manifest_hash'] = canonical_hash(report['embeddings'])
    if output_dir is not None:
        write_json(Path(output_dir)/'embeddings.json', report['embeddings'])
        write_json(Path(output_dir)/'preparation.json', report)
    return report
