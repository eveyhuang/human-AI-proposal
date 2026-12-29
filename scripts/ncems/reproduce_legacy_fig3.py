"""Run the archived-map sensitivity and all-23 core/edge analysis on current data."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'src'))

if __name__ == '__main__':
    from NCEMS.legacy_figure_audit import run
    out, result = run(ROOT)
    print(json.dumps({'output_dir':str(out),'human_map_crossovers':result['human_map_crossovers'],
                      'core_edge':{k:{f:v[f] for f in ('rho_centroid','tertile_miss_fraction','density_ties_at_boundaries')}
                                   for k,v in result['core_edge'].items()}},indent=2))
