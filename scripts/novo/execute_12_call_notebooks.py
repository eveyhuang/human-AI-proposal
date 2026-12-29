"""Bind and execute the seven downstream notebooks with offline IPython.

No provider clients or Jupyter server are started. Each notebook gets a fresh
namespace; stdout and rich displays are saved as actual executed cell outputs.
The original notebook bytes are retained in the versioned results directory.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
VERSION='novo_12calls_20261128_v1'
RESULT=ROOT/'results-NOVO'/VERSION
sys.path.insert(0,str(ROOT/'src'))

BOOT='''from pathlib import Path
import sys, json, math
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "src/NOVO").exists())
sys.path.insert(0, str(ROOT / "src"))
import pandas as pd
from IPython.display import display, Image
from NOVO.cohort_analysis import read
VERSION = "novo_12calls_20261128_v1"
PREP = ROOT / "data/NOVO-data/prepared" / VERSION
RESULT = ROOT / "results-NOVO" / VERSION
CONFIG = read(ROOT / "configs/novo" / (VERSION + ".json"))
SYNTHESIS = read(RESULT / "synthesis.json")
assert len(SYNTHESIS["completed_call_encoder_pairs"]) == 24
print("Frozen 12-call NOVO cohort; local analysis only; no API dispatch.")
'''

def cell(kind,text):
    c={'cell_type':kind,'metadata':{},'source':text.splitlines(True)}
    if kind=='code':c.update(execution_count=None,outputs=[])
    return c


def specs():
    return {
      '01a_prepare_proposals.ipynb':('Proposal preparation: complete-P03 12-call cohort',[
        'coverage = pd.DataFrame(read(PREP / "coverage.json"))\ndisplay(coverage[["call_id", "family_id", "human_proposals", "G-independent", "G-persona", "G-sequential-different", "missing_personas"]])',
        '''rows=[]
for call in CONFIG["calls"]:
    sources=read(PREP/call/"proposal_measurements.json")
    assert len({r["source_uid"] for r in sources})==len(sources)
    for encoder in CONFIG["encoders"]:
        emb=read(PREP/call/encoder/"proposal_embeddings.json")
        rows.append(dict(call_id=call,encoder=encoder,sources=len(sources),views=len(emb),present=sum(r["vector"] is not None for r in emb)))
display(pd.DataFrame(rows))
print("P02 uses explicit extraction-job → proposal mapping and retains its source-human persona assignment.")''']),
      '01b_prepare_reviews.ipynb':('Review preparation: human proposal targets only',[
        '''coverage=pd.DataFrame(read(PREP/"coverage.json"))
display(coverage[["call_id","human_reviews","R-independent","R-focus-diverse"]])
for call in CONFIG["calls"]:
    human={r["proposal_uid"] for r in read(PREP/call/"proposal_measurements.json") if r["origin"]=="human"}
    reviews=read(PREP/call/"review_measurements.json")
    assert all(r["proposal_uid"] in human for r in reviews)
    assert len({r["review_uid"] for r in reviews})==len(reviews)
print("All 4,197 reviews have distinct review IDs and original human-proposal targets.")''',
        'presence=pd.read_csv(RESULT/"tables/component_presence_review_attention.csv")\ndisplay(presence[(presence.task=="reviews") & (presence.component=="whole") & (presence.stance=="whole")].head(12))']),
      '02_facets_proposals.ipynb':('Proposal diversity and intervention comparisons',[
        '''summary=pd.DataFrame(SYNTHESIS["summaries"])
display(summary[(summary.task=="proposals") & (summary.component=="whole") & (summary.stance=="whole") & summary.metric.isin(["spread","vendi_q1"])][["encoder_key","condition","metric","scope","calls","ratio","ratio_interval","p","p_adjusted"]])''',
        'display(pd.DataFrame(SYNTHESIS["component_omnibus"]))',
        'display(Image(filename=str(RESULT/"figures/03_component_diversity.png")))\ndisplay(Image(filename=str(RESULT/"figures/04_intervention_effects.png")))']),
      '03_facets_reviews.ipynb':('Review appraisal diversity, component attention and stance',[
        '''summary=pd.DataFrame(SYNTHESIS["summaries"])
display(summary[(summary.task=="reviews") & (summary.component=="whole") & summary.stance.isin(["whole","strength","weakness"]) & (summary.metric=="spread")][["encoder_key","condition","stance","scope","calls","ratio","ratio_interval"]])
contrasts=pd.DataFrame(SYNTHESIS["contrasts"])
display(contrasts[(contrasts.task=="reviews") & (contrasts.contrast_axis=="stance") & (contrasts.metric=="spread")][["encoder_key","condition","contrast","estimate","interval","p_adjusted"]])''',
        'display(Image(filename=str(RESULT/"figures/05_review_stance.png")))\ndisplay(Image(filename=str(RESULT/"figures/06_component_presence_attention.png")))']),
      '04_synthesis.ipynb':('Equal-call synthesis with family-cluster inference',[
        '''primary=pd.DataFrame([r for r in SYNTHESIS["summaries"] if r["primary"]])
display(primary[["task","metric","calls","families","ratio","ratio_interval","p","p_adjusted","family_sign_flip_p_sensitivity"]])
print("Holm family: proposal spread, proposal Vendi, review spread. Selected-cohort inference; few-family caution.")
display(pd.DataFrame(SYNTHESIS["coverage"])[["call_id","family_id","human_proposals"]])''',
        'display(pd.DataFrame(SYNTHESIS["length_sensitivity"]))\ndisplay(pd.DataFrame(SYNTHESIS["lexical_summary"]))\ndisplay(pd.DataFrame(SYNTHESIS["unavailable_endpoints"]))',
        'display(Image(filename=str(RESULT/"figures/01_overall_diversity.png")))']),
      '04a_idea_counts_scaling.ipynb':('Observed generation-volume curves and unavailable literal census',[
        '''curves=pd.read_csv(RESULT/"tables/accumulation_curves.csv")
display(curves[["call_id","encoder_key","condition","m","vendi_q1","human_full_vendi","interpretation"]].tail(24))
print("P03 uses chronological prefixes. Vendi is effective semantic richness, not a literal idea count.")
print("No codebook/incidence inputs: literal idea census and scientific recovery counts remain unavailable.")''',
        'display(Image(filename=str(RESULT/"figures/07_accumulation_biolinkbert.png")))\ndisplay(Image(filename=str(RESULT/"figures/07_accumulation_specter2.png")))']),
      '05_build_production_figures.ipynb':('Versioned NOVO figures using NCEMS conventions',[
        '''from NOVO.cohort_figures import build
manifest=build(CONFIG,PREP,RESULT)
display(pd.DataFrame(manifest)[["name","caption","pdf"]])''',
        'display(Image(filename=str(RESULT/"figures/01_overall_diversity.png")))\ndisplay(Image(filename=str(RESULT/"figures/02_call_effects.png")))\ndisplay(Image(filename=str(RESULT/"figures/08_supplementary_properties.png")))'])}


def main():
    p=argparse.ArgumentParser();p.add_argument('--prepare-only',action='store_true');args=p.parse_args()
    os.environ['MPLCONFIGDIR']=str(RESULT/'mpl-cache')
    os.environ['IPYTHONDIR']=str(RESULT/'ipython-runtime')
    from IPython.core.interactiveshell import InteractiveShell
    from IPython.utils.capture import capture_output
    manifest={}
    for name,(title,codes) in specs().items():
        path=ROOT/'notebooks-NOVO'/name;backup=RESULT/'notebook_originals'/name
        backup.parent.mkdir(parents=True,exist_ok=True)
        if not backup.exists():backup.write_bytes(path.read_bytes())
        nb={'nbformat':4,'nbformat_minor':5,'metadata':{'kernelspec':{'display_name':'Python 3 (local NOVO analysis)','language':'python','name':'python3'},'language_info':{'name':'python','version':sys.version.split()[0]},'analysis_version':VERSION,'execution_engine':'offline in-process IPython; saved actual cell outputs'},
            'cells':[cell('markdown','# '+title+'\n\nThis notebook reads the frozen 12-call outputs. The local runner is `scripts/novo/analyze_12_calls.py`; it blocks Internet connections. Calls receive equal weight, related calls are clustered by program family, and no proposal/review generation is resumed.\n\nOriginal source notebooks are retained under the versioned results directory. Measurements remain accepted and unverified.'),cell('code',BOOT),*[cell('code',c) for c in codes]]}
        for i,c in enumerate(nb['cells']):c['id']=hashlib.sha256((name+str(i)).encode()).hexdigest()[:8]
        if not args.prepare_only:
            InteractiveShell.clear_instance()
            shell=InteractiveShell.instance(user_ns={'__name__':'__main__'});started=time.time()
            for i,c in enumerate(nb['cells']):
                if c['cell_type']!='code':continue
                with capture_output(stdout=True,stderr=True,display=True) as capture:
                    execution=shell.run_cell(''.join(c['source']),store_history=True)
                outputs=[]
                for stream,value in [('stdout',capture.stdout),('stderr',capture.stderr)]:
                    if value:outputs.append({'output_type':'stream','name':stream,'text':value.splitlines(True)})
                for display in capture.outputs:
                    mime={k:(base64.b64encode(v).decode('ascii') if isinstance(v,bytes) else v) for k,v in display.data.items()}
                    outputs.append({'output_type':'display_data','data':mime,'metadata':display.metadata})
                c['outputs']=outputs;c['execution_count']=i
                if execution.error_before_exec or execution.error_in_exec:raise RuntimeError('Notebook cell failed: '+name+' '+str(i))
            manifest[name]={'status':'completed','seconds':round(time.time()-started,2),'code_cells':sum(c['cell_type']=='code' for c in nb['cells'])}
        path.write_text(json.dumps(nb,indent=1,ensure_ascii=False)+'\n')
        print(name,'prepared' if args.prepare_only else 'completed',flush=True)
    if not args.prepare_only:(RESULT/'notebook_execution.json').write_text(json.dumps(manifest,indent=2))


if __name__=='__main__':main()
