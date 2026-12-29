"""Compare frozen baseline and revised pilot; never mix metadata into review text."""
from collections import Counter
from pathlib import Path
import json,re,statistics
from NOVO.cli import open_run
from NOVO.artifacts import read_json

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'results-NOVO/pilot_5816366_prompt_revision'
DATA_OUT=ROOT/'data/NOVO-data/generated/exports/pilot_5816366_prompt_revision'
RUN='novo_5816366_nonpersona_smoke_v3'
KEYS=('model','condition','target_id','slot_index','replicate_id')
def key(r): return tuple(r[k] for k in KEYS)
def text(r):
    o=r['output']
    return '\n\n'.join(s['text'] for s in o['sections']) if r['task']=='proposal' else o['assessment_text']
# Diagnostic flag, not an automatic exclusion criterion or a semantic classifier.
PATTERN=re.compile(r'\bCVs\b|\bcurriculum vitae\b|\bcredentials?\b|\btrack records?\b|\bapplicant identities\b|\bcommitment (?:letters|evidence)\b|\b(?:supplied|call) packet\b|\b(?:not supplied|not provided|unavailable|cannot be verified|cannot verify|unverified)\b',re.I)
CREDENTIAL_PATTERN=re.compile(r'\bCVs\b|\bcredentials?\b|\b(?:team|applicant) identities\b|\btrack records?\b',re.I)
def flags(r): return list(dict.fromkeys(m.group(0) for m in PATTERN.finditer(text(r))))
def render(r):
    o=r['output']
    if r['task']=='review': return [o['assessment_text'],'']
    lines=['**'+o['title']+'**','']
    for s in o['sections']: lines += ['**'+s['heading']+'**','',s['text'],'']
    return lines

