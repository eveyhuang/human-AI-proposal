"""Check real notebook receipts, extraction counts, and exported analysis support."""
import argparse,hashlib,json,math
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',required=True);p.add_argument('--analysis',required=True)
    a=p.parse_args();directory=ROOT/'results/NCEMS'/a.run/a.analysis
    read=lambda path:json.loads(path.read_text())
    execution=read(directory/'notebook_execution.json')
    assert execution['fixture_only'] is False
    notebooks=sorted((ROOT/'notebooks-NCEMS').glob('*.ipynb'))
    assert len(notebooks)==9
    for path in notebooks:
        entry=execution['notebooks'][path.name]
        assert entry['status']=='completed',path.name
        assert hashlib.sha256(path.read_bytes()).hexdigest()==entry['output_sha256'],path.name
        for cell in read(path)['cells']:
            if cell['cell_type']!='code':continue
            assert isinstance(cell['execution_count'],int),path.name
            assert not any(o.get('output_type')=='error' for o in cell['outputs']),path.name
    diagnostics=read(directory/'measurement_diagnostics.json')
    counts={k:v['n'] for k,v in diagnostics['stages'].items()}
    for stage in diagnostics['stages'].values():
        assert stage['status_counts']=={'accepted_unverified':stage['n']}
        assert stage['unparsed_n']==0
    manifest=read(directory/'synthesis/result_manifest.json')
    assert not manifest['metadata'].get('fixture_only')
    rows=read(directory/'synthesis/metric_rows.json')
    assert {r['encoder_key'] for r in rows}=={'biolinkbert','specter2'}
    assert {r['task'] for r in rows}=={'proposals','reviews'}
    assert all(r.get('p_value') is None for r in rows)
    assert all(r.get('effect') is None or math.isfinite(r['effect']) for r in rows)
    contrasts=read(directory/'synthesis/contrasts.json')
    review_aggregates=[r for r in contrasts if r['task']=='reviews' and not r.get('target_uid')]
    for row in review_aggregates:
        ids=row.get('supported_target_ids',[])
        assert row['target_n']==len(ids)==len(set(ids))<=23
    assert any(r['contrast_axis']=='condition' and r['left_view'][1:]==['whole','whole'] for r in review_aggregates)
    yield_rows=read(directory/'synthesis/yield.json')
    counts_by_task={task:{'scheduled':sum(r['scheduled_n'] for r in yield_rows if r['task']==task),
                         'accepted':sum(r['accepted_n'] for r in yield_rows if r['task']==task)}
                    for task in ('proposal','review')}
    figures=read(directory/'figures/figure_manifest.json')
    artifacts=figures['artifacts']
    assert any(x['name']=='proposal_encoder_comparison' for x in artifacts)
    for artifact in artifacts:
        assert all(Path(f).stat().st_size>100 for f in artifact['files'])
    result={'run_id':a.run,'analysis_version':a.analysis,'status':'passed',
            'notebooks_verified':len(notebooks),'measurement_sources':counts,
            'generation_yield':counts_by_task,'metric_rows':len(rows),
            'supported_metric_rows':sum(r.get('effect') is not None for r in rows),
            'figure_groups':len(artifacts),'scientific_validation':'unverified',
            'review_contrast_aggregates_verified':len(review_aggregates),
            'scope':'Technical artifact checks; not external scientific validation.'}
    (directory/'artifact_validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
