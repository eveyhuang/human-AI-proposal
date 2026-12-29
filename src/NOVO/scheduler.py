"""Pure scheduling identities and bounded provider rate-window accounting."""
from __future__ import annotations
from collections import deque
import time
from .artifacts import digest


def logical_job_id(*, run_id, task, call_id, condition, model, replicate_id, slot_index, target_id=None):
    identity = dict(run_id=run_id, task=task, call_id=call_id, condition=condition,
                    model=model, replicate_id=replicate_id, slot_index=slot_index, target_id=target_id)
    return "job-" + digest(identity)[:32]


def provider_for(model: str) -> str:
    if model.startswith("gpt-"):
        return "openai"
    if model.startswith("gemini-"):
        return "google"
    if model.startswith("claude-"):
        return "anthropic"
    return "mock"


class RateWindow:
    """Conservative request/token admission; counts attempted submissions."""
    def __init__(self, limits=None, clock=time.monotonic):
        self.limits = limits or {}
        self.clock = clock
        self.entries = {}

    def wait_seconds(self, provider, tokens):
        rule = self.limits.get(provider, {})
        seconds = float(rule.get("window_seconds", 60))
        queue = self.entries.setdefault(provider, deque())
        now = self.clock()
        while queue and now - queue[0][0] >= seconds:
            queue.popleft()
        token_limit = rule.get("tokens")
        request_limit = rule.get("requests")
        if token_limit is not None and tokens > token_limit:
            raise ValueError("Single request exceeds provider token-window limit")
        if request_limit is not None and request_limit < 1:
            raise ValueError("Provider request limit must be positive")
        if ((request_limit is not None and len(queue) >= request_limit) or
            (token_limit is not None and sum(n for _, n in queue)+tokens > token_limit)):
            return max(0.001, seconds-(now-queue[0][0]))
        return 0.0

    def record(self, provider, tokens):
        self.entries.setdefault(provider, deque()).append((self.clock(), tokens))
