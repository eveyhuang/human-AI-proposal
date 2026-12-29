"""Offline planning scenarios from source lengths and retained usage, not a quote.

No provider calls or study mutations. Writes planning evidence under docs/plans,
because this covers all calls rather than being a scientific result for one call.
"""
import hashlib
import json
import sqlite3
import statistics
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'data/NOVO-data/included-research_projects_investigator'
RUNTIME = ROOT / 'data/NOVO-data/generated/5816366/full_nonpersona_v2/runtime'
HISTORY = ROOT / 'results-NOVO/5816366/full_nonpersona_v2/audits/full_run_history/cost_estimate.json'
MODELS = ['gpt-5.6-sol', 'gemini-4-carbon', 'claude-opus-5-5']
OLD = {'gpt-5.6-sol': 'gpt-6.2-astra', 'gemini-4-carbon': 'gemini-4-carbon', 'claude-opus-5-5': 'claude-opus-5-5'}
RATES = {'gpt-5.6-sol': (4., 20.), 'gemini-4-carbon': (2., 10.),
         'claude-opus-5-5': (4., 20.), 'gemini-3.8-flash': (.375, 1.875)}
MAX_OUTPUT = 32768
PILOT = '5816366'


def mean(xs):
    return statistics.mean(xs)


def balanced_slots(size, offset=0):
    """Illustrative cyclic allocation, independent of content and outcomes."""
    return [MODELS[(offset+i) % len(MODELS)] for i in range(size)]


def read(p):
    return json.loads(p.read_text())


def science_chars(p):
    return sum(len(p.get(k) or '') for k in ['project_title', 'proposal_brief', 'proposal_text'])


