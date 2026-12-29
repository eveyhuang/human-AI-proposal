"""Render the encoder/condition comparison from explicit real proposal results."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))


def main():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from NCEMS.summary_figures import proposal_encoder_comparison
    from NCEMS.inference import support_hash
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',required=True);p.add_argument('--analysis',required=True)
    a=p.parse_args();directory=ROOT/'results/NCEMS'/a.run/a.analysis
    reports=[json.loads((directory/e/'analysis_proposals.json').read_text()) for e in ('biolinkbert','specter2')]
    if any(r.get('fixture_only') for r in reports):raise ValueError('Experimental preview cannot use fixtures')
    rows=[row for report in reports for row in report['metric_rows']]
    out=directory/'previews';out.mkdir(parents=True,exist_ok=True)
    def finish(fig,name,caption,status,input_rows):
        fig.tight_layout(rect=(0,.12,1,1))
        fig.text(.02,.015,caption,fontsize=9,ha='left',va='bottom')
        files=[]
        for ext in ('png','pdf'):
            path=out/(name+'.'+ext);fig.savefig(path,dpi=170,bbox_inches='tight');files.append(str(path))
        plt.close(fig)
        manifest={'run_id':a.run,'analysis_version':a.analysis,'files':files,'caption':caption,
                  'status':status,'input_rows':len(input_rows),'input_hash':support_hash(input_rows)}
        (out/(name+'.json')).write_text(json.dumps(manifest,indent=2)+'\n')
        print(json.dumps(manifest))
    proposal_encoder_comparison(rows,finish)


if __name__=='__main__':main()
