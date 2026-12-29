"""Prepare a separate, matched smoke run; never alter the historical pilot."""
from pathlib import Path
import copy, hashlib, json, shutil

ROOT = Path(__file__).resolve().parents[2]
def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n')
def main():
    old = ROOT/'prompts/novo/v1'
    new = ROOT/'prompts/novo/v2'
    if new.exists():
        raise SystemExit('v2 prompts already exist; do not overwrite a versioned bundle')
    shutil.copytree(old, new)
    p = new/'p01.txt'
    p.write_text(p.read_text().replace('Describe essential resource assumptions and material evidence gaps honestly.', '''Describe essential resource assumptions and material scientific evidence gaps honestly.
The call packet specifies funding requirements, not an applicant biography.
Where team coverage is required, describe the expertise and responsibilities
needed to execute the work. Do not invent named people, affiliations, track
records or secured commitments. Do not discuss missing CVs, unavailable
applicant identities or attachments, or what was absent from the supplied call
packet in proposal prose. Input availability is study metadata, not proposal
content. Do not infer that existing results or resources do not exist merely
because they were not supplied. Retain substantive scientific dependencies
and proposed validation work without generic evidence-unavailability disclaimers.
Within required top-level sections, organize the narrative naturally for the
project. Call evaluation criteria guide content; they are not mandatory
subheadings or a checklist to reproduce. Do not add a qualifications disclaimer
section. Resource assumptions belong in the separate metadata field, with
scientifically consequential dependencies also explained in the narrative.'''))
    p = new/'p08.txt'
    p.write_text(p.read_text().replace('Distinguish a weakness in\nthe science from information unavailable in this dossier. Do not assume that\nmissing attachments, a CV or private evidence prove the underlying weakness.', '''Assess the scientific content that is actually supplied. Write a free-form
substantive assessment; do not reproduce the criterion list as headings or
force a comment on every criterion into assessment_text. Do not mention or
penalize absent CVs, applicant identities, track records, affiliation documents,
collaborator commitment letters, or attachments outside the supplied input.
Do not evaluate personal qualifications or verified institutional commitments
without evidence. These input restrictions belong only in administrative
metadata. You may assess the expertise or resources the methods require and
specific unsupported scientific claims in the supplied text. Do not infer
that missing input proves the underlying capability or evidence is absent.
Keep criterion_scores and dossier_limitations separate from assessment_text;
these administrative fields are not part of the narrative diversity corpus.
Use dossier_limitations only for material input restrictions, without turning
them into scientific criticisms or repeating them in criterion rationales.'''))
    p = new/'p13.txt'
    p.write_text(p.read_text().replace('Where the dimension is inapplicable or evidence is\ninsufficient, say so.', 'Where the dimension is inapplicable, record that in metadata. Scientific\nuncertainties may be discussed; input-availability restrictions follow P08.'))
    manifest = json.loads((new/'prompt_manifest.json').read_text())
    manifest['revision_note'] = 'User-authorized scope/format correction; no missing-credential boilerplate in scientific text; natural narrative organization. See docs/plans/pilot_prompt_revision_NOVO.md.'
    for key, entry in manifest['templates'].items():
        if entry.get('file'):
            entry['sha256'] = hashlib.sha256((new/entry['file']).read_bytes()).hexdigest()
        if key in ('P01','P02','P03','P08','P09','P13'):
            entry['version'] = 'v2'
    write(new/'prompt_manifest.json', manifest)
    base = ROOT/'data/NOVO-data/prepared/pilot_5816366_sources'
    revised = ROOT/'data/NOVO-data/prepared/pilot_5816366_prompt_revision'
    packets = json.loads((base/'call_packet.json').read_text())
    packet = packets['5816366']
    packet['evaluation_criteria'][0]['description'] = 'Qualifications, commitment and ability of the project team. For generated proposals, describe the expertise and responsibilities needed. For reviews, evaluate only supported scientific capability requirements; personal credentials and documented commitments are outside the supplied input scope.'
    packet['required_sections'][1]['instruction'] = 'Cover expertise needed, the scientific rationale and evidence, scientific/commercial feasibility and PoC activities, IPR assumptions, milestones, and commercialization vision. Organize naturally within this section; no fixed internal headings are required. Do not invent credentials, completed preliminary results, owned IP or secured resources. Do not add input-availability disclaimers.'
    write(revised/'call_packet.json', packets)
    bundle = json.loads((base/'pilot_manifest.json').read_text())
    for call in bundle['calls']:
        call['call_packet'] = copy.deepcopy(packet)
    for proposal in bundle['proposals']:
        dossier = proposal['admissible_dossier']
        proposal['study_input_limitations'] = dossier.pop('limitations', [])
    write(revised/'pilot_manifest.json', bundle)
    cfg = json.loads((ROOT/'configs/novo/pilot_5816366_nonpersona_v2.yaml').read_text())
    cfg.update(run_id='novo_5816366_nonpersona_smoke_v3', analysis_version='pilot_5816366_prompt_revision_v2', prompt_root='prompts/novo/v2', source_manifest=str((revised/'pilot_manifest.json').relative_to(ROOT)), call_packet_manifest=str((revised/'call_packet.json').relative_to(ROOT)))
    cfg.pop('continuation_of', None); cfg.pop('continuation_reason', None)
    cfg['comparison_baseline'] = ['novo_5816366_nonpersona_smoke_v1','novo_5816366_nonpersona_smoke_v2']
    cfg['pilot_dispatch'].pop('excluded_logical_slots', None)
    cfg['runtime']['budget_policy'] = dict(max_jobs=18,max_submissions=18,token_budget=1000000,timeout_seconds=1800)
    cfg['review_format_policy'] = 'Write assessment_text in English, approximately 40-80 words, as a free-form substantive scientific assessment. Select material strengths, weaknesses and uncertainties; no mandatory criterion-by-criterion narrative or headings. Do not mention unavailable CVs, applicant identities, qualifications documents or collaborator commitment evidence. Evaluate the supplied scientific case, not omitted application documents. Numeric anchors remain unverified: return null scores and the technical scoring reason in criterion_scores/score_unavailable_reason, separately from the narrative. Do not force a substantive appraisal for an unassessable criterion. Keep input limitations only in dossier_limitations; these metadata fields are excluded from narrative diversity analysis.'
    write(ROOT/'configs/novo/pilot_5816366_nonpersona_v3.yaml', cfg)
    print('Prepared v2 prompts and independent v3 run configuration (18 matched outputs).')
if __name__ == '__main__': main()
