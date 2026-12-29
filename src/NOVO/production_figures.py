"""Build traceable NOVO tables and figures from saved, explicit call effects."""
from pathlib import Path
import csv
import io
import math
from .artifacts import atomic_json, digest, safe_component
from .paths import find_project_root


def build_call_effects(rows, *, analysis_version, endpoint, output_root,
                       scientific_validation, allow_development=False):
    """One prespecified endpoint/model/condition stratum; no inference from plot axes."""
    rows=list(rows)
    if not rows: raise ValueError('No call effects; an empty analysis is not a null finding')
    # Provisional measurements are eligible by study decision. Synthetic data
    # still need an explicit development flag; this is not a scientific audit.
    if scientific_validation=='synthetic' and not allow_development:
        raise ValueError('Synthetic figures require explicitly labeled development output')
    if not isinstance(scientific_validation,str) or not scientific_validation:
        raise ValueError('Truthful scientific-validation status is required as metadata')
    for key in ('model','condition','component','representation','stance','encoder_key'):
        if len({r.get(key) for r in rows})>1: raise ValueError('Separate figure strata required: '+key)
    if len({r['call_id'] for r in rows})!=len(rows):raise ValueError('One averaged effect per call required')
    if any(r.get('effect') is not None and not math.isfinite(r['effect']) for r in rows):
        raise ValueError('Nonfinite effect')
    root=Path(output_root).resolve()
    if not root.is_relative_to(find_project_root()/'results-NOVO'):
        raise ValueError('NOVO figures must stay in results-NOVO')
    if safe_component(analysis_version)!=analysis_version:raise ValueError('Simple analysis version required')
    destination=root/analysis_version
    name=safe_component(endpoint)+'-'+digest(rows)[:12]
    table=destination/'tables'/(name+'.csv')
    figure=destination/'figures'/(name+'.pdf')
    audit=destination/'audits'/(name+'.json')
    for p in (table,figure,audit):
        if p.exists():raise FileExistsError('Refusing to overwrite analysis artifact: '+str(p))
        p.parent.mkdir(parents=True,exist_ok=True)
    fields=sorted(set().union(*(r.keys() for r in rows)))
    buffer=io.StringIO();writer=csv.DictWriter(buffer,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    with table.open('x',newline='',encoding='utf-8') as stream:stream.write(buffer.getvalue())
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    supported=[r for r in rows if r.get('effect') is not None]
    fig,ax=plt.subplots(figsize=(7,max(3,len(rows)*.18)))
    try:
        ax.axvline(0,color='.6',linewidth=1)
        ax.scatter([r['effect'] for r in supported],range(len(supported)),s=18,color='#24617d')
        ax.set_yticks(range(len(supported)),[str(r['call_id']) for r in supported],fontsize=7)
        ax.set_xlabel(endpoint);ax.set_ylabel('Call')
        prefix=('DEVELOPMENT — ' if allow_development else
                '' if scientific_validation=='validated' else 'UNVERIFIED — ')
        ax.set_title(prefix+f'{endpoint}; {len(supported)}/{len(rows)} supported calls')
        fig.tight_layout();fig.savefig(figure,bbox_inches='tight')
    finally:plt.close(fig)
    from .artifacts import file_digest
    report={'endpoint':endpoint,'analysis_version':analysis_version,'scientific_validation':scientific_validation,
            'calls':len(rows),'supported_calls':len(supported),'source_rows_hash':digest(rows),
            'table':str(table),'figure':str(figure),'table_sha256':file_digest(table),'figure_sha256':file_digest(figure)}
    atomic_json(audit,report)
    return {**report,'audit':str(audit)}
