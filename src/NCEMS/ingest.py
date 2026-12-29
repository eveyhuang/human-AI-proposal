"""Source-linked, pooled-call ingestion and symmetric score-free review sections."""
from __future__ import annotations
from collections import Counter
import json
from pathlib import Path
from .contracts import CRITERIA, canonical_hash, file_hash, numeric_score, clean_text, source_id, write_json, write_jsonl
from .paths import resolve_path, version_path

def build_review_sections(row):
    """Select all substantive fields, never structured scores or admin labels.

    Handles the original human form and the new AI review response symmetrically.
    Scientific numbers inside a rationale are intentionally untouched.
    """
    sections=[]
    if "criterion_scores" in row:
        lookup={str(i+1):key for i,(key,_) in enumerate(CRITERIA)}
        for item in row.get("criterion_scores",[]):
            key=lookup.get(str(item.get("criterion_id")),str(item.get("criterion_id","")))
            text=clean_text(item.get("rationale"))
            if text:
                sections.append({"section_id":key,"criterion_id":key,"text":text})
        overall=clean_text(row.get("assessment_text"))
    else:
        for key,_ in CRITERIA:
            text=clean_text(row.get(key+"_justification"))
            if text:
                sections.append({"section_id":key,"criterion_id":key,"text":text})
        overall=clean_text(row.get("overall_rating_summary"))
    if overall:
        sections.append({"section_id":"overall_assessment","criterion_id":"overall","text":overall})
    return sections

def scientific_sections(row):
    abstract=clean_text(row.get("abstract")); draft=clean_text(row.get("full_draft"))
    sections=[]
    duplicate=bool(abstract and draft and abstract in draft)
    if abstract and not duplicate:
        sections.append({"section_id":"abstract","text":abstract,"source_field":"abstract"})
    if draft:
        sections.append({"section_id":"full_draft","text":draft,"source_field":"full_draft"})
    return sections, {"abstract_contained_in_full_draft":duplicate,"rule":"exclude_exact_contained_abstract_v1"}

def normalize_sources(proposal_sources, review_sources, *, expected_counts=None):
    """Normalize supplied source snapshots; useful for both real inputs and fixtures."""
    proposals=[]; reviews=[]; outcomes=[]; crosswalk=[]; warnings=[]; errors=[]
    targets={}
    for source in proposal_sources:
        cohort=source["cohort"]
        for raw in source["records"]:
            sid=source_id(raw["proposal_id"]); uid=f"ncems:human:{cohort}:{sid}"
            if (cohort,sid) in targets:
                raise ValueError(f"Duplicate proposal source identity {cohort}:{sid}")
            sections,dedup=scientific_sections(raw)
            targets[cohort,sid]=uid
            record={"schema_version":"ncems_proposal_v1","dataset":"NCEMS","call_id":"ncems_pooled",
                    "proposal_uid":uid,"sample_uid":uid,"cohort":cohort,"source_id":sid,"title":clean_text(raw.get("proposal_title")),
                    "source_file":source["path"],"source_file_hash":source["file_hash"],
                    "source_hash":canonical_hash(sections),"raw_record_hash":canonical_hash(raw),
                    "source_sections":sections,"admissible_dossier":sections,"deduplication":dedup,
                    "origin":"human","eligibility":{"eligible":bool(sections),"reasons":[] if sections else ["missing_scientific_text"]},
                    "raw_record":raw,"deadline":source.get("deadline")}
            proposals.append(record)
            outcomes.append({"proposal_uid":uid,"status":raw.get("proposal_status"),"ranking":raw.get("ranking"),
                             "funded":True if raw.get("proposal_status")=="Accepted" else False if raw.get("proposal_status")=="Rejected" else None})
            crosswalk.append({"cohort":cohort,"source_id":sid,"proposal_uid":uid})
    seen=Counter()
    for source in review_sources:
        for index,raw in enumerate(source["records"], start=2):
            sid=source_id(raw.get("id")); target=targets.get((source["cohort"],sid))
            uid=f'ncems:review:{source["file_hash"]}:{source.get("sheet","Sheet1")}:{index}'
            sections=build_review_sections(raw)
            reviewer=source_id(raw["reviewer_id"]) if raw.get("reviewer_id") is not None else None
            # The workbook's reviewer numbers are local slots, not demonstrated cross-target identities.
            reviewer_uid=f"{target}:reviewer_slot:{reviewer}" if reviewer and target else None
            key=(target,reviewer_uid)
            if reviewer_uid: seen[key]+=1
            scores=[{"criterion_id":k,"score":numeric_score(raw.get(k+"_score")),"rationale":clean_text(raw.get(k+"_justification"))} for k,_ in CRITERIA]
            score=numeric_score(raw.get("overall_rating_score"))
            if target is None: errors.append(f"unmatched_review_target:{source['cohort']}:{sid}:row{index}")
            reviews.append({"schema_version":"ncems_review_v1","dataset":"NCEMS","call_id":"ncems_pooled",
                "review_uid":uid,"sample_uid":uid,"proposal_uid":target,"target_uid":target,"origin":"human",
                "cohort":source["cohort"],"source_file":source["path"],"source_file_hash":source["file_hash"],
                "sheet":source.get("sheet","Sheet1"),"source_row":index,"source_hash":canonical_hash(sections),
                "reviewer_uid":reviewer_uid,"reviewer_identity_scope":"target_local_slot" if reviewer_uid else "unknown",
                "review_sections":sections,"source_sections":sections,"criterion_scores":scores,"overall_score":score,
                "eligibility":{"eligible":bool(sections) and target is not None,"reasons":[] if sections and target else ["missing_text_or_target"]},
                "score_eligible":score is not None and target is not None,"raw_record":raw})
    duplicates={key for key,n in seen.items() if n>1}
    for r in reviews:
        if (r["proposal_uid"],r["reviewer_uid"]) in duplicates:
            r["eligibility"]={"eligible":False,"reasons":["ambiguous_duplicate_reviewer_target"]}
            r["score_eligible"]=False
    if duplicates: errors.append(f"ambiguous_duplicate_reviewer_targets:{len(duplicates)}")
    panels=[]
    for p in proposals:
        group=[r for r in reviews if r["proposal_uid"]==p["proposal_uid"]]
        text=[r["review_uid"] for r in group if r["eligibility"]["eligible"]]
        scored=[r["review_uid"] for r in group if r["score_eligible"]]
        panels.append({"proposal_uid":p["proposal_uid"],"target_uid":p["proposal_uid"],"call_id":"ncems_pooled",
                       "human_review_ids":text,"scored_review_ids":scored,"R_i_text":len(text),"R_i_score":len(scored),"cohort":p["cohort"]})
    counts={"proposals":len(proposals),"raw_reviews":len(reviews),"eligible_reviews":sum(p["R_i_text"] for p in panels),"scored_reviews":sum(p["R_i_score"] for p in panels)}
    for key,value in (expected_counts or {}).items():
        if counts.get(key)!=value: warnings.append(f"inventory_difference:{key}:expected={value}:observed={counts.get(key)}")
    bundle={"calls":[{"call_id":"ncems_pooled","dataset":"NCEMS","N_c":len(proposals),"analytical_call_policy":"user_approved_pooled_identical_instructions"}],
            "proposals":proposals,"reviews":reviews,"review_panels":panels,"outcomes":outcomes,"source_id_crosswalk":crosswalk,
            "counts":counts,"warnings":warnings,"errors":errors}
    bundle["bundle_hash"]=canonical_hash(bundle)
    return bundle

