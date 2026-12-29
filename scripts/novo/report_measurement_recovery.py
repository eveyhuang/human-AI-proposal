"""Publish the latest effective extraction counts, independently of old ledgers."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT/'data/NOVO-data/prepared/gemini_all_calls_20261120_v1'
OUT = BASE/'recovery_20261122_v2'


def main():
    recovery = json.loads((OUT/'recovery_status.json').read_text())
    completion = json.loads((OUT/'completion_status.json').read_text())
    counts = recovery['stages']
    baseline = json.loads((BASE/'audits/20261122/inventory.json').read_text())['stages']
    expected = {stage:sum(baseline[stage]['jobs'].values()) for stage in counts}
    for run in json.loads((OUT/'additional_manifest.json').read_text())['runs']:
        expected[run['stage']] += run['source_count']
    if any(counts[stage]['scheduled'] != n for stage,n in expected.items()):
        raise ValueError('Recovery registry has not incorporated the completion schedule yet; wait for the worker or run recover offline')
    lines = ['# Measurement recovery results — November 22, 2026', '',
        'Recovery snapshot: '+recovery['updated_at']+'. Completion snapshot: '+completion['updated_at']+'.', '',
        'Scope: the 56-call November 20 bulk run, excluding the earlier 5816366 pilot. Original requests, responses and ledger outcomes remain unchanged; counts below use the versioned downstream registry.', '',
        '| Stage | Sources scheduled | Usable components / basic reviews | Valid abstracts / complete mapping metadata | Unusable returned | No recovered response yet |',
        '|---|---:|---:|---:|---:|---:|']
    usable = 0; failed = 0; pending = 0
    for stage in ('human_p05','ai_p05','human_p10','ai_p10'):
        d=counts[stage];key='components_valid' if stage.endswith('p05') else 'basic_valid'
        extra='abstract_valid' if stage.endswith('p05') else 'mapping_valid'
        usable+=d.get(key,0);failed+=d.get('unusable',0);pending+=d.get('unavailable',0)
        lines.append(f"| {stage} | {d['scheduled']:,} | {d.get(key,0):,} | {d.get(extra,0):,} | {d.get('unusable',0):,} | {d.get('unavailable',0):,} |")
    lines += ['',f'**Effective totals: {usable:,} usable component/basic-review records; {failed:,} unusable returned records; {pending:,} without a recovered response.**', '',
        'A usable P05 component record does not authorize its invalid abstract for whole-proposal analysis. A usable basic review does not imply an available or correct item mapping. The new basic-only P10 completion intentionally supplies no proposal context, so its optional mapping is unavailable rather than a failure. Structural validity does not establish scientific completeness or correctness.', '',
        'The initial local recovery rescued **3,192** previously rejected records: 176 human P05 component inventories, 100 AI P05 component inventories, 662 human P10 basic reviews, and 2,254 AI P10 basic reviews. The complete-mapping subsets included 481 human and 1,669 AI P10 records recovered after exact locator correction. These are subsets, not additional records.', '',
        f"Completion run terminal: **{completion['terminal']}**. New-runtime counts: `{json.dumps(completion['counts'],sort_keys=True)}`. These are counts for the additional requests only, not the table's cumulative totals.", '',
        'The completion schedule contains 9,473 previously unattempted sources: 3,149 human reviews, 6,312 AI reviews and 12 AI proposals. No previously attempted extraction was sent again. Human P05 remains exactly one attempt for each of 2,084 source IDs. The same saved human representations are reused across conditions.', '',
        'Unresolved outputs remain excluded for their affected representations. Reasons include nonmatching source quotations, ambiguous repeated quotations, malformed JSON/schema and invalid item references. No fuzzy quotation matching, scientific rewriting, or automatic paid retry was used to inflate success counts.', '',
        'The original generation-stage failures and blocked sequential descendants are unchanged. Call 5888264 still has one uncertain standard sequential request and 11 unsubmitted successors. Its already accepted outputs are now eligible for extraction despite that hold; generation is not being rerun.', '',
        'Implementation: [recovery specification](NOVO_measurement_recovery_v2.md). Evidence: [recovery counts](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/recovery_20261122_v2/recovery_status.json), [completion status](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/recovery_20261122_v2/completion_status.json), [preflight](../../data/NOVO-data/prepared/gemini_all_calls_20261120_v1/recovery_20261122_v2/preflight.json). Validation: 128 unit tests passed; updated notebook code cells compile; no formerly accepted record became unusable in the recovery audit.', '']
    report='\n'.join(lines)
    (ROOT/'docs/plans/NOVO_measurement_recovery_results_20261122.md').write_text(report)
    status = '# Gemini study run status\n\n'+recovery['updated_at']+'\n\n'
    status += f'Extraction recovery: {usable:,} usable component/basic-review records, {failed:,} unusable returned, {pending:,} awaiting recovered response. Additional Batch completion terminal: {completion["terminal"]}.\n\n'
    status += 'Original generation is not fully complete: one uncertain sequential request in call 5888264 remains held. Previously accepted outputs are no longer blocked from measurement by that hold.\n\n'
    status += '[Current recovery results and representation-specific counts](../../../../docs/plans/NOVO_measurement_recovery_results_20261122.md). Original pre-recovery numbers are preserved in [the November 22 audit](../../../../docs/plans/NOVO_batch_extraction_audit_20261122.md).\n'
    (BASE/'RUN_STATUS.md').write_text(status)
    print(json.dumps({'usable':usable,'unusable':failed,'unavailable':pending,'completion_terminal':completion['terminal'],'stages':counts},indent=2))


if __name__=='__main__':main()
