"""Offline concept inventories from the saved 56-call proposal embeddings."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform

from NCEMS.idea_inventory import ENCODERS, VIEWS, digest, distinct_counts, rarefaction
from NCEMS.pooled_figures import _array_records

RUN = "novo_56calls_20261130_v1"
VERSION = "concept_inventory_20261201"
GROUPS = ("human", "G-independent", "G-sequential-different", "G-persona")
LABELS = ("Human", "Independent", "Sequential", "Persona")
GRID = np.round(np.arange(.70, .9951, .0025), 5)
DETAIL = (.90, .925, .95, .975)
SEED = 20261201
DRAWS = 200
SCOPES = {
    "shared": GROUPS,
    "independent_all": GROUPS[:2],
    "persona_all": (GROUPS[0], GROUPS[3]),
    "sequential_all": (GROUPS[0], GROUPS[2]),
    "sequential_complete": (GROUPS[0], GROUPS[2]),
}


def read(path):
    return json.loads(Path(path).read_text())


def data_roots(root):
    return root / "data/NOVO-data/prepared", root / "results-NOVO" / RUN / VERSION


def load_metadata(root):
    prepared, _ = data_roots(root)
    config = read(root / "configs/novo" / f"{RUN}.json")
    initial = "novo_12calls_20261128_v1"
    original = set(read(root / "configs/novo" / f"{initial}.json")["calls"])
    coverage_path = prepared / RUN / "coverage.json"
    complete = {r["call_id"] for r in read(coverage_path) if r["p03_complete"]}
    metadata = {}
    files = [coverage_path, root / "configs/novo" / f"{RUN}.json",
             root / "configs/novo" / f"{initial}.json"]
    for call in config["calls"]:
        path = prepared / RUN / call / "proposal_measurements.json"
        files.append(path)
        for row in _array_records(path):
            uid = row["sample_uid"]
            assert uid not in metadata and row["call_id"] == call
            metadata[uid] = (call, row["condition"], row.get("slot_index"),
                             row.get("matched_human_proposal_uid"))
    assert len(metadata) == 6868 and len(config["calls"]) == 56 and len(complete) == 12
    return config, initial, original, complete, metadata, files


def load_vectors(prepared, calls, initial, original, encoder, metadata):
    views = defaultdict(dict)
    hashes = {}
    files = []
    for call in calls:
        path = prepared / (initial if call in original else RUN) / call / encoder / "proposal_embeddings.json"
        files.append(path)
        for row in _array_records(path):
            view, uid = row["component"], row["sample_uid"]
            if view not in VIEWS or row["stance"] != "whole" or not row["vector"]:
                continue
            expected = "scientific_abstract_v1" if view == "whole" else "extracted_provisional"
            assert row["representation"] == expected and row["encoder_key"] == encoder
            assert uid not in views[view] and metadata[uid][:2] == (call, row["condition"])
            views[view][uid] = np.asarray(row["vector"], dtype=np.float64)
            hashes[view, uid] = row["source_hash"]
    assert len(hashes) == 40676
    return views, hashes, files


def make_panels(buckets, persona_humans, complete, rng):
    """Share sample membership across encoders and both cluster definitions."""
    panels = {}
    eligible = {}
    for scope, groups in SCOPES.items():
        for call, available in sorted(buckets.items()):
            if scope == "sequential_complete" and call not in complete:
                continue
            pools = {g: available.get(g, []) for g in groups}
            if GROUPS[3] in groups:
                pools["human"] = [i for i in pools["human"] if i in persona_humans]
            n = min(map(len, pools.values()))
            if n < 2:
                continue
            eligible[scope, call] = pools
            panels[scope, call] = {
                g: np.tile(pool, (DRAWS, 1)) if len(pool) == n else
                np.stack([rng.choice(pool, n, replace=False) for _ in range(DRAWS)])
                for g, pool in pools.items()
            }
    return panels, eligible


def tree_from_similarity(similarity):
    distances = 1 - similarity
    np.maximum(distances, 0, out=distances)
    return linkage(squareform(distances, checks=False), method="complete")


def cut(tree, threshold):
    # Preserve the NCEMS rule of strictly exceeding the displayed threshold.
    return fcluster(tree, t=np.nextafter(1-threshold, -np.inf), criterion="distance") - 1


def frequency(labels):
    return Counter(Counter(np.asarray(labels).tolist()).values())


def recurrence(panels, cluster_counts):
    """Expected number of clusters represented in exactly k matched proposals."""
    totals = Counter()
    for panel, count in zip(panels, cluster_counts):
        observed = frequency(panel)
        assert sum(k * v for k, v in observed.items()) == len(panel)
        assert sum(observed.values()) == count
        totals.update(observed)
    return {k: n / len(panels) for k, n in sorted(totals.items())}


def scope_info(scope, samples):
    calls = {call for key, call in samples if key == scope}
    return len(calls), sum(next(iter(samples[scope, c].values())).shape[1] for c in calls)


def summarize_calls(frame):
    frame = frame.assign(groups_per_100=100 * frame.mean_clusters / frame.matched_n)
    keys = ["encoder", "view", "scope", "group", "threshold"]
    summary = frame.groupby(keys, sort=False, as_index=False).agg(
        calls=("call", "size"), matched_n=("matched_n", "sum"),
        mean_clusters=("mean_clusters", "mean"), groups_per_100=("groups_per_100", "mean"))
    baseline = summary[summary.group == "human"][keys[:-2] + ["threshold", "groups_per_100"]]
    return summary.merge(baseline.rename(columns={"groups_per_100": "human_groups_per_100"}),
                         on=keys[:-2] + ["threshold"], validate="many_to_one").assign(
        gap=lambda t: t.groups_per_100 - t.human_groups_per_100)


def record_full_inventory(labels, ids, metadata, context, out):
    members = defaultdict(list)
    for uid, cluster in zip(ids, labels):
        call, group, _, _ = metadata[uid]
        members[int(cluster)].append((uid, call, group))
    for cluster, entries in members.items():
        counts = Counter(group for _, _, group in entries)
        call_counts = {g: len({call for _, call, group in entries if group == g}) for g in GROUPS}
        out["pooled_clusters"].append(dict(
            **context, cluster=cluster, proposals=len(entries), calls=len({c for _, c, _ in entries}),
            **{f"{name.lower()}_proposals": counts[g] for g, name in zip(GROUPS, LABELS)},
            **{f"{name.lower()}_calls": call_counts[g] for g, name in zip(GROUPS, LABELS)}))
        out["pooled_membership"].extend(dict(**context, cluster=cluster, sample_uid=uid, call=call, group=g)
                                        for uid, call, g in entries)


def analyze_view(encoder, view, vectors, metadata, complete, out):
    ids = sorted(vectors)
    # The list order is fixed, including when the shared hierarchy has distance ties.
    by_call = defaultdict(lambda: defaultdict(list))
    all_by_group = defaultdict(list)
    persona_ids = {r[3] for r in metadata.values() if r[1] == GROUPS[3]}
    persona_humans = {i for i, uid in enumerate(ids) if uid in persona_ids}
    for i, uid in enumerate(ids):
        call, group, _, _ = metadata[uid]
        by_call[call][group].append(i)
        all_by_group[group].append(i)
    panels, pools = make_panels(by_call, persona_humans, complete, np.random.default_rng(SEED))
    call_indices = {c: np.sort(np.concatenate(list(g.values()))) for c, g in by_call.items()}
    n_calls = {scope: scope_info(scope, panels) for scope in SCOPES}
    assert [n_calls[s][0] for s in SCOPES] == [49, 56, 56, 49, 12]
    if encoder == ENCODERS[0]:
        for (scope, call), selected in panels.items():
            out["support"].append(dict(view=view, scope=scope, call=call,
                                       matched_n=next(iter(selected.values())).shape[1],
                                       source_ids={g: [ids[i] for i in a] for g, a in pools[scope, call].items()}))
    matrix = np.stack([vectors[uid] for uid in ids])
    assert np.isfinite(matrix).all() and np.allclose(np.linalg.norm(matrix, axis=1), 1, atol=1e-5)
    matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
    similarity = matrix @ matrix.T
    np.clip(similarity, -1, 1, out=similarity)
    np.fill_diagonal(similarity, 1)
    local = {call: tree_from_similarity(similarity[np.ix_(ix, ix)]) for call, ix in call_indices.items()}
    pooled = tree_from_similarity(similarity)
    del similarity, matrix
    local_panels = {(s, c): {g: np.searchsorted(call_indices[c], a) for g, a in pp.items()}
                    for (s, c), pp in panels.items()}
    merged = {(s, g): np.concatenate([panels[s, c][g] for ss, c in panels if ss == s], axis=1)
              for s, groups in SCOPES.items() for g in groups}
    context = dict(encoder=encoder, view=view)
    out["availability"].extend(dict(**context, group=g, profiles=len(ix),
                                    calls=sum(g in b for b in by_call.values())) for g, ix in all_by_group.items())

    for threshold in GRID:
        base = dict(**context, threshold=threshold)
        by_call_labels = {c: cut(tree, threshold) for c, tree in local.items()}
        global_labels = cut(pooled, threshold)
        detailed = threshold in DETAIL
        if detailed:
            record_full_inventory(global_labels, ids, metadata, base, out)
        for (scope, call), pp in local_panels.items():
            z = by_call_labels[call]
            for group, positions in pp.items():
                counts = distinct_counts(z, positions)
                row = dict(**base, scope=scope, call=call, group=group, matched_n=positions.shape[1])
                out["call_thresholds"].append(dict(**row, mean_clusters=counts.mean()))
                if detailed and scope == "shared":
                    for k, value in recurrence(z[positions], counts).items():
                        out["call_recurrence"].append(dict(**row, occurrences=k, mean_clusters=value))
                if detailed and view == "whole" and scope == "shared":
                    available = pools[scope, call][group]
                    labels = z[np.searchsorted(call_indices[call], available)]
                    n = positions.shape[1]
                    if group == GROUPS[2]:
                        slots = [metadata[ids[i]][2] for i in available]
                        assert all(isinstance(slot, int) for slot in slots) and len(set(slots)) == len(slots)
                        order = np.argsort(slots)
                        curve = [len(set(labels[order[:m]])) for m in range(1, n+1)]
                    else:
                        curve = rarefaction(labels)[:n]
                    out["call_accumulation"].extend(dict(**row, sample_size=m, mean_clusters=k)
                                                    for m, k in enumerate(curve, 1))
        for (scope, group), positions in merged.items():
            counts = distinct_counts(global_labels, positions)
            call_n, n = n_calls[scope]
            assert n == positions.shape[1]
            row = dict(**base, scope=scope, group=group, matched_n=n, calls=call_n)
            out["pooled_thresholds"].append(dict(**row, mean_clusters=counts.mean(),
                                                p025=np.quantile(counts, .025), p975=np.quantile(counts, .975)))
            if detailed and scope == "shared":
                for k, value in recurrence(global_labels[positions], counts).items():
                    out["pooled_recurrence"].append(dict(**row, occurrences=k, mean_clusters=value))
        for group, positions in all_by_group.items():
            z = global_labels[positions]
            out["pooled_full_counts"].append(dict(**base, group=group, proposals=len(z),
                                                 clusters=len(set(z)), calls=sum(group in b for b in by_call.values())))
            if detailed:
                for k, value in sorted(frequency(z).items()):
                    out["pooled_full_recurrence"].append(dict(**base, group=group, occurrences=k, clusters=value))


def build(root):
    """Recreate the result tables without invoking embedding or provider clients."""
    root = Path(root)
    prepared, dest = data_roots(root)
    dest.mkdir(parents=True, exist_ok=True)
    config, initial, original, complete, metadata, files = load_metadata(root)
    expected_hashes = None
    for encoder in ENCODERS:
        out = defaultdict(list)
        print(f"Reading {encoder} vectors", flush=True)
        views, hashes, sources = load_vectors(prepared, config["calls"], initial, original, encoder, metadata)
        files.extend(sources)
        if expected_hashes is None:
            expected_hashes = hashes
        else:
            assert expected_hashes == hashes, "Encoder support or text differs"
        for view in VIEWS:
            print(f"Clustering {encoder} / {view}", flush=True)
            analyze_view(encoder, view, views.pop(view), metadata, complete, out)
        if out.get("support"):
            (dest / "sampling_registry.json").write_text(json.dumps(
                {"seed": SEED, "draws": DRAWS, "note": "Regenerate with make_panels in sorted ID order.",
                 "support": out.pop("support")}, indent=2) + "\n")
        counts = pd.DataFrame(out["call_thresholds"])
        out["call_threshold_summary"] = summarize_calls(counts)
        for name, rows in out.items():
            pd.DataFrame(rows).to_csv(dest / f"{name}.csv", index=False,
                                      mode="w" if encoder == ENCODERS[0] else "a",
                                      header=encoder == ENCODERS[0])
    manifest = {
        "analysis": VERSION, "source_run": RUN, "encoders": list(ENCODERS), "views": list(VIEWS),
        "calls": len(config["calls"]), "complete_chain_calls": sorted(complete),
        "threshold_grid": GRID.tolist(), "illustrative_thresholds": DETAIL, "draws": DRAWS, "seed": SEED,
        "checks": ["same source IDs and source hashes across encoders", "both partitions use identical panels",
                   "unit-length finite vectors", "expected call support in every view",
                   "recurrence conserves clusters and proposals in every matched panel"],
        "scope": "Observed text-similarity clusters. Cutoffs are illustrative and uncalibrated.",
        "api_calls": 0, "new_embeddings": 0,
        "sha256": {str(p.relative_to(root)): digest(p) for p in files},
    }
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return dest
