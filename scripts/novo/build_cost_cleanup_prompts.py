"""Build a separate prompt bundle; preserve memory protocol and frozen versions."""
import hashlib,json,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

def main():
    base=ROOT/'prompts/novo/v9';dest=ROOT/'prompts/novo/v9_cost_cleanup'
    if dest.exists():raise ValueError('Versioned cleanup bundle already exists; do not overwrite')
    shutil.copytree(base,dest)
    p=dest/'p01.txt';t=p.read_text()
    for old in [
        'The call packet specifies funding requirements, not an applicant biography.\n',
        'Input availability is study metadata, not proposal\ncontent. ',
        'These quotations establish\nsource linkage, not a claim that the entire summary has been independently\nvalidated. ',
    ]:t=t.replace(old,'')
    p.write_text(t)
    (dest/'p08.txt').write_text('''ROLE: Provide one independent scientific assessment under the supplied call rubric.

CALL AND SCORING PACKET:
{CALL_PACKET}
COMPLETE SCIENTIFIC PROPOSAL DOSSIER:
{PROPOSAL_DOSSIER}
REVIEW FORMAT AND LENGTH:
{REVIEW_FORMAT_POLICY}

Assess the scientific case and identify material strengths, limitations and
uncertainties, with proposal section references where possible. Write a
free-form assessment; do not reproduce the criterion list as headings or
force a comment on every criterion.

Do not mention or penalize missing CVs, identities, track records, affiliation
documents, commitment letters or other omitted attachments. Do not judge
personal qualifications or secured institutional commitments without evidence.
You may assess expertise/resources required by the methods and unsupported
scientific claims actually present. Missing input does not prove capability
or evidence is absent. Put material input restrictions only in dossier_limitations,
not in assessment_text or repeated criterion rationales.

Do not invent claims, references or completed experiments, or predict a
historical funding decision. Use only supplied criteria and verified score
anchors/weights. If the scale is unverified, return null scores with exactly
"unverified_call_scale" as their rationale and score_unavailable_reason;
no explanatory sentences for those null scores. If anchors are verified but
evidence for a criterion is insufficient, give a short evidence-specific reason.
Keep all score fields and dossier_limitations separate from assessment_text.

Return JSON:
{
  "assessment_text": "...",
  "criterion_scores": [{"criterion_id": "...", "score": null, "rationale": "..."}],
  "overall_score": null,
  "score_unavailable_reason": null,
  "dossier_limitations": []
}
''')
    # Extraction science/coverage rules are unchanged. Minify injected JSON only.
    m=json.loads((dest/'prompt_manifest.json').read_text())
    m['json_serialization']='compact_v1';m['protocol_base']='v9'
    m['revision_note']='Remove repeated administrative explanation from P01/P08; compact JSON serialization. Preserve P03 memory semantics and all P05/P10 scientific/schema rules.'
    m['source_bundle_hashes']={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in base.iterdir() if f.is_file()}
    for pid,e in m['templates'].items():
        if e.get('file'):e['sha256']=hashlib.sha256((dest/e['file']).read_bytes()).hexdigest()
        e['source_version']=e['version'];e['version']=str(e['version'])+'-cost-cleanup1'
    (dest/'prompt_manifest.json').write_text(json.dumps(m,indent=2)+'\n')
    print(json.dumps({'bundle':str(dest),'base':str(base),'P03_unchanged':(dest/'p03.txt').read_bytes()==(base/'p03.txt').read_bytes(),
                     'P05_unchanged':(dest/'p05.txt').read_bytes()==(base/'p05.txt').read_bytes(),'P10_unchanged':(dest/'p10.txt').read_bytes()==(base/'p10.txt').read_bytes()}))

if __name__=='__main__':main()
