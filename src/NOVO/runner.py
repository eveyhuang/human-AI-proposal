"""Bounded, resumable coordinator shared by CLI and notebook interfaces.

Workers make provider calls only. SQLite and artifact commits stay on the
coordinator thread. Adapters must honor the passed transport timeout: Python
threads cannot safely terminate a remote request or establish its outcome.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import json
import random
import threading
import time
import uuid

from .artifacts import canonical_json, read_json
from .job_store import BudgetExceeded
from .scheduler import provider_for, RateWindow
from .workflow_policy import require_active_task


class TechnicalResponseError(ValueError):
    """Structurally unusable response, eligible only for bounded technical retry."""


class PermanentRequestError(ValueError):
    pass


class TransientRequestError(RuntimeError):
    def __init__(self, message, retry_after=None):
        super().__init__(message)
        self.retry_after = retry_after


def validate_transport(request: dict, response: dict) -> None:
    """Shared envelope/identity/finish checks independent of the text parser."""
    if not isinstance(response, dict):
        raise TechnicalResponseError("Adapter response must be an envelope object")
    if response.get("error"):
        error = response["error"]
        message = error.get("message", str(error)) if isinstance(error, dict) else str(error)
        if response.get("ambiguous") or (isinstance(error, dict) and error.get("ambiguous")):
            raise TimeoutError(message)
        if response.get("retryable") or (isinstance(error, dict) and error.get("retryable")):
            raise TransientRequestError(message, response.get("retry_after"))
        raise PermanentRequestError(message)
    finish = str(response.get("finish_reason") or "").lower()
    accept_all=(request.get('measurement_acceptance_policy')=='accept_all_returned_v1'
                and request.get('task') in {'component_extraction','review_extraction'}
                and isinstance(response.get('raw_response'),str) and bool(response['raw_response'].strip()))
    if not accept_all and finish in {'refusal','safety'}:
        raise PermanentRequestError(f'Provider declined output: {finish}; do not automatically resubmit')
    if not accept_all and finish in {"length", "max_tokens", "max_output_tokens", "incomplete"}:
        raise TechnicalResponseError(f"Truncated output: {finish}")
    returned = response.get("returned_model") or response.get("model")
    allowed = {request.get("model"), *request.get("allowed_returned_models", [])}
    if returned and returned not in allowed:
        raise PermanentRequestError(f"Unexplained returned model: {returned}")


def validate_response(request: dict, response: dict) -> dict:
    """Generic transport/JSON checks; pass a scientific-schema validator too."""
    validate_transport(request, response)
    if request.get('measurement_acceptance_policy')=='accept_all_returned_v1' and request.get('task') in {'component_extraction','review_extraction'}:
        from .ai_models_interface import validate_response as measurement_response
        return measurement_response(request,response)
    parsed = response.get("parsed", response.get("output"))
    if parsed is None:
        raw = response.get("raw_response", response.get("text"))
        if isinstance(raw, dict):
            parsed = raw
        elif isinstance(raw, str):
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise TechnicalResponseError("Response is not valid JSON") from exc
        else:
            raise TechnicalResponseError("Response has no parseable scientific output")
    if not isinstance(parsed, dict):
        raise TechnicalResponseError("Selected output must be a JSON object")
    return parsed


def reservation_tokens(request: dict) -> int:
    """Require explicit bounds for budgeted work; do not guess tokenization."""
    explicit = request.get("reservation_tokens")
    if explicit is not None:
        value = int(explicit)
    else:
        settings = request.get("settings") or {}
        input_bound = request.get("input_token_bound", request.get("input_tokens", request.get("estimated_input_tokens")))
        output_bound = request.get("max_output_tokens", settings.get("max_output_tokens", settings.get("max_tokens")))
        if input_bound is None or output_bound is None:
            raise ValueError("Budgeted request requires input_token_bound and max_output_tokens, or reservation_tokens")
        value = int(input_bound) + int(output_bound)
    if value < 0:
        raise ValueError("Token reservation cannot be negative")
    return value


class Runner:
    def __init__(self, store, adapter, *, request_builder=None, validator=None,
                 provider_concurrency=None, max_attempts=3, retry_delays=(2, 5),
                 per_attempt_timeout_seconds=120, provider_rate_limits=None,
                 failure_hook=None, poll_seconds=0.05, jitter_seed=0):
        self.store = store
        self.adapter = adapter
        self.request_builder = request_builder
        self.validator = validator or validate_response
        self.provider_concurrency = provider_concurrency or {"openai": 1, "google": 1, "anthropic": 1, "mock": 1}
        if any(int(v) < 1 for v in self.provider_concurrency.values()):
            raise ValueError("Provider concurrency must be positive")
        if max_attempts < 1 or per_attempt_timeout_seconds <= 0:
            raise ValueError("Positive attempt count and transport timeout required")
        self.max_attempts = int(max_attempts)
        self.retry_delays = tuple(float(v) for v in retry_delays)
        if any(v < 0 for v in self.retry_delays):
            raise ValueError("Retry delays cannot be negative")
        self.per_attempt_timeout_seconds = per_attempt_timeout_seconds
        self.rate_window = RateWindow(provider_rate_limits)
        self.failure_hook = failure_hook
        self.poll_seconds = max(0.001, poll_seconds)
        self.random = random.Random(jitter_seed)
        self.stop_event = threading.Event()
        self.owner = uuid.uuid4().hex

    def request_stop(self):
        """Stop claiming jobs; in-flight requests finish under transport timeouts."""
        self.stop_event.set()

    def _hook(self, point, job, attempt):
        if self.failure_hook:
            self.failure_hook(point, job, attempt)

    def _generate(self, request):
        function = self.adapter.generate if hasattr(self.adapter, "generate") else self.adapter
        return function(request)

    def _request(self, job):
        require_active_task(job.get('task'))
        if self.request_builder:
            outputs = self.store.selected_outputs(job.get("dependencies", [])) if job.get("dependencies") else {}
            request = self.request_builder(job, outputs)
        else:
            request = dict(job.get("request") or {})
        if not isinstance(request, dict):
            raise ValueError("Request builder must return a dictionary")
        require_active_task(request.get('task'))
        request = json.loads(canonical_json(request))
        request.setdefault("model", job.get("model"))
        if request["model"] != job.get("model"):
            raise ValueError("Requested model differs from immutable scheduled model")
        request.setdefault("timeout_seconds", self.per_attempt_timeout_seconds)
        if float(request["timeout_seconds"]) <= 0:
            raise ValueError("Transport timeout must be positive")
        return request

    def _delay(self, number, retry_after=None):
        base = self.retry_delays[min(number-1, len(self.retry_delays)-1)] if self.retry_delays else 0
        return max(float(retry_after or 0), base + (self.random.uniform(0, min(base*.1, 1)) if base else 0))

    def _fail_exception(self, attempt, exc):
        ambiguous = isinstance(exc, (TimeoutError, ConnectionError)) or bool(getattr(exc, "ambiguous", False)) or bool(getattr(exc, "uncertain", False))
        retryable = isinstance(exc, (TechnicalResponseError, TransientRequestError)) or bool(getattr(exc, "retryable", False))
        # Provider adapters may expose status codes without importing SDK classes here.
        status_code = getattr(exc, "status_code", None)
        if status_code == 429 and getattr(exc,'retryable',None) is not False:
            retryable = True
        elif isinstance(status_code, int) and status_code >= 500:
            ambiguous = True  # cannot assume a 5xx means no provider-side work
        self.store.fail(attempt["attempt_id"], type(exc).__name__, str(exc), retryable=retryable,
                        ambiguous=ambiguous, max_attempts=self.max_attempts,
                        delay_seconds=self._delay(attempt["number"], getattr(exc, "retry_after", None)))

    def run(self, *, max_jobs=None, max_submissions=None, token_budget=None, timeout_seconds=None, job_ids=None):
        """Execute eligible work; bounds apply to this dispatch invocation except
        token_budget, which includes previous run usage and uncertain reservations.
        max_jobs counts unique jobs newly submitted, max_submissions counts attempts.
        """
        for name, value in (("max_jobs", max_jobs), ("max_submissions", max_submissions), ("token_budget", token_budget)):
            if value is not None and value < 0:
                raise ValueError(f"{name} cannot be negative")
        if timeout_seconds is not None and timeout_seconds <= 0:
            raise ValueError("Positive runtime limit required")
        selected_ids=None if job_ids is None else set(job_ids)
        if selected_ids is not None:
            known={j['job_id']:j for j in self.store.jobs()}
            if not selected_ids or not selected_ids<=known.keys(): raise ValueError('Dispatch selection must contain known jobs')
            for jid in selected_ids:
                if any(p not in selected_ids and known[p]['status']!='succeeded' for p in known[jid]['dependencies']):
                    raise ValueError('Dispatch selection omits an uncompleted dependency')
        start = time.monotonic()
        dispatched = set()
        submissions = 0
        stop_reason = None
        running = {}
        inflight_by_provider = {}
        max_workers = sum(int(v) for v in self.provider_concurrency.values())
        with self.store.coordinator_lock():
            recovery = self.store.reconcile(validator=self.validator)
            pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="novo-api")
            try:
                while True:
                    self.store.refresh_ready()
                    if self.stop_event.is_set():
                        stop_reason = stop_reason or "stop_requested"
                    if timeout_seconds is not None and time.monotonic()-start >= timeout_seconds:
                        stop_reason = stop_reason or "runtime_budget"
                    if max_submissions is not None and submissions >= max_submissions:
                        stop_reason = stop_reason or "submission_budget"
                    scheduled_any = False
                    if not stop_reason:
                        for job in self.store.jobs("ready"):
                            if selected_ids is not None and job['job_id'] not in selected_ids: continue
                            if max_jobs is not None and len(dispatched) >= max_jobs and job["job_id"] not in dispatched:
                                continue
                            provider = provider_for(job.get("model", ""))
                            limit = int(self.provider_concurrency.get(provider, self.provider_concurrency.get(job.get("model"), 1)))
                            if inflight_by_provider.get(provider, 0) >= limit:
                                continue
                            prior_attempts = self.store.connection.execute("SELECT COUNT(*) FROM attempts WHERE job_id=? AND status != 'cancelled_before_dispatch'", (job["job_id"],)).fetchone()[0]
                            if prior_attempts >= self.max_attempts:
                                self.store.block_input(job["job_id"], "Attempt bound exhausted before dispatch")
                                continue
                            try:
                                request = self._request(job)
                                reserve = reservation_tokens(request) if token_budget is not None or self.rate_window.limits else int(request.get("reservation_tokens", 0))
                                if self.rate_window.wait_seconds(provider, reserve) > 0:
                                    continue
                                attempt = self.store.claim(job["job_id"], request, owner=self.owner,
                                                           reserve_tokens=reserve, token_budget=token_budget,
                                                           lease_seconds=float(request["timeout_seconds"])+60)
                            except BudgetExceeded:
                                stop_reason = "token_budget"
                                break
                            except Exception as exc:
                                self.store.block_input(job["job_id"], str(exc))
                                continue
                            self._hook("after_claim", job, attempt)
                            self.store.mark_dispatched(attempt["attempt_id"])
                            self._hook("before_provider_call", job, attempt)
                            future = pool.submit(self._generate, request)
                            running[future] = (job, attempt, request, provider)
                            inflight_by_provider[provider] = inflight_by_provider.get(provider, 0)+1
                            self.rate_window.record(provider, reserve)
                            dispatched.add(job["job_id"])
                            submissions += 1
                            scheduled_any = True
                            self._hook("after_dispatch", job, attempt)
                            if max_submissions is not None and submissions >= max_submissions:
                                stop_reason = "submission_budget"
                                break
                    if running:
                        done, _ = wait(running, timeout=self.poll_seconds, return_when=FIRST_COMPLETED)
                        for future in done:
                            job, attempt, request, provider = running.pop(future)
                            inflight_by_provider[provider] -= 1
                            try:
                                response = future.result()
                                if not isinstance(response, dict):
                                    response = {"raw_response": response}
                                self.store.record_response(attempt["attempt_id"], response)
                                self._hook("after_response_saved", job, attempt)
                                # Always enforce transport identity/finish checks, even with custom schema validation.
                                validate_transport(request, response)
                                try:
                                    parsed = self.validator(request, response)
                                except (ValueError, KeyError, TypeError) as exc:
                                    if getattr(exc, "retryable", None) is False:
                                        raise PermanentRequestError(str(exc)) from exc
                                    raise TechnicalResponseError(str(exc)) from exc
                                self.store.succeed(attempt["attempt_id"], parsed, response)
                                self._hook("after_selected", job, attempt)
                            except Exception as exc:
                                self._fail_exception(attempt, exc)
                    self.store.refresh_ready()
                    if not running:
                        ready = self.store.jobs("ready")
                        retry_wait = self.store.jobs("retry_wait")
                        if selected_ids is not None:
                            ready=[j for j in ready if j['job_id'] in selected_ids]
                            retry_wait=[j for j in retry_wait if j['job_id'] in selected_ids]
                        if stop_reason:
                            break
                        if max_jobs is not None and len(dispatched) >= max_jobs:
                            if not any(j["job_id"] in dispatched for j in ready+retry_wait):
                                stop_reason = "job_budget"
                                break
                        if not ready and not retry_wait:
                            break
                        if not scheduled_any:
                            time.sleep(self.poll_seconds)
            finally:
                # Transport timeout is the bound; no unsafe thread cancellation.
                pool.shutdown(wait=True)
            status = self.store.status()
            if status["complete"]:
                reason = "complete"
            else:
                reason = stop_reason or ("needs_reconciliation" if status["counts"].get("needs_reconciliation") else "no_runnable_jobs")
            with self.store.connection:
                self.store.connection.execute("UPDATE runs SET status=?,updated_at=? WHERE run_id=?", (reason, __import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat(), self.store.run_id))
                self.store.event("runner_stopped", reason=reason, submissions=submissions)
            return {**status, "stop_reason": reason, "new_jobs_dispatched": len(dispatched),
                    "new_submissions": submissions, "elapsed_seconds": time.monotonic()-start, "recovery": recovery}