def calibration():
    groups = defaultdict(list)
    db = sqlite3.connect(f'file:{RUNTIME}/runtime.sqlite?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    for a in db.execute('select a.*,j.spec_json from attempts a join jobs j using(job_id) where a.number=1'):
        j = json.loads(a['spec_json'])
        if not a['response_path']:
            continue
        response = read(RUNTIME / a['response_path'])
        request = read(RUNTIME / a['request_path'])
        u = response['usage']
        details = u.get('output_tokens_details') or {}
        reasoning = u.get('reasoning_tokens', details.get('reasoning_tokens', details.get('thinking_tokens', 0)))
        groups[(j['model'], j['condition'])].append({
            'input': u['input_tokens'], 'visible': u['output_tokens'] - reasoning,
            'reasoning': reasoning, 'slot': j['slot_index'], 'status': a['status'],
            'finish': response.get('finish_reason'), 'request': request,
        })
    db.close()
    cal = {}
    for model in MODELS:
        gen = groups[(OLD[model], 'G-independent')]
        seq = groups[(OLD[model], 'G-sequential-different')]
        rv = groups[(OLD[model], 'R-independent')]
        token_char = mean(r['input'] / len(r['request']['prompt']) for r in rv)
        dossier_chars = mean(len(json.dumps(r['request']['_payload']['PROPOSAL_DOSSIER'], ensure_ascii=False, indent=2)) for r in rv)
        base_review = mean(r['input'] for r in rv) - token_char * dossier_chars
        hist = ((mean(r['input'] for r in seq) - seq[0]['input']) / mean(r['slot'] - 1 for r in seq)
                if len(seq) > 1 else token_char * 5700)
        cal[model] = {'token_per_char_proxy': token_char, 'review_overhead_tokens': base_review,
                      'history_tokens_per_predecessor': hist, 'conditions': {}}
        for condition in ['G-independent', 'G-sequential-different', 'R-independent', 'R-focus-diverse']:
            records = groups[(OLD[model], condition)]
            nonrefused = [r for r in records if r['finish'] not in ('refusal', 'safety')]
            cal[model]['conditions'][condition] = {
                'n_first_attempts': len(records), 'first_attempt_success_fraction': sum(r['status'] == 'succeeded' for r in records) / len(records),
                'first_failure_slot': min((r['slot'] for r in records if r['status'] != 'succeeded'), default=None),
                'input': mean(r['input'] for r in records),
                'visible': mean(r['visible'] for r in records), 'reasoning': mean(r['reasoning'] for r in records),
                'nonrefused_visible': mean(r['visible'] for r in nonrefused),
                'nonrefused_reasoning': mean(r['reasoning'] for r in nonrefused),
            }
    costs = read(HISTORY)['attempts']
    human = [r for r in costs if r['run_id'] == 'novo_5816366_full_human_components_v2' and r.get('cost_usd') is not None]
    ai = [r for r in costs if r['run_id'] == 'novo_5816366_full_ai_components_b001_v2' and r.get('cost_usd') is not None]
    p10 = [r for r in costs if r['run_id'] == 'novo_5816366_full_review_claims_b001_v2' and r.get('cost_usd') is not None]
    return cal, {'P05_human_output_proxy': mean(r['output_including_reasoning'] for r in human),
                 'P05_ai_output_proxy': mean(r['output_including_reasoning'] for r in ai),
                 'P10_input_proxy': mean(r['input_tokens'] for r in p10),
                 'P10_output_proxy': mean(r['output_including_reasoning'] for r in p10)}


def project(docs, cal, measurement, *, matched_length, stop_pattern, high_output=False,
            post_google_promos=False, reuse_pilot=True, gemini_generation_batch=False, include_personas=False,
            balanced_pool=False, shared_chain=False, active_models=None, sequential_batch=False,
            proposal_conditions_override=None, review_conditions_override=None,
            sequential_cap=None, sequential_history_fraction=1.,
            sequential_memory_cap=None, compact_card_tokens=None):
    active_models = MODELS if active_models is None else active_models
    pilot = next(d for d in docs if str(d['call']['call_id']) == PILOT)
    base_body = mean(len(p['proposal_text']) for p in pilot['proposals'])
    base_source = mean(science_chars(p) for p in pilot['proposals'])
    base_review = mean(len(g['assessments'][0]['assessor_comment']) for p in pilot['proposals'] for g in p['reviews'])
    flash_ratio = cal['gemini-4-carbon']['token_per_char_proxy']
    measurement_ratio = flash_ratio / cal['gpt-5.6-sol']['token_per_char_proxy']
    totals = defaultdict(float)
    by_model = defaultdict(float)
    by_call = []
    flags = Counter()
    input_tokens = defaultdict(float)
    output_tokens = defaultdict(float)
    counts = defaultdict(float)

    def cost(model, stage, inp, out, n=1):
        pi, po = RATES[model]
        if post_google_promos and model.startswith('gemini-'):
            pi *= 2; po *= 2
        if model == 'gpt-5.6-sol':
            # Recorded Astra requests mostly incurred cache writes; no cache-hit
            # savings assumed for a new model or unseen calls.
            pi *= 1.25
            if inp > 272000:
                pi *= 2; po *= 1.5
                flags['gpt_long_context_requests'] += n
        if model == 'gemini-4-carbon' and gemini_generation_batch and (stage != 'G-sequential-different' or sequential_batch):
            pi *= .5; po *= .5
        out *= 2 if high_output else 1
        if out > MAX_OUTPUT:
            flags['projected_output_above_cap'] += n
        out = min(MAX_OUTPUT, out)
        if inp + MAX_OUTPUT > (1050000 if model == 'gpt-5.6-sol' else 1000000):
            flags['projected_context_infeasible_requests'] += n
        value = n * (inp * pi + out * po) / 1e6
        totals[stage] += value; by_model[model] += value
        input_tokens[stage] += n * inp; output_tokens[stage] += n * out; counts[stage] += n
        return value

    for call_index,doc in enumerate(docs):
        cid = str(doc['call']['call_id']); ps = doc['proposals']; n = len(ps)
        reviews = sum(len(p['reviews']) for p in ps)
        body_ratio = mean(len(p['proposal_text']) for p in ps) / base_body if matched_length else 1.
        before = sum(totals.values())
        # This pilot's existing final accepted content is preserved, not regenerated.
        use_existing = reuse_pilot and cid == PILOT
        ai_proposals = 94. if use_existing else 0.
        ai_review_success = 411. if use_existing else 0.
        proposal_slots = balanced_slots(n,call_index)
        review_counts = []
        offset=call_index
        for p in ps:
            review_counts.append(Counter(balanced_slots(len(p['reviews']),offset)))
            offset += len(p['reviews'])
        if not use_existing or include_personas:
            for model in active_models:
                c = cal[model]
                proposal_conditions = ['G-independent', 'G-sequential-different'] + (['G-persona'] if include_personas else [])
                if proposal_conditions_override is not None: proposal_conditions=proposal_conditions_override
                for condition in proposal_conditions:
                    if use_existing and condition != 'G-persona':
                        continue
                    b = c['conditions']['G-independent' if condition == 'G-persona' else condition]
                    attempts = proposal_slots.count(model) if balanced_pool else n
                    if condition == 'G-sequential-different' and sequential_cap is not None:
                        attempts=min(attempts,sequential_cap)
                    if condition == 'G-sequential-different' and stop_pattern:
                        attempts = min(attempts, b['first_failure_slot'] or attempts)
                    selected = ('visible', 'reasoning') if stop_pattern else ('nonrefused_visible', 'nonrefused_reasoning')
                    for slot in range(attempts):
                        inp = c['conditions']['G-independent']['input']
                        if condition == 'G-sequential-different':
                            if balanced_pool and shared_chain:
                                position=[i for i,m in enumerate(proposal_slots) if m==model][slot]
                                prior_chars=sum(cal[m]['history_tokens_per_predecessor']/cal[m]['token_per_char_proxy']
                                                for m in proposal_slots[:position])
                                inp += prior_chars*c['token_per_char_proxy']*body_ratio
                            else:
                                memory_count=slot if sequential_memory_cap is None else min(slot,sequential_memory_cap)
                                card_tokens=(c['history_tokens_per_predecessor'] * body_ratio * sequential_history_fraction
                                             if compact_card_tokens is None else compact_card_tokens)
                                inp += card_tokens * memory_count
                        if condition == 'G-persona': inp += 1000  # illustrative frozen profile budget, not adopted
                        out = b[selected[0]] * body_ratio + b[selected[1]]
                        if compact_card_tokens is not None: out += compact_card_tokens
                        cost(model, condition, inp, out)
                    if condition == 'G-sequential-different' and stop_pattern:
                        ai_proposals += max(0, attempts - (1 if b['first_failure_slot'] else 0))
                    else:
                        ai_proposals += attempts * (b['first_attempt_success_fraction'] if stop_pattern else 1.)
                review_conditions = ['R-independent', 'R-focus-diverse'] + (['R-persona'] if include_personas else [])
                if review_conditions_override is not None: review_conditions=review_conditions_override
                for condition in review_conditions:
                    if use_existing and condition != 'R-persona':
                        continue
                    b = c['conditions']['R-independent' if condition == 'R-persona' else condition]
                    extra_focus = b['input'] - c['conditions']['R-independent']['input']
                    model_reviews=0
                    for target_index,p in enumerate(ps):
                        dossier_chars = science_chars(p) + 350
                        inp = c['review_overhead_tokens'] + c['token_per_char_proxy'] * dossier_chars + extra_focus
                        if condition == 'R-persona': inp += 1000
                        selected = ('visible', 'reasoning') if stop_pattern else ('nonrefused_visible', 'nonrefused_reasoning')
                        out = b[selected[0]] + b[selected[1]]
                        allocated=review_counts[target_index][model] if balanced_pool else len(p['reviews'])
                        cost(model, condition, inp, out, allocated)
                        model_reviews += allocated
                    ai_review_success += model_reviews * (b['first_attempt_success_fraction'] if stop_pattern else 1.)
        # Every human proposal is extracted once, across models/conditions.
        p10_inputs = []
        for p in ps:
            source = science_chars(p)
            scale = source / base_source
            inp = flash_ratio * (11950 + source + 350)
            # Explicit planning assumption: 40% fixed abstract/schema overhead,
            # 60% length-sensitive components/evidence; not measured Flash usage.
            out = measurement['P05_human_output_proxy'] * (.4 + .6 * scale)
            cost('gemini-3.8-flash', 'P05', inp, out)
            p10_in = measurement['P10_input_proxy'] * measurement_ratio * (.3 + .7 * scale)
            for g in p['reviews']:
                text_length = len(g['assessments'][0]['assessor_comment'])
                review_scale = text_length / base_review
                cost('gemini-3.8-flash', 'P10', p10_in,
                     measurement['P10_output_proxy'] * (.5 + .5 * review_scale))
                p10_inputs.append(p10_in)
        # AI generation length policy is a scenario, not an adopted new prompt.
        ai_source = 5000 * body_ratio
        cost('gemini-3.8-flash', 'P05', flash_ratio * (11950 + ai_source + 350),
             measurement['P05_ai_output_proxy'] * (.4 + .6 * body_ratio), ai_proposals)
        cost('gemini-3.8-flash', 'P10', mean(p10_inputs), measurement['P10_output_proxy'], ai_review_success)
        by_call.append({'call_id': cid, 'human_proposals': n, 'human_reviewer_groups': reviews,
                        'proposal_body_length_factor': body_ratio,
                        'projected_accepted_ai_proposals': ai_proposals,
                        'projected_accepted_ai_reviews': ai_review_success,
                        'incremental_usd': sum(totals.values()) - before})
    return {'total_usd': sum(totals.values()), 'by_stage_usd': dict(totals), 'by_model_usd': dict(by_model),
            'projected_stage_counts': dict(counts), 'input_tokens': dict(input_tokens), 'output_tokens': dict(output_tokens),
            'flags': dict(flags), 'per_call': by_call,
            'assumptions': {'source_matched_generation_lengths': matched_length, 'repeat_pilot_first_failure_pattern': stop_pattern,
                            'double_output_sensitivity': high_output, 'post_google_promos_at_unchanged_openai_price': post_google_promos,
                            'reuse_existing_5816366_generation': reuse_pilot, 'gemini_independent_generation_batch_hypothetical': gemini_generation_batch,
                            'include_personas_1000_token_profile_assumption': include_personas,
                            'balanced_pool_total_N_R':balanced_pool,'shared_cross_model_sequential_history':shared_chain,
                            'active_generation_models':active_models,'sequential_batch_hypothetical':sequential_batch,
                            'proposal_conditions_override':proposal_conditions_override,'review_conditions_override':review_conditions_override,
                            'sequential_cap_hypothetical':sequential_cap,'sequential_history_fraction_hypothetical':sequential_history_fraction,
                            'sequential_memory_cap':sequential_memory_cap,'compact_card_tokens_assumption':compact_card_tokens}}


def main():
    files = sorted(SOURCE.glob('*.json')); docs = [read(p) for p in files]
    proposals = [p for d in docs for p in d['proposals']]
    reviewer_groups = [g for p in proposals for g in p['reviews']]
    cal, measurement = calibration()
    settings = {
        # 600 tokens/card includes summary, title, quotes and JSON; a planning
        # assumption, not live v9 usage. No generation-count cap in these cases.
        'gemini_native_memory20_pilot_length':dict(matched_length=False,stop_pattern=False,active_models=['gemini-4-carbon'],gemini_generation_batch=True,sequential_memory_cap=20,compact_card_tokens=600),
        'gemini_native_memory20_source_matched':dict(matched_length=True,stop_pattern=False,active_models=['gemini-4-carbon'],gemini_generation_batch=True,sequential_memory_cap=20,compact_card_tokens=600),
        'pilot_length_full_slots': dict(matched_length=False, stop_pattern=False),
        'pilot_length_stop_pattern': dict(matched_length=False, stop_pattern=True),
        'source_matched_stop_pattern': dict(matched_length=True, stop_pattern=True),
        'source_matched_full_slots': dict(matched_length=True, stop_pattern=False),
        'source_matched_high_output': dict(matched_length=True, stop_pattern=False, high_output=True),
        'source_matched_post_google_promos': dict(matched_length=True, stop_pattern=False, post_google_promos=True),
        'source_matched_high_output_post_google_promos': dict(matched_length=True, stop_pattern=False, high_output=True, post_google_promos=True),
        'source_matched_gemini_generation_batch': dict(matched_length=True, stop_pattern=False, gemini_generation_batch=True),
        'source_matched_with_personas': dict(matched_length=True, stop_pattern=False, include_personas=True),
        'source_matched_from_scratch': dict(matched_length=True, stop_pattern=False, reuse_pilot=False),
        'balanced_short_chains_pilot_length_batch':dict(matched_length=False,stop_pattern=False,balanced_pool=True,gemini_generation_batch=True),
        'balanced_short_chains_source_matched_batch':dict(matched_length=True,stop_pattern=False,balanced_pool=True,gemini_generation_batch=True),
        'balanced_shared_chain_pilot_length_batch':dict(matched_length=False,stop_pattern=False,balanced_pool=True,shared_chain=True,gemini_generation_batch=True),
        'balanced_shared_chain_source_matched_batch':dict(matched_length=True,stop_pattern=False,balanced_pool=True,shared_chain=True,gemini_generation_batch=True),
        'gemini_only_all_batch_pilot_length':dict(matched_length=False,stop_pattern=False,active_models=['gemini-4-carbon'],gemini_generation_batch=True,sequential_batch=True),
        'gemini_only_all_batch_source_matched':dict(matched_length=True,stop_pattern=False,active_models=['gemini-4-carbon'],gemini_generation_batch=True,sequential_batch=True),
        'gemini_only_all_batch_source_matched_high_output':dict(matched_length=True,stop_pattern=False,active_models=['gemini-4-carbon'],gemini_generation_batch=True,sequential_batch=True,high_output=True),
        'gemini_only_all_batch_source_matched_post_promos':dict(matched_length=True,stop_pattern=False,active_models=['gemini-4-carbon'],gemini_generation_batch=True,sequential_batch=True,post_google_promos=True),
        'gemini_only_all_batch_pilot_length_post_promos':dict(matched_length=False,stop_pattern=False,active_models=['gemini-4-carbon'],gemini_generation_batch=True,sequential_batch=True,post_google_promos=True),
        'gemini_only_all_batch_source_matched_high_output_post_promos':dict(matched_length=True,stop_pattern=False,active_models=['gemini-4-carbon'],gemini_generation_batch=True,sequential_batch=True,post_google_promos=True,high_output=True),
        'gemini_cap20_batch_pilot_length':dict(matched_length=False,stop_pattern=False,active_models=['gemini-4-carbon'],gemini_generation_batch=True,sequential_batch=True,sequential_cap=20),
        'gemini_cap20_batch_source_matched':dict(matched_length=True,stop_pattern=False,active_models=['gemini-4-carbon'],gemini_generation_batch=True,sequential_batch=True,sequential_cap=20),
        'gemini_cap20_standard_pilot_length':dict(matched_length=False,stop_pattern=False,active_models=['gemini-4-carbon'],gemini_generation_batch=True,sequential_batch=False,sequential_cap=20),
        'gemini_cap20_standard_source_matched':dict(matched_length=True,stop_pattern=False,active_models=['gemini-4-carbon'],gemini_generation_batch=True,sequential_batch=False,sequential_cap=20),
    }
    scenarios = {name: project(docs, cal, measurement, **opts) for name, opts in settings.items()}
    result = {'created_date': '2026-11-20', 'currency': 'USD', 'is_quote_or_spending_authorization': False,
              'source_directory': str(SOURCE.relative_to(ROOT)),
              'inventory': {'calls': len(docs), 'human_proposals': len(proposals), 'human_reviewer_groups': len(reviewer_groups),
                            'assessment_versions': sum(len(g['assessments']) for g in reviewer_groups),
                            'multi_version_reviewer_groups': sum(len(g['assessments']) > 1 for g in reviewer_groups),
                            'call_size_min': min(len(d['proposals']) for d in docs), 'call_size_max': max(len(d['proposals']) for d in docs),
                            'mean_human_body_characters': mean(len(p['proposal_text']) for p in proposals),
                            'prior_proposal_exposures_per_full_chain_model': sum(len(d['proposals']) * (len(d['proposals']) - 1) // 2 for d in docs),
                            'nominal_AI_proposals_two_conditions': len(proposals) * 6,
                            'nominal_AI_reviews_two_conditions': len(reviewer_groups) * 6,
                            'nominal_P05_records_all_success': len(proposals) * 7,
                            'nominal_P10_records_all_success': len(reviewer_groups) * 7},
              'prices_per_million': {k: {'input': v[0], 'output_including_reasoning': v[1]} for k, v in RATES.items()},
              'price_sources': ['https://developers.openai.com/api/docs/models/gpt-5.6-sol',
                                'https://aistudio.google.com/docs/pricing', 'https://platform.claude.com/docs/en/about-claude/pricing'],
              'generation_calibration': cal, 'measurement_proxies_from_historical_astra': measurement,
              'scenarios': scenarios,
              'limitations': ['Not a confidence interval or guaranteed maximum; one-call calibration.',
                              'GPT-5.6 token usage is proxied by retained Astra, not measured GPT-5.6.',
                              'Flash output token use is proxied by historical Astra measurement; current Flash pilot has no locally imported completed usage.',
                              'Longer generated proposals and extraction length scaling are explicit scenarios, not frozen call-specific formats.',
                              'Context-infeasible requests are flagged but costed as hypothetical work; actual dispatch can block them and spend less.',
                              'No cache-hit discounts. GPT input includes a 25% cache-write allowance; long-context premium applied above 272K.',
                              'One attempt per newly scheduled job; no recovery draws. P05 success is assumed for costing downstream P10.',
                              'One selected assessment per reviewer group; 32 groups need version selection.',
                              'P00 packet curation, P12 expert-calibrated matching, human quality/coding fees, compute rental, taxes and price changes for GPT are excluded.',
                              'Previously spent money is excluded from remaining-spend scenarios; current pilot generation is reused.'],
              'source_hashes': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
    dest = ROOT / 'docs/plans/NOVO_full_dataset_cost_estimate.json'
    dest.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'inventory': result['inventory'], 'scenarios': {k: {x:v[x] for x in ['total_usd','by_stage_usd','by_model_usd','flags']} for k,v in scenarios.items()}}, indent=2))


if __name__ == '__main__':
    main()
