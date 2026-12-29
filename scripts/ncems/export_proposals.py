"""Render accepted proposal outputs for reading, preserving their scientific text."""
import argparse,csv,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from NCEMS.runtime import open_run
from NCEMS.exports import selected_records
from NOVO.artifacts import atomic_json,digest


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);a=p.parse_args()
    store=open_run(ROOT/'data/NCEMS-data/generated'/a.run)
    try:
        rows=sorted((r for r in selected_records(store) if r['task']=='proposal'),key=lambda r:(r['model'],r['condition'],r['replicate_id'],r['slot_index']))
        scheduled=sum(j['task']=='proposal' for j in store.jobs())
        text=['# NCEMS generated proposals','',f'Run: `{a.run}`. Accepted proposals: **{len(rows)}/{scheduled}**.',
              '','The following titles and scientific sections are reproduced from the selected model outputs. Prompt, memory and attempt provenance remain in the structured run artifacts.','']
        index=[]
        for row in rows:
            output=row['output'];words=sum(len(s['text'].split()) for s in output['sections'])
            text.extend([f"## {row['slot_index']:02d}. {output['title']}",'',f"{row['model']} · {row['condition']} · {words:,} words in scientific sections",''])
            for section in output['sections']:
                text.extend(['### '+section.get('heading',section['section_id']), '',section['text'],''])
            index.append({'slot_index':row['slot_index'],'model':row['model'],'condition':row['condition'],
                'title':output['title'],'scientific_words':words,'source_job_id':row['job_id'],
                'scientific_content_hash':digest({'title':output['title'],'sections':output['sections']})})
        out=store.run_dir/'tables';out.mkdir(exist_ok=True)
        (out/'proposals.md').write_text('\n'.join(text))
        atomic_json(out/'proposal_index.json',index,overwrite=True)
        if index:
            with (out/'proposal_index.csv').open('w',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=list(index[0]));writer.writeheader();writer.writerows(index)
        print(json.dumps({'accepted':len(rows),'scheduled':scheduled,'proposals':str(out/'proposals.md'),'index':str(out/'proposal_index.csv')}))
    finally:store.close()


if __name__=='__main__':main()
