"""Lossless selected-archive audit and explicit-policy normalized manifests."""
from __future__ import annotations
from collections import Counter, defaultdict
import json
from pathlib import Path
from .call_packets import candidate_packet, validate_call_packet
from .novo_contracts import ContractError, nonblank, numeric_score, eligibility, validate_unique
from .paths import resolve_path, safe_component
from .provenance import canonical_hash, file_hash, read_records, write_json, write_jsonl


def _mapping(config, key):
    value = config.get(key)
    if value is None: return {}
    if isinstance(value, dict): return value
    return read_records(resolve_path(config["project_root"], value))


def _uid(kind, value):
    if value is None or str(value).strip() == "": raise ContractError(f"Missing {kind} source identifier")
    return f"novo:{kind}:{value}"


def _value(mapping, uid, source_id, default=None):
    return mapping.get(uid, mapping.get(str(source_id), default))


def _rows_at(mapping, key):
    value = mapping.get(key, {})
    return value if isinstance(value, dict) else {}


def ingest(config):
    """Audit without guessing scientific eligibility. Return paths, counts, records.

    Policy maps: scientific_proposals[source_id] -> bool;
    substantive_assessments[review_id] -> bool; assessment_selection[proposal_id]
    [reviewer_id] -> review_id. Selecting assessments requires stage_policy_id.
    Optional admissible_activity_statuses is an explicit stage-filter list.
    merge_review_versions=True composes admissible versions per reviewer/proposal;
    selected_assessments contains the records referenced by review_panels.
    A call_packet_manifest is a call-ID -> checked-packet mapping.
    A call_split_manifest is call-ID -> {family_id, split} mapping.
    """
    root = Path(config["project_root"]).resolve()
    source_root = resolve_path(root, config["source_root"])
    files = sorted(source_root.glob("*.json"))
    if config.get('source_files') is not None:
        selected=config['source_files']
        if not isinstance(selected,list) or not selected: raise ContractError('source_files must be a nonempty list')
        files=[resolve_path(root,p,within=source_root) for p in selected]
        if len(set(files))!=len(files) or any(p.suffix!='.json' or not p.is_file() for p in files):
            raise ContractError('source_files must select unique existing JSON files')
        files=sorted(files)
    if not files: raise ContractError(f"No selected call JSON files in {source_root}")
    policy = _mapping(config, "eligibility_policy")
    checked_packets = _mapping(config, "call_packet_manifest")
    splits = _mapping(config, "call_split_manifest")
    tables = {key: [] for key in ("calls", "proposals", "assessment_versions", "selected_assessments", "assessment_selection", "review_panels", "recommendations", "outcomes", "call_packets", "source_snapshot", "reviewer_reuse")}
    counts, warnings = Counter(), set()
    seen_calls, seen_proposals, seen_reviews = set(), set(), set()
    reviewer_targets = defaultdict(set)
    for path in files:
        document = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(document, dict) or not isinstance(document.get("proposals"), list) or not isinstance(document.get("call"), dict):
            raise ContractError(f"Malformed selected call file: {path.name}")
        call = document["call"]; source_cid = str(call.get("call_id", ""))
        cid = _uid("call", call.get("call_id"))
        if cid in seen_calls: raise ContractError(f"Duplicate call ID: {cid}")
        seen_calls.add(cid)
        source_hash = file_hash(path)
        tables["source_snapshot"].append({"path": str(path.relative_to(root)), "file_hash": source_hash, "call_uid": cid, "proposal_count": len(document["proposals"]), "parser_version": "novo_ingest_v1"})
        packet = _value(checked_packets, cid, source_cid) or candidate_packet(call)
        if str(packet.get("call_id")) not in (source_cid, cid): raise ContractError("Call packet belongs to a different call")
        packet_report = validate_call_packet(packet)
        tables["call_packets"].append(packet)
        split = _value(splits, cid, source_cid, {})
        if split.get("split") not in (None, "development", "confirmation", "excluded"):
            raise ContractError("Invalid call split")
        if not split.get("family_id") or not split.get("split"): warnings.add("call_family_or_split_unresolved")
        call_proposals = []
        for proposal in document["proposals"]:
            raw_pid = proposal.get("_id", proposal.get("proposal_id")); pid = _uid("proposal", raw_pid)
            if pid in seen_proposals: raise ContractError(f"Duplicate proposal ID: {pid}")
            seen_proposals.add(pid)
            actual_call = proposal.get("call_id", proposal.get("Call id"))
            if actual_call is not None and str(actual_call) != source_cid: raise ContractError(f"Mismatched call membership: {pid}")
            sections = [{"section_id": key, "heading": key, "text": proposal[key]} for key in ("project_title", "proposal_brief", "proposal_text") if nonblank(proposal.get(key))]
            candidate = nonblank(proposal.get("proposal_text"))
            scientific = eligibility(_value(policy.get("scientific_proposals", {}), pid, raw_pid), candidate)
            if scientific["status"] == "unresolved": warnings.add("scientific_text_eligibility_unresolved")
            selected_text, selected_score, group_ids = [], [], set()
            candidate_groups = 0
            comment_owners = defaultdict(set)
            for group in proposal.get("reviews", []):
                raw_rid = group.get("reviewer_id"); reviewer_uid = _uid("reviewer", raw_rid)
                if reviewer_uid in group_ids: raise ContractError(f"Duplicate reviewer group: {pid}")
                group_ids.add(reviewer_uid); candidate_groups += 1
                reviewer_targets[reviewer_uid].add(pid)
                assessments = group.get("assessments")
                if not isinstance(assessments, list) or not assessments: raise ContractError("Assessment group must contain versions")
                version_rows = []
                for assessment in assessments:
                    if assessment.get("activity_type") != "Assessment": raise ContractError("Non-assessment in assessment group")
                    if str(assessment.get("reviewer_id")) != str(raw_rid) or str(assessment.get("proposal_id")) != str(raw_pid):
                        raise ContractError("Assessment source membership mismatch")
                    aid = _uid("assessment", assessment.get("review_id"))
                    if aid in seen_reviews: raise ContractError(f"Duplicate assessment ID: {aid}")
                    seen_reviews.add(aid)
                    text = assessment.get("assessor_comment") or ""
                    if not isinstance(text, str): raise ContractError("Assessment comment must be text or null")
                    score = numeric_score(assessment.get("assessment_score"))
                    row = {"schema_version": "novo_assessment_v1", "assessment_uid": aid, "source_id": str(assessment["review_id"]), "proposal_uid": pid, "reviewer_uid": reviewer_uid,
                           "activity_type": "Assessment", "activity_status": assessment.get("activity_status"), "text": text, "raw_score": assessment.get("assessment_score"), "numeric_score": score,
                           "source_hash": canonical_hash(assessment), "source_record": assessment}
                    version_rows.append(row); tables["assessment_versions"].append(row)
                    if text.strip(): comment_owners[" ".join(text.split())].add(reviewer_uid)
                counts["assessment_groups"] += 1
                if len(version_rows) > 1: counts["multiple_version_groups"] += 1
                specified = _value(policy.get("assessment_selection", {}), pid, raw_pid, {}).get(str(raw_rid))
                chosen = None; reason = None
                if not policy.get("stage_policy_id"):
                    reason = "assessment_stage_unresolved"
                elif policy.get('merge_review_versions') is True and len(version_rows)>1:
                    from .review_version_merge import merge_versions
                    statuses=policy.get('admissible_activity_statuses')
                    admissible=[r for r in version_rows if statuses is None or r['activity_status'] in statuses]
                    if admissible:chosen=merge_versions(admissible)
                    else:reason='activity_status_excluded_by_policy'
                elif specified is not None:
                    matches = [row for row in version_rows if str(specified) in (row["source_id"], row["assessment_uid"])]
                    if not matches: raise ContractError("Explicit assessment selection is not a version in this group")
                    chosen = matches[0]
                elif len(version_rows) == 1: chosen = version_rows[0]
                else: reason = "assessment_version_chronology_unresolved"
                statuses = policy.get("admissible_activity_statuses")
                if chosen and not chosen.get('merged_from') and statuses is not None and chosen["activity_status"] not in statuses:
                    reason = "activity_status_excluded_by_policy"; chosen = None
                if reason: warnings.add(reason)
                verified=_value(policy.get('substantive_assessments',{}),chosen['assessment_uid'],chosen['source_id']) if chosen else None
                if chosen and chosen.get('merged_from'):
                    flags=[_value(policy.get('substantive_assessments',{}),r['assessment_uid'],r['source_id']) for r in version_rows if r['assessment_uid'] in chosen['merged_from']]
                    verified=True if all(x is True for x in flags) else (False if any(x is False for x in flags) else None)
                    counts['merged_reviewer_groups']+=1
                    counts['merged_score_conflicts']+=int(chosen['score_conflict'])
                text_flag = eligibility(verified,
                                        bool(chosen and chosen["text"].strip()), "review_substantive_suitability_unresolved")
                if chosen and text_flag["status"] == "unresolved": warnings.add("review_substantive_suitability_unresolved")
                selection = {"schema_version": "novo_assessment_selection_v1", "proposal_uid": pid, "reviewer_uid": reviewer_uid,
                             "stage_policy_id": policy.get("stage_policy_id"), "selected_assessment_uid": chosen["assessment_uid"] if chosen else None,
                             "candidate_assessment_uid": version_rows[0]["assessment_uid"] if len(version_rows) == 1 else None,
                             "reason": reason, "text_eligibility": text_flag}
                tables["assessment_selection"].append(selection)
                if chosen:tables['selected_assessments'].append(chosen)
                if chosen and text_flag["eligible"]: selected_text.append(chosen)
                # Numeric presence is not rubric validation; actual score eligibility below.
                if chosen and chosen["numeric_score"] is not None: selected_score.append(chosen)
            for group in proposal.get("recommendation", []):
                for record in group.get("recommendations", []):
                    if record.get("activity_type") == "Assessment": raise ContractError("Assessment incorrectly nested under recommendation")
                    tables["recommendations"].append({"schema_version": "novo_recommendation_v1", "proposal_uid": pid, "source_record": record, "source_hash": canonical_hash(record)})
            score_scale = packet.get("score_scale", {})
            score_verified = bool(packet_report["review_eligible"] and score_scale.get("checked") is True and score_scale.get("allowed_values") and score_scale.get("favorable_direction") in ("higher", "lower"))
            allowed = [numeric_score(x) for x in score_scale.get("allowed_values", [])]
            valid_scores = [row for row in selected_score if row["numeric_score"] in allowed] if score_verified else []
            panel = {"schema_version": "novo_review_panel_v1", "proposal_uid": pid, "call_id": source_cid, "call_uid": cid,
                     "stage_policy_id": policy.get("stage_policy_id"), "selected_assessment_ids": [row["assessment_uid"] for row in selected_text],
                     "reviewer_ids": [row["reviewer_uid"] for row in selected_text], "R_ci_text": len(selected_text), "R_ci_score": len(valid_scores),
                     "candidate_reviewer_count": candidate_groups, "selected_score_assessment_ids": [row["assessment_uid"] for row in valid_scores]}
            panel["membership_hash"] = canonical_hash(panel)
            tables["review_panels"].append(panel)
            review_eligible = bool(scientific["eligible"] and packet_report["review_eligible"] and len(selected_text) >= 2)
            row = {"schema_version": "novo_proposal_v1", "proposal_uid": pid, "source_id": str(raw_pid), "call_uid": cid, "call_id": source_cid,
                   "origin": "applicant", "source_hash": canonical_hash(proposal), "sections": sections,
                   "text_candidate": candidate, "scientific_eligibility": scientific, "generation_eligible": scientific["eligible"],
                   "review_text_eligible": review_eligible, "score_eligible": bool(scientific["eligible"] and valid_scores), "persona_eligible": False,
                   "persona_reason": "persona_evidence_not_supplied", "R_ci": len(selected_text), "R_ci_text": len(selected_text), "R_ci_score": len(valid_scores),
                   "candidate_reviewer_count": candidate_groups, "historical_duplicate_comment_flag": any(len(v)>1 for v in comment_owners.values())}
            row["dossier"] = row["admissible_dossier"] = {"proposal_uid": pid, "sections": sections}
            call_proposals.append(row); tables["proposals"].append(row)
            tables["outcomes"].append({"schema_version": "novo_outcome_v1", "proposal_uid": pid, "funded_raw": proposal.get("funded"),
                                       "status_raw": proposal.get("Application status"), "mean_score_legacy": proposal.get("mean_score"), "within_call_pct_legacy": proposal.get("within_call_pct")})
        science_resolved = all(row["scientific_eligibility"]["status"] != "unresolved" for row in call_proposals)
        n_c = sum(row["generation_eligible"] for row in call_proposals) if science_resolved else None
        call_record = {"schema_version": "novo_call_v1", "call_uid": cid, "call_id": source_cid,
                       "call_family_uid": _uid("family", split["family_id"]) if split.get("family_id") else None, "split": split.get("split", "unresolved"),
                       "year": call.get("call_grant_year"), "deadline": call.get("call_deadline"), "source_hash": source_hash,
                       "N_c": n_c, "N_c_candidate": sum(row["text_candidate"] for row in call_proposals),
                       "generation_eligible": bool(n_c and packet_report["generation_eligible"]), "call_packet": packet,
                       "proposal_format": packet.get("required_sections", []), "packet_validation": packet_report,
                       "eligibility_reasons": ([] if science_resolved else ["scientific_text_eligibility_unresolved"]) + packet_report["errors"]}
        tables["calls"].append(call_record)
    for reviewer_uid, targets in sorted(reviewer_targets.items()):
        tables["reviewer_reuse"].append({"reviewer_uid": reviewer_uid, "proposal_uids": sorted(targets), "n_targets": len(targets)})
    counts.update({"calls": len(tables["calls"]), "proposals": len(tables["proposals"]), "assessment_versions": len(tables["assessment_versions"]),
                   "recommendation_records": len(tables["recommendations"]), "distinct_reviewers": len(reviewer_targets),
                   "candidate_main_text_proposals": sum(row["text_candidate"] for row in tables["proposals"]),
                   "scientifically_eligible_proposals": sum(row["generation_eligible"] for row in tables["proposals"]),
                   "review_eligible_targets": sum(row["review_text_eligible"] for row in tables["proposals"])})
    for name, key in (("calls", "call_uid"), ("proposals", "proposal_uid"), ("assessment_versions", "assessment_uid")):
        validate_unique(tables[name], key, name)
    identity = canonical_hash({"sources": tables["source_snapshot"], "policy": policy, "packets": checked_packets, "splits": splits})
    version = config.get("analysis_version") or f"inventory-{identity[:16]}"
    base = resolve_path(root, config.get("prepared_root", "data/NOVO-data/prepared"), within=root / "data/NOVO-data/prepared")
    destination = resolve_path(root, base / version, within=base)
    report_path = destination / "ingest_report.json"
    if report_path.exists() and json.loads(report_path.read_text()).get("identity_hash") != identity:
        raise FileExistsError("Prepared version already belongs to different inputs or policy; create a new analysis_version")
    paths = {}
    for name, rows in tables.items():
        paths[name] = str(write_jsonl(destination / f"{name}.jsonl", rows))
    summary = {"schema_version": "novo_ingest_report_v1", "identity_hash": identity, "analysis_version": version,
               "source_root": str(source_root), "counts": dict(counts), "warnings": sorted(warnings), "paths": paths,
               "status": "ready_for_scientific_validation" if warnings else "normalized", "policy_hash": canonical_hash(policy)}
    write_json(report_path, summary)
    return {**summary, "report_path": str(report_path), "records": tables}


def human_measurement_sources(records):
    """Export panel-selected composites, never individual assessment versions.

    Review sources join accepted target P05 artifacts before planning P10.
    This export does not certify call packets or scientific eligibility.
    """
    selected={r['assessment_uid']:r for r in records['selected_assessments']}
    proposals={r['proposal_uid']:r for r in records['proposals']}
    result=[]
    common={'origin':'human','model':'human','condition':'human'}
    for p in proposals.values():
        result.append({**common,'record_id':p['proposal_uid'],'proposal_uid':p['proposal_uid'],
                       'call_id':p['call_id'],'entity_kind':'proposal',
                       'sections':p['admissible_dossier']['sections']})
    for panel in records['review_panels']:
        for uid in panel['selected_assessment_ids']:
            a=selected[uid]
            if a['proposal_uid']!=panel['proposal_uid']:
                raise ContractError('Selected review belongs to another proposal')
            result.append({**common,'record_id':uid,'proposal_uid':panel['proposal_uid'],
                           'call_id':panel['call_id'],'entity_kind':'review',
                           'sections':[{'section_id':'assessment_text','heading':'Assessment','text':a['text']}],
                           'merged_from':a.get('merged_from',[]),'score_conflict':a.get('score_conflict',False)})
    return result
