"""Current workflow retirements; frozen prompts and run artifacts stay historical."""

P06_RETIREMENT = 'P06 source-grounding API audit was retired by user decision on 2026-11-20; use P05 with deterministic source/schema checks.'
RETIRED_PROMPTS = {'P06': P06_RETIREMENT}
RETIRED_STAGES = {'audit-components': P06_RETIREMENT}
RETIRED_TASKS = {'component_audit': P06_RETIREMENT}


def require_active_task(task):
    if task in RETIRED_TASKS:
        raise ValueError(RETIRED_TASKS[task])