def ingest_sources(config, *, output_dir=None):
    root=Path(config["project_root"])
    spec_path=resolve_path(root,config["sources_path"])
    spec=json.loads(spec_path.read_text())
    proposal_sources=[]; review_sources=[]; source_entries=[]
    import pandas as pd
    for entry in spec["proposal_sources"]:
        path=resolve_path(root,entry["path"],within=Path(config["source_root"]))
        digest=file_hash(path); payload=json.loads(path.read_text())
        proposal_sources.append({**entry,"file_hash":digest,"records":payload["proposals"],"call":payload.get("call")})
        source_entries.append({"path":entry["path"],"sha256":digest,"rows":len(payload["proposals"])})
    for entry in spec["review_sources"]:
        path=resolve_path(root,entry["path"],within=Path(config["source_root"]))
        digest=file_hash(path); frame=pd.read_excel(path,sheet_name=entry.get("sheet","Sheet1"),dtype=object)
        frame=frame.where(pd.notna(frame),None)
        rows=frame.to_dict("records")
        review_sources.append({**entry,"file_hash":digest,"records":rows})
        source_entries.append({"path":entry["path"],"sha256":digest,"rows":len(rows)})
    bundle=normalize_sources(proposal_sources,review_sources,expected_counts=spec.get("expected_counts"))
    bundle["source_manifest"]={"schema_version":"ncems_sources_v1","spec_hash":file_hash(spec_path),"files":source_entries}
    bundle["source_manifest"]["hash"]=canonical_hash(bundle["source_manifest"])
    from .call_packet import build_packet
    bundle["call_packet"]=build_packet(config,spec,bundle=bundle)
    bundle["calls"][0]["packet"]=bundle["call_packet"]
    bundle["calls"][0]["call_packet"]=bundle["call_packet"]
    from .personas import prepare
    bundle.update(prepare(config,bundle,spec))
    bundle["bundle_hash"]=canonical_hash({k:v for k,v in bundle.items() if k!="bundle_hash"})
    if output_dir:
        destination=resolve_path(root,output_dir,within=Path(config["prepared_root"]))
        for key,name in (("calls","calls"),("proposals","proposals"),("reviews","human_reviews"),("review_panels","review_panels"),("outcomes","outcomes")):
            write_jsonl(destination/(name+".jsonl"),bundle[key])
        for key in ("source_manifest","source_id_crosswalk","call_packet","persona_assignments","review_focus_assignments"):
            write_json(destination/(key+".json"),bundle[key])
        write_json(destination/"eligibility.json",{"proposals":{p["proposal_uid"]:p["eligibility"] for p in bundle["proposals"]},"reviews":{r["review_uid"]:r["eligibility"] for r in bundle["reviews"]}})
        write_json(destination/"bundle.json",bundle)
    return bundle
