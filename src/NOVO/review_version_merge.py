"""Lossless-source review composition; no LLM, chronology guess or score averaging."""
import re
from .provenance import canonical_hash

def merge_versions(rows):
    if not rows:raise ValueError('No assessment versions supplied')
    if len({(r['proposal_uid'],r['reviewer_uid']) for r in rows})!=1:
        raise ValueError('Cannot merge different proposals or reviewers')
    if len({r['assessment_uid'] for r in rows})!=len(rows):raise ValueError('Duplicate source IDs')
    ordered=sorted(rows,key=lambda r:r['source_id'])  # stable order, NOT a chronology assertion
    chunks=[];spans=[];seen=set();duplicates=[];cursor=0
    for row in ordered:
        text=row['text'];offset=0;version_keys=set()
        for segment in re.split(r'(?<=[.!?])\s+(?=[A-Z])|\n\s*\n',text):
            start=text.find(segment,offset);offset=start+len(segment)
            stripped=segment.strip()
            if not stripped:continue
            start+=len(segment)-len(segment.lstrip());key=' '.join(stripped.split())
            version_keys.add(key)
            if key in seen:
                duplicates.append({'assessment_uid':row['assessment_uid'],'start':start,'end':start+len(stripped)})
                continue
            if chunks:cursor+=2
            chunks.append(stripped)
            spans.append({'assessment_uid':row['assessment_uid'],'source_start':start,'source_end':start+len(stripped),
                          'merged_start':cursor,'merged_end':cursor+len(stripped)})
            cursor+=len(stripped)
        seen.update(version_keys)  # retain repetitions inside an original version
    scores=[r['numeric_score'] for r in ordered]
    conflict=len(set(scores))>1
    score=scores[0] if not conflict else None
    identity=canonical_hash([(r['assessment_uid'],r['source_hash']) for r in ordered])
    return {'schema_version':'novo_merged_assessment_v1','assessment_uid':'novo:assessment:merged:'+identity[:24],
            'source_id':'merged:'+identity[:24],'proposal_uid':ordered[0]['proposal_uid'],
            'reviewer_uid':ordered[0]['reviewer_uid'],'activity_type':'Assessment','activity_status':'Merged',
            'text':'\n\n'.join(chunks),'raw_score':score,'numeric_score':score,'source_hash':identity,
            'merged_from':[r['assessment_uid'] for r in ordered],'source_scores':scores,
            'score_conflict':conflict,'score_unavailable_reason':'conflicting_source_scores' if conflict else None,
            'merge_policy':'same_reviewer_proposal_union_v1','ordering':'stable_source_id_not_chronology',
            'source_spans':spans,'exact_repeated_segments_removed':duplicates,
            'stage_information':'not_available; composite may span assessment stages'}