def main():
    (DATA_OUT/'tables').mkdir(parents=True,exist_ok=True)
    OUT.mkdir(exist_ok=True);(OUT/'tables').mkdir(exist_ok=True);(OUT/'audits').mkdir(exist_ok=True)
    baseline=[json.loads(x) for x in (ROOT/'data/NOVO-data/generated/exports/pilot_5816366_baseline/tables/generated_records.jsonl').read_text().splitlines()]
    old={key(r):r for r in baseline}
    s=open_run(RUN);selected=s.selected_outputs();new=[];checks=[]
    for j in s.jobs():
        if j['job_id'] not in selected: continue
        a=s.get_attempt(j['selected_attempt']);o=selected[j['job_id']]
        r={'run_id':RUN,**{k:j[k] for k in ('job_id','task',*KEYS)},'output':o,'request_sha256':a['request_file_hash'],'output_sha256':a['parsed_file_hash']}
        assert key(r) in old,'Revised output has no matched baseline'
        request=read_json(s.run_dir/a['request_path'],a['request_file_hash'])
        if j['task']=='proposal':
            assert all(len(sec['text'])<= (5000 if sec['section_id']=='proposal_text' else 500) for sec in o['sections'])
            if j['condition']=='G-sequential-different':
                n=len(request.get('history_hashes',[]));assert n==j['slot_index']-1
                checks.append({'slot':j['slot_index'],'complete_predecessors':n})
        else:
            assert o['overall_score'] is None and all(x['score'] is None for x in o['criterion_scores'])
        new.append(r)
    new.sort(key=lambda r:(r['task'],r['model'],r['condition'],r['slot_index']))
    status=s.status();attempts=[]
    for row in s.connection.execute('SELECT status,error_class,error_message,usage_json FROM attempts ORDER BY created_at'):
        a=dict(row);a['usage']=json.loads(a.pop('usage_json') or '{}');attempts.append(a)
    s.close()
    (DATA_OUT/'tables/generated_records.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in new))
    pairs=[]
    for r in new:
        b=old[key(r)]
        pairs.append({**{k:r[k] for k in KEYS},'task':r['task'],'baseline_job':b['job_id'],'revised_job':r['job_id'],
                      'baseline_words':len(text(b).split()),'revised_words':len(text(r).split()),
                      'baseline_flags':flags(b),'revised_flags':flags(r),
                      'baseline_credential_language':bool(CREDENTIAL_PATTERN.search(text(b))), 'revised_credential_language':bool(CREDENTIAL_PATTERN.search(text(r)))})
    (OUT/'tables/paired_diagnostics.json').write_text(json.dumps(pairs,indent=2)+'\n')
    for task,filename in [('proposal','generated_proposals.md'),('review','generated_reviews.md')]:
        rows=[r for r in new if r['task']==task]
        lines=[f'# Revised pilot: generated {task}s','',f'{len(rows)} accepted outputs. Call 5816366; prompt v2; run {RUN}.','']
        if task=='review': lines+=['These reviews assess original human proposal 1187693. Only assessment_text is shown; scoring and input-limit metadata remain in the JSON records.','']
        for r in rows:
            lines += [f"## {r['model']} · {r['condition']} · slot {r['slot_index']}",'',f"Job: `{r['job_id']}`",'']+render(r)
            if task=='proposal':
                lines+=['**Resource assumptions (metadata)**','']+[f'- {x}' for x in r['output']['resource_assumptions']]+['']
        (DATA_OUT/filename).write_text('\n'.join(lines)+'\n')
        lines=[f'# Before/after: {task}s','', 'Matched by model, condition and slot; stochastic outputs are not identical scientific ideas. Baseline/revised review views both use only assessment_text.','']
        for r in rows:
            lines += [f"## {r['model']} · {r['condition']} · slot {r['slot_index']}",'','### Before','']+render(old[key(r)])+['### After','']+render(r)
        (OUT/f'comparison_{task}s.md').write_text('\n'.join(lines)+'\n')
    stats=[]
    for task in ('proposal','review'):
        rows=[p for p in pairs if p['task']==task]
        stats.append({'task':task,'matched_outputs':len(rows),'baseline_credential_language':sum(p['baseline_credential_language'] for p in rows),'revised_credential_language':sum(p['revised_credential_language'] for p in rows),'baseline_flagged':sum(bool(p['baseline_flags']) for p in rows),'revised_flagged':sum(bool(p['revised_flags']) for p in rows),'baseline_median_words':statistics.median([p['baseline_words'] for p in rows]) if rows else None,'revised_median_words':statistics.median([p['revised_words'] for p in rows]) if rows else None})
    audit={'run':RUN,'accepted':len(new),'target':18,'status_counts':status['counts'],'usage':status['usage'],'attempts':attempts,'sequential_history':checks,'descriptive_diagnostics':stats,'pattern':PATTERN.pattern,'note':'Pattern flags include legitimate scientific uncertainties (e.g. unverified novelty); manual interpretation is required. No scientific diversity inference.'}
    (OUT/'audits/comparison.json').write_text(json.dumps(audit,indent=2)+'\n')
    lines=['# NOVO revised-prompt smoke comparison','',f'Accepted **{len(new)}/18** matched smoke outputs. Call 5816366; original human review target 1187693. Prompt v2, run v3.','',
    'The original 18 accepted outputs are the baseline. No personas. Same source scientific text, focus assignments, models and per-model generation settings. OpenAI credit exhaustion and prior Claude proposal refusals exclude those cells. This is a technical prompt-package comparison, not a complete matched-call experiment.','',
    '| Task | Matched outputs | Baseline flagged | Revised flagged | Median words before → after |','|---|---:|---:|---:|---:|']
    lines += [f"| {r['task']} | {r['matched_outputs']} | {r['baseline_flagged']} | {r['revised_flagged']} | {r['baseline_median_words']} → {r['revised_median_words']} |" for r in stats]
    lines += ['', 'Flags search CV/credential/input-availability language, including generic words such as “unverified.” They are review aids, not counts of confirmed inappropriate disclaimers. Review narrative counts exclude all criterion rationales and administrative metadata in both versions.','',
    '- [Revised proposals](../../data/NOVO-data/generated/exports/pilot_5816366_prompt_revision/generated_proposals.md)', '- [Revised reviews](../../data/NOVO-data/generated/exports/pilot_5816366_prompt_revision/generated_reviews.md)', '- [Proposal before/after comparison](comparison_proposals.md)', '- [Review before/after comparison](comparison_reviews.md)', '- [Paired diagnostics](tables/paired_diagnostics.json)', '- [Detailed execution audit](audits/comparison.json)','',
    'Execution outcome: '+ ('The last Gemini G-sequential-different request (slot 3) reached the 240-second transport timeout. No response or provider interaction ID was saved; offline reconciliation recovered nothing. Its provider outcome and usage remain unknown, and the slot is held without automatic resubmission. The other 17 outputs are accepted. No worker remains active.' if status['counts'].get('needs_reconciliation') else 'See the execution audit for current completion status.'),'',
    'The change allows natural internal headings; it does not forbid headings. The 5,000-character scientific section and 500-character pilot brief cap remain. Criterion metadata remain separate; scores are null because anchors are unverified. All completed sequential steps use their own full revised predecessors.','',
    'Credential/identity language diagnostic (narrative only): '+ '; '.join(f"{r['task']}: {r['baseline_credential_language']}/{r['matched_outputs']} before, {r['revised_credential_language']}/{r['matched_outputs']} after" for r in stats)+'. The search excludes the scientific abbreviation CV (coefficient of variation). Read the paired texts to distinguish substantive comments from input disclaimers.','',
    'This small, one-call comparison cannot establish changes in scientific diversity or quality, or isolate the effects of individual prompt edits. No scientific extraction, embedding, Vendi or hypothesis-test results were computed.']
    (OUT/'comparison_report.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'accepted':len(new),'counts':status['counts'],'stats':stats,'errors':[a for a in attempts if a['error_class']]}))
if __name__=='__main__':main()
