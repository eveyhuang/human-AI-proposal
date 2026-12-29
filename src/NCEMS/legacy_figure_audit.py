"""Controlled region-label sensitivity and legacy all-23 core/edge reproduction.

Uses current P05 vectors and the exact production sampling registry. No providers,
new embeddings, fitted regions, or scientific-equivalence labels are involved.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from .pooled_figures import _array_records

CONDITIONS = ('G-independent', 'G-sequential-different', 'G-persona')
LABELS = ('Independent', 'Sequential', 'Persona')
ENCODERS = ('specter2', 'biolinkbert')


def effective_regions(labels):
    """Legacy categorical inverse Simpson, excluding the historical -1 bin."""
    labels = np.asarray(labels)
    labels = labels[labels != -1]
    if not len(labels):
        return float('nan')
    counts = np.unique(labels, return_counts=True)[1]
    return float(len(labels)**2 / np.sum(counts**2))


def core_edge_from_distances(hh, cross_by_condition, draws_by_condition):
    """Same threshold, centroid, kNN, density, and bidirectional misses as legacy.

    Rows of every cross matrix must use the same human order; draw indices address
    columns of their condition's matrix. Repeated draws are not independent data.
    """
    hh = np.asarray(hh, dtype=float)
    n = len(hh)
    assert hh.shape == (n, n) and n >= 4
    assert np.allclose(hh, hh.T) and np.allclose(np.diag(hh), 0)
    off = hh.copy()
    np.fill_diagonal(off, np.inf)
    threshold = float(np.quantile(off.min(axis=1), .9))
    centroid = np.sqrt(np.clip(2 * hh.mean(axis=1) - hh.mean(), 0, None))
    density = (hh <= threshold).sum(axis=1) - 1
    knn3 = np.sort(off, axis=1)[:, :3].mean(axis=1)
    by_condition = {}
    for condition, cross in cross_by_condition.items():
        cross = np.asarray(cross)
        draws = np.asarray(draws_by_condition[condition], dtype=int)
        assert cross.shape[0] == n and draws.shape[1] == n
        assert all(len(np.unique(ix)) == n for ix in draws)
        assert draws.min() >= 0 and draws.max() < cross.shape[1]
        misses = np.asarray([cross[:, ix].min(axis=1) > threshold for ix in draws])
        reverse = (cross.min(axis=0) > threshold)[draws].mean(axis=1)
        by_condition[condition] = {
            'human_miss_probability': misses.mean(axis=0).tolist(),
            'human_only_fraction': float(misses.mean()),
            'human_only_draws': misses.mean(axis=1).tolist(),
            'ai_only_fraction': float(reverse.mean()), 'ai_only_draws': reverse.tolist(),
        }
    miss = np.mean([r['human_miss_probability'] for r in by_condition.values()], axis=0)
    # Preserve the original NumPy argsort rule, including its arbitrary tied ranks.
    order = np.argsort(-density)
    tertiles = np.array_split(order, 3)
    tie_boundaries = [int(density[order[b-1]]) for b in (len(tertiles[0]), len(tertiles[0])+len(tertiles[1]))
                      if density[order[b-1]] == density[order[b]]]
    # Quantify arbitrariness of equal-density splits; these are not confidence intervals.
    rng = np.random.default_rng(42)
    tie_draws = np.array([[miss[t].mean() for t in np.array_split(np.lexsort((rng.random(n), -density)), 3)]
                         for _ in range(1000)])
    return {
        'threshold_q90': threshold, 'n_human': n,
        'human_loo_miss_fraction_n_minus_1': float((off.min(axis=1) > threshold).mean()),
        'centroid_distance': centroid.tolist(), 'knn3_distance': knn3.tolist(),
        'local_density': density.tolist(), 'mean_miss_probability': miss.tolist(),
        'rho_centroid': float(spearmanr(centroid, miss).statistic),
        'rho_knn3': float(spearmanr(knn3, miss).statistic),
        'rho_density': float(spearmanr(density, miss).statistic),
        'tertile_indices': [t.tolist() for t in tertiles],
        'tertile_miss_fraction': [float(miss[t].mean()) for t in tertiles],
        'density_ties_at_boundaries': tie_boundaries,
        'tertile_random_tie_break_min': tie_draws.min(axis=0).tolist(),
        'tertile_random_tie_break_max': tie_draws.max(axis=0).tolist(),
        'conditions': by_condition,
    }


def _save(fig, directory, name):
    for ext in ('png', 'pdf', 'svg'):
        fig.savefig(directory / f'{name}.{ext}', dpi=220, bbox_inches='tight')


def plot_core(result, encoder, directory):
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(12, 6), layout='constrained')
    grid = fig.add_gridspec(2, 2, width_ratios=(1.3, 1))
    ax, top, bottom = fig.add_subplot(grid[:, 0]), fig.add_subplot(grid[0, 1]), fig.add_subplot(grid[1, 1])
    x = np.asarray(result['centroid_distance']); y = np.asarray(result['mean_miss_probability']) * 100
    ax.scatter(x, y, c=y, cmap='Blues', vmin=0, vmax=100, edgecolor='#333333', s=65)
    xx = np.linspace(x.min(), x.max(), 50)
    ax.plot(xx, np.polyval(np.polyfit(x, y, 1), xx), ls='--', color='#555555')
    ax.set(xlabel='Distance from human centroid', ylabel='AI samples missing this human proposal (%)',
           ylim=(-4, 104), title=f"A  All 23 human proposals · Spearman ρ = {result['rho_centroid']:.2f}")
    vals = np.array(result['tertile_miss_fraction']) * 100
    top.bar(range(3), vals, color=['#bdd7e7', '#6baed6', '#2171b5'])
    for i, value in enumerate(vals): top.text(i, value + 2, f'{value:.1f}%', ha='center', fontsize=9)
    top.set(xticks=range(3), xticklabels=['Core (8)', 'Middle (8)', 'Edge (7)'],
            ylim=(0, 110), ylabel='Mean missed (%)', title='B  Human local-density tertiles')
    positions = np.arange(3); width = .35
    for offset, key, color, label in [(-width/2, 'human_only_fraction', '#be5448', 'Human with no AI match'),
                                    (width/2, 'ai_only_fraction', '#367da8', 'AI with no human match')]:
        values = [100 * result['conditions'][c][key] for c in CONDITIONS]
        bottom.bar(positions + offset, values, width, color=color, label=label)
        for p, v in zip(positions + offset, values): bottom.text(p, v + 1.5, f'{v:.1f}', ha='center', fontsize=8)
    bottom.set(xticks=positions, xticklabels=LABELS, ylim=(0, 105), ylabel='Unmatched proposals (%)',
               title='C  Bidirectional unmatched proportions')
    bottom.legend(fontsize=8, loc='upper right')
    for panel in (ax, top, bottom):
        panel.spines[['top', 'right']].set_visible(False); panel.grid(axis='y', alpha=.15)
    name = 'BioLinkBERT' if encoder == 'biolinkbert' else 'SPECTER2'
    fig.suptitle(f'All-23 core–edge reproduction · {name}\nP05 abstracts · pooled models · 1,000 matched AI samples per condition', fontsize=14)
    tie_note = ' Tertiles split tied densities; see saved sensitivity ranges.' if result['density_ties_at_boundaries'] else ''
    fig.supxlabel('Geometric matches, not scientific idea identities. Miss rates average the three conditions equally.' + tie_note, fontsize=8)
    _save(fig, directory, 'fig3_core_edge_' + encoder)
    if encoder == 'specter2':
        import shutil
        for ext in ('png','pdf','svg'):
            shutil.copy2(directory/f'fig3_core_edge_{encoder}.{ext}',directory/f'fig3_core_edge.{ext}')
    plt.close(fig)


def plot_regions(rows, directory):
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), layout='constrained')
    for ax, encoder in zip(axes, ENCODERS):
        rr = [r for r in rows if r['encoder'] == encoder]
        for offset, map_name, color, label in [(-.18, 'current_kmeans', '#7d9db4', 'Current full-space regions'),
                                              (.18, 'archived_bertopic', '#d0854b', 'Archived BERTopic regions')]:
            current = [r for r in rr if r['map'] == map_name]
            h = current[0]['human_effective_regions']
            vals = [h] + [r['ai_mean'] for r in current]
            xs = np.arange(4) + offset
            ax.bar(xs, vals, .35, color=color, label=label)
            lo = [r['ai_low'] for r in current]; hi = [r['ai_high'] for r in current]
            for p, v, upper in zip(xs, vals, [h]+hi): ax.text(p, upper+.08, f'{v:.2f}', ha='center', fontsize=8)
            ax.errorbar(xs[1:], vals[1:], yerr=[np.array(vals[1:])-lo, np.array(hi)-vals[1:]],
                        fmt='none', color='#444444', capsize=2, lw=.8)
        ax.set(xticks=range(4), xticklabels=['Human', *LABELS], ylabel='Effective occupied regions',
               title='BioLinkBERT' if encoder == 'biolinkbert' else 'SPECTER2', ylim=(0, 9))
        ax.spines[['top', 'right']].set_visible(False); ax.legend(fontsize=8)
    fig.suptitle('Literature-map sensitivity · change labels, hold nearest articles fixed', fontsize=14)
    fig.supxlabel('Same P05 vectors, literature retrieval and 1,000 size-23 samples. Bars: mean; whiskers: subsampling range.', fontsize=9)
    _save(fig, directory, 'fig3_regions_map_sensitivity'); plt.close(fig)


def validate_archived_parity(base):
    """Compare against the original algorithm, adapting only relocated input paths."""
    import core_edge_analysis as legacy
    def relocated_load(condition, branch):
        p = base/condition/'proposals'/branch
        d = np.load(p/'proposal_pairwise_cosine_full.npy')
        m = pd.read_csv(p/'proposal_master.csv')
        h = np.flatnonzero(m.source_group == 'Human'); a = np.flatnonzero(m.source_group != 'Human')
        return d,h,a,m.iloc[h].reset_index(drop=True),p
    d,h,_,_,_ = relocated_load('baseline','rephrased'); cross = {}; draws = {}
    for condition in legacy.CONDITIONS:
        distances,hi,ai,_,p = relocated_load(condition,'rephrased')
        cross[condition] = distances[np.ix_(hi,ai)]
        absolute = np.load(p/'subsample_idx_ai_n23_seed42.npy')
        lookup = {v:i for i,v in enumerate(ai)}
        draws[condition] = np.array([[lookup[v] for v in row] for row in absolute])
    new = core_edge_from_distances(d[np.ix_(h,h)],cross,draws)
    original_load = legacy._load
    try:
        legacy._load = relocated_load
        old_table,old = legacy.compute('rephrased')
    finally:
        legacy._load = original_load
    # Archived arithmetic was float32; the new implementation computes in float64.
    np.testing.assert_allclose(new['centroid_distance'],old_table.centroid_dist,atol=2e-7,rtol=0)
    np.testing.assert_allclose(new['mean_miss_probability'],old_table.miss_rate_mean,atol=1e-12,rtol=0)
    np.testing.assert_allclose(new['tertile_miss_fraction'],np.array(old['tertile_miss_core_mid_edge'])/100,atol=1e-12)
    assert np.isclose(new['rho_centroid'],old['rho_centroid_dist'])
    assert np.isclose(new['threshold_q90'],old['yardstick_q90'],atol=1e-8)
    for c in legacy.CONDITIONS:
        assert np.isclose(new['conditions'][c]['human_only_fraction'],old['human_only'][c])
        assert np.isclose(new['conditions'][c]['ai_only_fraction'],old['ai_only'][c])
    return {'legacy_core_parity_passed':True,'legacy_core_summary':old,
            'centroid_absolute_tolerance_float32_vs_float64':2e-7,
            'path_adapter':'Only the legacy _load function is adapted to relocated data/NCEMS-data/prepared.',
            'production_region_draws_reproduced':6000}


def write_report(audit, out, production):
    lines = ['# NCEMS production-method audit and Figure 3 reproduction — December 8, 2026', '',
      'This is a post-hoc descriptive supplement on the current P05 representations. Existing production Figure 3 and its held-out analysis are retained. No new provider calls or embeddings were made.', '',
      '## Evenness: retained metric, small implementation changes', '',
      'Both versions integrate K(r) minus the mean K(r) of same-size samples from the pooled human/AI cloud. K(r) is the average number of other proposals within cosine distance r. Positive excess means more clumping (less evenness), not more evenness. This is a geometric operationalization, not categorical entropy and not a pure measure independent of spread.', '',
      'Legacy: 20 empirical quantile radii from the 1st–50th percentiles; 999 null draws. Current pooled production: 32 evenly spaced radii between those same quantile endpoints; 1,000 null draws and a different seeded RNG. Both use 1,000 size-23 AI panels. Current per-model tables use different smaller draw settings and are not the source of the pooled figure.', '',
      'The archived plan already prescribes this metric (diversity_facets_design_spec_v2 §7; analysis_plan_v2 §4). NCEMS retains it at §4. The grid/RNG changes are implementation choices, not changes requested by Matt. The archived production title hardcodes P=.001; its pooled table computes a tail proportion across AI subsamples, not independent experimental replication. Current descriptive_v1 does not reuse that p-value.', '',
      '| Encoder | Condition | Current human / AI | Legacy grid and null on current inputs: human / AI |',
      '|---|---|---:|---:|']
    for r in audit['evenness_implementation_sensitivity']:
        lines.append(f"| {r['encoder']} | {r['condition']} | {r['current_human']:.4f} / {r['current_ai']:.4f} | {r['legacy_grid_null_human']:.4f} / {r['legacy_grid_null_ai']:.4f} |")
    lines += ['', '## Literature: same corpus, different representations and partition', '',
      'All 39,538 PMIDs, titles and abstracts are identical across the stored old and current corpus. The old literature input adds Title:/Abstract: labels. Its saved BioLinkBERT vectors use the legacy CLS pipeline, truncating at 512 tokens. Current literature joins title and abstract without those labels, pools all content tokens over 448-token overlapping chunks, and normalizes. The checkpoint family is the same; the measurement operation is not.', '',
      'For region retrieval, the old proposal input is the rephrased abstract (all 23 human abstract_text fields equal rephrased_abstract), encoded with CLS. Current retrieval uses the P05 scientific abstract with complete-content token-mean pooling. Full rephrased proposals were used for old proposal-only geometry, not old literature retrieval.', '',
      'The old BERTopic builder ALSO uses MiniBatchKMeans with 12 groups, after a five-dimensional UMAP reduction. Current maps fit MiniBatchKMeans directly on full-space normalized literature vectors, separately for each encoder; 12 retains the historical resolution. This is not a switch from density clustering to KMeans. The current plan records the choice; re-encoding compatible literature is required, but replacing the partition was not required by reviewer feedback. No validation establishes either partition as scientifically superior.', '',
      'The controlled sensitivity keeps current proposal/literature vectors and nearest articles fixed, then looks up the archived label by PMID. It transfers fixed article labels, not old vectors or centroids into a new vector space. It does not refit BERTopic or reproduce the entire old representation pipeline.', '',
      '| Encoder / region labels | Human | Independent AI | Sequential AI | Persona AI |', '|---|---:|---:|---:|---:|']
    for e in ENCODERS:
        for m in ('current_kmeans','archived_bertopic'):
            rs = [r for r in audit['region_results'] if r['encoder']==e and r['map']==m]
            lines.append(f"| {e} / {m} | {rs[0]['human_effective_regions']:.3f} | " + ' | '.join(f"{r['ai_mean']:.3f}" for r in rs) + ' |')
    lines += ['', 'For BioLinkBERT, the human crossed check is: old nearest articles + old labels 4.944; old nearest articles + new labels 5.038; new nearest articles + old labels 4.372; new nearest articles + new labels 1.434. Only 1/23 human proposals retains its nearest article. With new labels, 19/23 proposals fall in one region and two each in two others; inverse Simpson is 529/369 = 1.434. Retrieval and partition interact, so the total difference cannot be uniquely assigned to only one cause.', '',
      'Neither the absolute effective-region count nor the direction of the BioLinkBERT human/AI contrast is invariant to the literature partition. The archived partition restores lower AI effective-region occupancy under both encoders; this is sensitivity evidence, not grounds to choose the partition because it supports a preferred conclusion.', '',
      '## Why nine held-out targets?', '',
      'NOVO §Core–edge calibration calls for disjoint C (peripherality/calibration), H (human reference), T (targets), and an equally sized AI reference A. NCEMS adopts it at §6 and fixes C=6, H=8, T=9 in its execution settings. Matt explicitly questions human sample-size stability and idea-count interpretation, but does not request this split or the removal of all-23 displays. The v2 plan already acknowledges shared human geometry/thresholds and rejects the old claim that peripherality and misses share no inputs.', '',
      'The benefit is an explicit human omission baseline for the same held-out targets, with equal human/AI reference sizes and no target entering threshold fitting. The cost is a threshold estimated from six calibration distances, eight-item references, only nine tested proposals, one fixed split and unstable estimates. It asks a different question and does not establish scientific equivalence or independent geometry. NOVO envisages frozen rotations; current NCEMS uses one split. Nine is an implementation allocation, not a reviewer requirement or a validated optimum.', '',
      '## All-23 reproduction', '',
      'Methods: use all 23 current P05 abstracts, human 90th-percentile leave-one-out nearest-neighbor cosine distance as the cutoff, Euclidean distance to the centroid of normalized human vectors, mean distance to three nearest humans and neighbor-count density. Apply the exact production registry of 1,000 without-replacement size-23 pooled AI samples per condition. Calculate per-human miss probabilities and both unmatched directions; average the three conditions equally for the scatter and density tertiles. Correlations are descriptive. The old ~10% chance line is omitted: a percentile-derived human diagnostic is not a universal chance model.', '',
      '| Encoder | Centroid–miss Spearman | Density–miss Spearman | Core missed | Middle missed | Edge missed |',
      '|---|---:|---:|---:|---:|---:|']
    for e,r in audit['core_edge'].items():
        lines.append(f"| {e} | {r['rho_centroid']:.3f} | {r['rho_density']:.3f} | "+' | '.join(f'{v:.1%}' for v in r['tertile_miss_fraction'])+' |')
    lines += ['', '| Encoder | Condition | Human without AI match | AI without human match |', '|---|---|---:|---:|']
    for e,r in audit['core_edge'].items():
        for c,v in r['conditions'].items():
            lines.append(f"| {e} | {c} | {v['human_only_fraction']:.1%} | {v['ai_only_fraction']:.1%} |")
    lines += ['', 'BioLinkBERT supports a monotonic core-to-edge pattern. SPECTER2 has a positive continuous peripherality association but nonmonotonic density tertiles. Its equal-density ties cross both tertile boundaries: across 1,000 random tie breaks, core omission spans 18.2–25.6%, middle 8.9–19.2%, edge 57.3–60.7%. BioLinkBERT has no ties at its boundaries. Arbitrary tie splitting must not be interpreted as a substantive ordering.', '',
      'Validation: the new function reproduces the archived core/edge outputs when given the archived distance matrices and sample memberships (centroid float32/float64 tolerance 2e-7; miss rates and tertiles agree). It also reproduces all 6,000 current literature-region draw values. Four targeted unit tests check categorical counts, cutoff inclusivity, bidirectional coverage, centroid geometry and invalid samples.', '',
      '## Reproduce and inspect', '',
      'Run `.venv/bin/python scripts/ncems/reproduce_legacy_fig3.py` from the repository root, or execute `notebooks-NCEMS/07_legacy_figure_audit.ipynb`. Results and proposal-level tables are in `results-NCEMS/NCEMS/ncems_20261123_full_seqreviews_v2/ncems_20261124_complete_v3/legacy_figure_audit_20261208/`.', '',
      'Figures in the production folder (PNG/PDF/SVG): `fig3_core_edge` (SPECTER2 primary alias, updated December 9), `fig3_core_edge_biolinkbert` (robustness), `fig3_core_edge_specter2`, and `fig3_regions_map_sensitivity`. The core/edge figure shows the all-23 scatter, density tertiles, and bidirectional unmatched proportions. The map sensitivity figure compares full-space and archived labels using identical current matches; whiskers are panel-selection ranges, not population confidence intervals. The December 9 reporting decision promotes archived labels and SPECTER2 to main reporting; the numerical audit remains unchanged.', '']
    (out/'findings.md').write_text('\n'.join(lines))
    (production/'legacy_fig3_captions_and_results.md').write_text('\n'.join(lines))
    files = [p for stem in ('fig3_core_edge','fig3_core_edge_biolinkbert','fig3_core_edge_specter2','fig3_regions_map_sensitivity')
             for p in [production/f'{stem}.{ext}' for ext in ('png','pdf','svg')]]
    (production/'legacy_fig3_manifest.json').write_text(json.dumps({'results':str(out/'results.json'),
        'sampling_registry_sha256':audit['registry_sha256'], 'files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}},indent=2)+'\n')


def run(root):
    root = Path(root).resolve()
    production = root / 'results-NCEMS/figures/production'
    production_data = json.loads((production/'pooled_results.json').read_text())
    registry_path = production/'sampling_registry.json'
    registry = json.loads(registry_path.read_text())
    meta = production_data['metadata']
    base = root/'data/NCEMS-data/prepared'
    prepared = base/meta['analysis_version']/meta['run_id']
    out = root/'results-NCEMS/NCEMS'/meta['run_id']/meta['analysis_version']/'legacy_figure_audit_20261208'
    out.mkdir(parents=True, exist_ok=True)
    old_index_path = base/'literature/literature_article_index.csv'
    old_index = pd.read_csv(old_index_path, dtype={'pmid':str}).fillna('')
    topic_path = base/'literature/lit_bertopic_assignments.csv'
    old_topics = pd.read_csv(topic_path, dtype={'pmid':str}).set_index('pmid')['bertopic_topic'].to_dict()
    assert len(old_topics) == len(old_index) == 39538
    lit_base = base/'ncems_20261124_observed_v1/literature'
    new_index = json.loads((lit_base/'article_index.json').read_text())
    new_corpus = json.loads((root/'data/NCEMS-data/literature/relevant-corpus-from-pubmed.json').read_text())['articles']
    by_pmid = {str(r['pmid']):r for r in new_corpus}
    assert set(old_index.pmid) == set(by_pmid) == set(old_topics)
    audit = {'status':'post_hoc_descriptive', 'metadata':meta, 'registry_sha256':hashlib.sha256(registry_path.read_bytes()).hexdigest(),
             'source_hashes':{}, 'corpus':{'n':len(old_index), 'same_pmids':True,
             'identical_titles':sum(r.title == str(by_pmid[r.pmid].get('title','')) for r in old_index.itertuples()),
             'identical_abstracts':sum(r.abstract == str(by_pmid[r.pmid].get('abstract','') or '') for r in old_index.itertuples())},
             'interpretation':'Unvalidated geometry. Sampling ranges and correlations are descriptive; no new p-values.',
             'core_edge':{}, 'human_map_crossovers':{}, 'region_partition_agreement':{}}
    region_rows = []; region_draws = {}; assignment_rows = []; evenness_rows = []
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score
    old_master = pd.read_csv(base/'baseline/proposals/rephrased/proposal_master.csv')
    old_nn = np.load(base/'baseline/proposals/rephrased/proposal_to_literature_knn.npz')['neighbor_idx'][:,0]
    old_article_pmids = old_index.set_index('article_idx').pmid.to_dict()
    old_human_pmids = {'ncems:human:'+r.proposal_uid.replace('::', ':'):old_article_pmids[int(old_nn[i])]
                       for i, r in old_master.iterrows() if r.source_group == 'Human'}
    for encoder in ENCODERS:
        path = prepared/encoder/'proposals/embeddings.json'
        audit['source_hashes'][str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
        rows = {r['sample_uid']:r for r in _array_records(path) if r['component']=='whole' and r['stance']=='whole' and r.get('vector') is not None}
        hid = registry['proposal|G-independent|whole']['human_ids']
        assert len(hid) == 23 and set(hid) == set(old_human_pmids)
        H = np.array([rows[u]['vector'] for u in hid]); H /= np.linalg.norm(H, axis=1, keepdims=True)
        hh = 1 - np.clip(H@H.T, -1, 1); np.fill_diagonal(hh, 0)
        new_regions = np.load(lit_base/encoder/'regions.npy')
        new_labels = {r['pmid']:int(v) for r,v in zip(new_index,new_regions)}
        old_full = [old_topics[r['pmid']] for r in new_index]
        audit['region_partition_agreement'][encoder] = {'ARI':float(adjusted_rand_score(old_full,new_regions)),
            'NMI':float(normalized_mutual_info_score(old_full,new_regions))}
        h_pmids = [rows[u]['literature_nearest_pmids'][0] for u in hid]
        audit['human_map_crossovers'][encoder] = {
            'old_neighbors_old_labels':effective_regions([old_topics[old_human_pmids[u]] for u in hid]),
            'old_neighbors_new_labels':effective_regions([new_labels[old_human_pmids[u]] for u in hid]),
            'new_neighbors_old_labels':effective_regions([old_topics[p] for p in h_pmids]),
            'new_neighbors_new_labels':effective_regions([new_labels[p] for p in h_pmids]),
            'same_nearest_pmid_count':sum(old_human_pmids[u] == p for u,p in zip(hid,h_pmids)),
            'new_label_human_counts':dict(Counter(str(new_labels[p]) for p in h_pmids)),
            'old_label_human_counts':dict(Counter(str(old_topics[p]) for p in h_pmids))}
        cross = {}; draws = {}
        for condition in CONDITIONS:
            support = registry['proposal|'+condition+'|whole']; assert support['human_ids'] == hid
            aid = support['ai_pool_ids']; ix = np.array(support['ai_panel_indices'])
            assert ix.shape == (1000,23)
            A = np.array([rows[u]['vector'] for u in aid]); A /= np.linalg.norm(A, axis=1, keepdims=True)
            cross[condition] = 1 - np.clip(H@A.T,-1,1); draws[condition] = ix
            # Isolate the legacy grid/null implementation on CURRENT inputs.
            from diversity_inference import _radii_from_pooled, _null_curves_from_pool
            from diversity_facets import ripley_K, ripley_excess_area
            pool = np.vstack((H,A)); radii = _radii_from_pooled(pool)
            null = _null_curves_from_pool(pool,radii,n=23,B=999,seed=42,curve_fn=ripley_K).mean(axis=0)
            old_grid_h = ripley_excess_area(H,radii,null)
            old_grid_a = np.mean([ripley_excess_area(A[d],radii,null) for d in ix])
            original = next(r for r in production_data['proposals'] if r['encoder_key']==encoder and r['condition']==condition and r['component']=='whole')
            evenness_rows.append({'encoder':encoder,'condition':condition,'current_human':original['human_neighbor_excess'],
                'current_ai':original['neighbor_excess']['mean'],'legacy_grid_null_human':old_grid_h,
                'legacy_grid_null_ai':float(old_grid_a),'interpretation':'Same current vectors and production AI panels; only radius grid and pooled reference RNG/count change.'})
            for map_name, labels in [('current_kmeans',new_labels),('archived_bertopic',old_topics)]:
                human_labels = [labels[p] for p in h_pmids]
                ai_labels = np.array([labels[rows[u]['literature_nearest_pmids'][0]] for u in aid])
                values = np.array([effective_regions(ai_labels[d]) for d in ix])
                h_eff = effective_regions(human_labels)
                region_rows.append({'encoder':encoder,'condition':condition,'map':map_name,
                    'human_effective_regions':h_eff,'ai_mean':float(values.mean()),'ai_low':float(np.quantile(values,.025)),
                    'ai_high':float(np.quantile(values,.975)), 'ai_human_ratio':float(values.mean()/h_eff)})
                region_draws['|'.join((encoder,condition,map_name))] = values.tolist()
                if map_name == 'current_kmeans':
                    original = next(r for r in production_data['proposals'] if r['encoder_key']==encoder and r['condition']==condition and r['component']=='whole')
                    assert np.isclose(h_eff,original.get('human_full_space_regions',original['human_regions']))
                    assert np.allclose(values,original.get('full_space_regions',original['regions'])['draws'])
        result = core_edge_from_distances(hh,cross,draws); result['human_ids'] = hid
        masters = {r['sample_uid']:r for r in json.loads((prepared/encoder/'proposals/proposal_master.json').read_text())}
        table = []
        for i,uid in enumerate(hid):
            r = masters[uid]
            item = {'sample_uid':uid,'title':r['title'],'funding_status':r['raw_record'].get('proposal_status'),
                    'centroid_distance':result['centroid_distance'][i],'knn3_distance':result['knn3_distance'][i],
                    'local_density':result['local_density'][i],'mean_miss_probability':result['mean_miss_probability'][i]}
            item.update({c:result['conditions'][c]['human_miss_probability'][i] for c in CONDITIONS}); table.append(item)
        pd.DataFrame(table).to_csv(out/f'core_edge_{encoder}.csv',index=False)
        audit['core_edge'][encoder] = result
        for uid,r in rows.items():
            pmid = r['literature_nearest_pmids'][0]
            assert new_labels[pmid] == r['region_id']
            assignment_rows.append({'encoder':encoder,'sample_uid':uid,'origin':r['origin'],'condition':r.get('condition'),
                'nearest_pmid':pmid,'current_region':new_labels[pmid],'archived_bertopic_region':old_topics[pmid]})
        plot_core(result,encoder,production)
    audit['region_results'] = region_rows
    audit['evenness_implementation_sensitivity'] = evenness_rows
    audit['source_hashes'][str(topic_path.relative_to(root))] = hashlib.sha256(topic_path.read_bytes()).hexdigest()
    pd.DataFrame(region_rows).to_csv(out/'region_sensitivity.csv',index=False)
    pd.DataFrame(assignment_rows).to_csv(out/'proposal_region_assignments.csv',index=False)
    pd.DataFrame(evenness_rows).to_csv(out/'evenness_implementation_sensitivity.csv',index=False)
    (out/'region_draws.json').write_text(json.dumps(region_draws))
    (out/'results.json').write_text(json.dumps(audit,indent=2,allow_nan=False)+'\n')
    plot_regions(region_rows,production)
    validation = validate_archived_parity(base)
    (out/'validation.json').write_text(json.dumps(validation,indent=2,allow_nan=False)+'\n')
    write_report(audit,out,production)
    return out, audit
