"""Transactional run state and selected-output integrity for NOVO.

SQLite state is mutable; attempt files and scientific requests are immutable.
One coordinator owns a run lock. Provider execution cannot be exactly-once.
"""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import time
import uuid

from .artifacts import atomic_json, atomic_jsonl, canonical_json, digest, job_directory, read_json

SCHEMA_VERSION = 1
TERMINAL = {"succeeded", "failed_terminal", "blocked_dependency", "blocked_input"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class RunLockedError(RuntimeError):
    pass


class IntegrityError(RuntimeError):
    pass


class BudgetExceeded(RuntimeError):
    pass


class JobStore:
    """Use from the coordinator thread; worker threads only perform API requests."""
    def __init__(self, run_dir: str | Path, manifest: dict | None = None):
        self.run_dir = Path(run_dir).resolve()
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self._lock_depth = 0
        manifest_path = self.run_dir / "run_manifest.json"
        if manifest_path.exists():
            saved = read_json(manifest_path)
            if manifest is not None and digest(saved) != digest(manifest):
                raise IntegrityError("Run manifest differs; create a new run instead of resuming")
            self.manifest = saved
        else:
            self.manifest = manifest or {"schema_version": "novo_run_v1", "run_id": self.run_dir.name}
            atomic_json(manifest_path, self.manifest)
        self.run_id = str(self.manifest.get("run_id") or self.run_dir.name)
        self.connection = sqlite3.connect(self.run_dir / "runtime.sqlite", timeout=30)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys=ON")
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA synchronous=FULL")
        version = self.connection.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, SCHEMA_VERSION):
            raise IntegrityError(f"Unsupported runtime schema version: {version}")
        self._initialize()
        stored = self.connection.execute("SELECT manifest_hash FROM runs WHERE run_id=?", (self.run_id,)).fetchone()
        if stored and stored[0] != digest(self.manifest):
            raise IntegrityError("Database and manifest disagree")
        with self.connection:
            self.connection.execute("INSERT OR IGNORE INTO runs VALUES (?,?,?,?,?)", (self.run_id, digest(self.manifest), "planned", utc_now(), None))

    def _initialize(self):
        self.connection.executescript('''
        CREATE TABLE IF NOT EXISTS runs(run_id TEXT PRIMARY KEY, manifest_hash TEXT NOT NULL,
          status TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT);
        CREATE TABLE IF NOT EXISTS jobs(job_id TEXT PRIMARY KEY, spec_json TEXT NOT NULL,
          spec_hash TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'planned', selected_attempt TEXT UNIQUE,
          last_error TEXT, ready_at REAL NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS dependencies(job_id TEXT NOT NULL REFERENCES jobs(job_id),
          parent_id TEXT NOT NULL REFERENCES jobs(job_id), position INTEGER NOT NULL,
          PRIMARY KEY(job_id,parent_id));
        CREATE TABLE IF NOT EXISTS attempts(attempt_id TEXT PRIMARY KEY,
          job_id TEXT NOT NULL REFERENCES jobs(job_id), number INTEGER NOT NULL,
          status TEXT NOT NULL, request_hash TEXT NOT NULL, request_path TEXT NOT NULL,
          request_file_hash TEXT NOT NULL, response_path TEXT, response_file_hash TEXT,
          parsed_path TEXT, parsed_file_hash TEXT, owner TEXT NOT NULL, lease_until REAL,
          dispatched_at TEXT, received_at TEXT, error_class TEXT, error_message TEXT,
          usage_json TEXT, created_at TEXT NOT NULL, UNIQUE(job_id,number));
        CREATE TABLE IF NOT EXISTS artifacts(path TEXT PRIMARY KEY, attempt_id TEXT,
          kind TEXT NOT NULL, file_hash TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(event_id INTEGER PRIMARY KEY AUTOINCREMENT,
          timestamp TEXT NOT NULL, job_id TEXT, attempt_id TEXT, event_type TEXT NOT NULL,
          payload_json TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS budget_reservations(attempt_id TEXT PRIMARY KEY REFERENCES attempts(attempt_id),
          reserved_tokens INTEGER NOT NULL, charged_tokens INTEGER NOT NULL,
          status TEXT NOT NULL, actual_tokens INTEGER);
        ''')
        self.connection.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        self.connection.commit()

    def close(self):
        self.connection.close()

    @contextmanager
    def coordinator_lock(self):
        if self._lock_depth:
            self._lock_depth += 1
            try:
                yield
            finally:
                self._lock_depth -= 1
            return
        fd = os.open(self.run_dir / "coordinator.lock", os.O_CREAT | os.O_RDWR, 0o600)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise RunLockedError(f"Another coordinator owns run {self.run_id}") from exc
            os.ftruncate(fd, 0)
            os.write(fd, canonical_json({"pid": os.getpid(), "started_at": utc_now()}).encode())
            self._lock_depth = 1
            try:
                yield
            finally:
                self._lock_depth = 0
                fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)

    def event(self, kind, job_id=None, attempt_id=None, **payload):
        self.connection.execute("INSERT INTO events(timestamp,job_id,attempt_id,event_type,payload_json) VALUES (?,?,?,?,?)", (utc_now(), job_id, attempt_id, kind, canonical_json(payload)))

    def add_jobs(self, jobs: list[dict]):
        """Idempotent immutable scheduling; reject dangling/cyclic dependencies."""
        seen = set()
        for job in jobs:
            if not isinstance(job.get("job_id"), str) or not job["job_id"]:
                raise ValueError("Every job requires a nonempty job_id")
            if job["job_id"] in seen:
                raise ValueError("Duplicate job IDs in schedule")
            seen.add(job["job_id"])
        with self.coordinator_lock(), self.connection:
            for job in jobs:
                old = self.connection.execute("SELECT spec_hash FROM jobs WHERE job_id=?", (job["job_id"],)).fetchone()
                if old and old[0] != digest(job):
                    raise IntegrityError(f"Job specification changed: {job['job_id']}")
                self.connection.execute("INSERT OR IGNORE INTO jobs(job_id,spec_json,spec_hash,created_at) VALUES (?,?,?,?)", (job["job_id"], canonical_json(job), digest(job), utc_now()))
            all_ids = {r[0] for r in self.connection.execute("SELECT job_id FROM jobs")}
            for job in jobs:
                parents = job.get("dependencies", [])
                if len(parents) != len(set(parents)):
                    raise ValueError("Duplicate dependency")
                for position, parent in enumerate(parents):
                    if parent not in all_ids or parent == job["job_id"]:
                        raise ValueError(f"Invalid dependency: {parent}")
                    self.connection.execute("INSERT OR IGNORE INTO dependencies VALUES (?,?,?)", (job["job_id"], parent, position))
            graph = {j: [] for j in all_ids}
            for row in self.connection.execute("SELECT job_id,parent_id FROM dependencies"):
                graph[row[0]].append(row[1])
            visited, active = set(), set()
            def visit(node):
                if node in active:
                    raise ValueError("Dependency cycle in schedule")
                if node in visited:
                    return
                active.add(node)
                for parent in graph[node]:
                    visit(parent)
                active.remove(node)
                visited.add(node)
            for node in graph:
                visit(node)
            self.event("schedule_validated", count=len(jobs))
        self.refresh_ready()

    def jobs(self, status: str | None = None) -> list[dict]:
        sql, values = "SELECT * FROM jobs", ()
        if status:
            sql += " WHERE status=?"
            values = (status,)
        sql += " ORDER BY created_at,job_id"
        return [{**json.loads(r["spec_json"]), "status": r["status"], "selected_attempt": r["selected_attempt"], "last_error": r["last_error"]} for r in self.connection.execute(sql, values)]

    def get_job(self, job_id: str) -> dict:
        row = self.connection.execute("SELECT * FROM jobs WHERE job_id=?", (job_id,)).fetchone()
        if not row:
            raise KeyError(job_id)
        return {**json.loads(row["spec_json"]), "status": row["status"], "selected_attempt": row["selected_attempt"], "last_error": row["last_error"]}

    def refresh_ready(self):
        with self.connection:
            # Repeated passes propagate a terminal ancestor through the DAG.
            changed = True
            while changed:
                changed = False
                for row in self.connection.execute("SELECT job_id,status,ready_at FROM jobs WHERE status IN ('planned','ready','retry_wait','blocked_dependency')").fetchall():
                    parents = [r[0] for r in self.connection.execute("SELECT j.status FROM dependencies d JOIN jobs j ON j.job_id=d.parent_id WHERE d.job_id=?", (row[0],))]
                    if any(x in {"failed_terminal", "blocked_input", "blocked_dependency"} for x in parents):
                        state = "blocked_dependency"
                    elif all(x == "succeeded" for x in parents) and row[2] <= time.time():
                        state = "ready"
                    elif row[1] == "retry_wait":
                        state = "retry_wait"
                    else:
                        state = "planned"
                    if state != row[1]:
                        self.connection.execute("UPDATE jobs SET status=? WHERE job_id=?", (state, row[0]))
                        changed = True

    def attempt_path(self, job_id: str, attempt_id: str) -> Path:
        return job_directory(self.run_dir, self.get_job(job_id)) / "attempts" / attempt_id

    def claim(self, job_id: str, request: dict, *, owner: str, reserve_tokens: int = 0,
              token_budget: int | None = None, lease_seconds: float = 3600) -> dict:
        if reserve_tokens < 0:
            raise ValueError("Negative token reservation")
        attempt_id = uuid.uuid4().hex
        directory = self.attempt_path(job_id, attempt_id)
        request_path = directory / "request.json"
        # No provider side effect yet: an orphan request file is harmless.
        file_hash = atomic_json(request_path, request)
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            row = self.connection.execute("SELECT status FROM jobs WHERE job_id=?", (job_id,)).fetchone()
            if not row or row[0] != "ready":
                raise IntegrityError("Job is not ready to claim")
            charged = self.connection.execute("SELECT COALESCE(SUM(charged_tokens),0) FROM budget_reservations").fetchone()[0]
            if token_budget is not None and charged + reserve_tokens > token_budget:
                raise BudgetExceeded("Run token budget would be exceeded")
            number = self.connection.execute("SELECT COALESCE(MAX(number),0)+1 FROM attempts WHERE job_id=?", (job_id,)).fetchone()[0]
            self.connection.execute('''INSERT INTO attempts(attempt_id,job_id,number,status,request_hash,request_path,
              request_file_hash,owner,lease_until,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)''', (attempt_id, job_id, number, "prepared", digest(request), str(request_path.relative_to(self.run_dir)), file_hash, owner, time.time()+lease_seconds, utc_now()))
            self.connection.execute("INSERT INTO budget_reservations VALUES (?,?,?,?,?)", (attempt_id, reserve_tokens, reserve_tokens, "reserved", None))
            self.connection.execute("UPDATE jobs SET status='running' WHERE job_id=?", (job_id,))
            self.event("claimed", job_id, attempt_id, reserve_tokens=reserve_tokens)
        return self.get_attempt(attempt_id)

    def get_attempt(self, attempt_id: str) -> dict:
        row = self.connection.execute("SELECT * FROM attempts WHERE attempt_id=?", (attempt_id,)).fetchone()
        if not row:
            raise KeyError(attempt_id)
        return dict(row)

    def mark_dispatched(self, attempt_id):
        with self.connection:
            self.connection.execute("UPDATE attempts SET status='dispatched',dispatched_at=? WHERE attempt_id=? AND status='prepared'", (utc_now(), attempt_id))
            attempt = self.get_attempt(attempt_id)
            self.event("dispatched", attempt["job_id"], attempt_id)

    def record_response(self, attempt_id: str, response: dict) -> dict:
        attempt = self.get_attempt(attempt_id)
        path = self.attempt_path(attempt["job_id"], attempt_id) / "response.json"
        file_hash = atomic_json(path, response)
        self.attach_response(attempt_id, path, file_hash)
        self.record_usage(attempt_id, response)
        return response

    def attach_response(self, attempt_id: str, path: Path, file_hash: str):
        with self.connection:
            self.connection.execute("UPDATE attempts SET status='received',response_path=?,response_file_hash=?,received_at=? WHERE attempt_id=?", (str(path.relative_to(self.run_dir)), file_hash, utc_now(), attempt_id))
            self.connection.execute("INSERT OR IGNORE INTO artifacts VALUES (?,?,?,?,?)", (str(path.relative_to(self.run_dir)), attempt_id, "response", file_hash, utc_now()))

    def record_usage(self, attempt_id: str, response: dict):
        usage = response.get("usage") or {}
        actual = usage.get("total_tokens")
        if actual is None and usage.get("input_tokens") is not None and usage.get("output_tokens") is not None:
            actual = usage["input_tokens"] + usage["output_tokens"]
        if actual is not None:
            actual = max(0, int(actual))
        with self.connection:
            self.connection.execute("UPDATE attempts SET usage_json=? WHERE attempt_id=?", (canonical_json(usage), attempt_id))
            self.connection.execute("UPDATE budget_reservations SET actual_tokens=?,charged_tokens=COALESCE(?,reserved_tokens) WHERE attempt_id=?", (actual, actual, attempt_id))

    def succeed(self, attempt_id: str, parsed: dict, response: dict):
        attempt = self.get_attempt(attempt_id)
        job = self.get_job(attempt["job_id"])
        if job["selected_attempt"]:
            if job["selected_attempt"] != attempt_id:
                raise IntegrityError("Job already has another selected result")
            return
        path = self.attempt_path(job["job_id"], attempt_id) / "parsed.json"
        file_hash = atomic_json(path, parsed)
        usage = response.get("usage") or {}
        actual = usage.get("total_tokens")
        if actual is None and usage.get("input_tokens") is not None and usage.get("output_tokens") is not None:
            actual = usage["input_tokens"] + usage["output_tokens"]
        if actual is not None:
            actual = max(0, int(actual))
        with self.connection:
            self.connection.execute("UPDATE attempts SET status='succeeded',parsed_path=?,parsed_file_hash=?,usage_json=?,lease_until=NULL WHERE attempt_id=?", (str(path.relative_to(self.run_dir)), file_hash, canonical_json(usage), attempt_id))
            self.connection.execute("UPDATE jobs SET status='succeeded',selected_attempt=?,last_error=NULL WHERE job_id=? AND selected_attempt IS NULL", (attempt_id, job["job_id"]))
            self.connection.execute("UPDATE budget_reservations SET status='settled',actual_tokens=?,charged_tokens=COALESCE(?,reserved_tokens) WHERE attempt_id=?", (actual, actual, attempt_id))
            self.connection.execute("INSERT OR IGNORE INTO artifacts VALUES (?,?,?,?,?)", (str(path.relative_to(self.run_dir)), attempt_id, "parsed", file_hash, utc_now()))
            self.event("succeeded", job["job_id"], attempt_id)
        self._selected_pointer(job["job_id"])

    def _selected_pointer(self, job_id):
        job = self.get_job(job_id)
        if job["selected_attempt"]:
            attempt = self.get_attempt(job["selected_attempt"])
            atomic_json(job_directory(self.run_dir, job) / "selected.json", {"job_id": job_id, "attempt_id": attempt["attempt_id"], "parsed_path": attempt["parsed_path"], "parsed_file_hash": attempt["parsed_file_hash"]})

    def fail(self, attempt_id: str, error_class: str, message: str, *, retryable=False,
             ambiguous=False, max_attempts=1, delay_seconds=0):
        attempt = self.get_attempt(attempt_id)
        if self.get_job(attempt["job_id"])["selected_attempt"]:
            raise IntegrityError("Cannot overwrite a committed selected result with a failure")
        if ambiguous:
            state = "needs_reconciliation"
        elif retryable and attempt["number"] < max_attempts:
            state = "retry_wait"
        else:
            state = "failed_terminal"
        with self.connection:
            self.connection.execute("UPDATE attempts SET status=?,error_class=?,error_message=?,lease_until=NULL WHERE attempt_id=?", (state, error_class, message, attempt_id))
            self.connection.execute("UPDATE jobs SET status=?,last_error=?,ready_at=? WHERE job_id=?", (state, message, time.time()+delay_seconds, attempt["job_id"]))
            # Unknown usage stays conservatively charged at the reserved bound.
            self.connection.execute("UPDATE budget_reservations SET status=? WHERE attempt_id=?", ("uncertain" if ambiguous else "settled_unknown", attempt_id))
            self.event(state, attempt["job_id"], attempt_id, error_class=error_class, message=message)

    def block_input(self, job_id, message):
        with self.connection:
            self.connection.execute("UPDATE jobs SET status='blocked_input',last_error=? WHERE job_id=? AND status IN ('planned','ready')", (message, job_id))
            self.event("blocked_input", job_id, reason=message)

    def selected_outputs(self, job_ids: list[str] | None = None) -> dict[str, dict]:
        outputs = {}
        ids = [j["job_id"] for j in self.jobs("succeeded")] if job_ids is None else job_ids
        for job_id in ids:
            job = self.get_job(job_id)
            if job["status"] != "succeeded" or not job["selected_attempt"]:
                raise IntegrityError(f"Dependency not complete: {job_id}")
            attempt = self.get_attempt(job["selected_attempt"])
            try:
                read_json(self.run_dir / attempt["request_path"], attempt["request_file_hash"])
                read_json(self.run_dir / attempt["response_path"], attempt["response_file_hash"])
                outputs[job_id] = read_json(self.run_dir / attempt["parsed_path"], attempt["parsed_file_hash"])
            except (OSError, ValueError, TypeError) as exc:
                raise IntegrityError(f"Selected artifact integrity failure for {job_id}: {exc}") from exc
        return outputs

    def reconcile(self, validator=None) -> dict:
        """Recover under an exclusive lock; never re-submit an API request."""
        from .runner import validate_response, validate_transport
        validate = validator or validate_response
        recovered, uncertain, prepared, invalid = [], [], [], []
        with self.coordinator_lock():
            self.selected_outputs()  # refuse a corrupt succeeded record
            for job in self.jobs("succeeded"):
                self._selected_pointer(job["job_id"])
            pending = self.connection.execute("SELECT * FROM attempts WHERE status IN ('prepared','dispatched','received','needs_reconciliation') ORDER BY created_at").fetchall()
            for row in pending:
                attempt = dict(row)
                job = self.get_job(attempt["job_id"])
                if job["status"] == "succeeded":
                    continue
                response_path = self.attempt_path(job["job_id"], attempt["attempt_id"]) / "response.json"
                if response_path.exists():
                    try:
                        request = read_json(self.run_dir / attempt["request_path"], attempt["request_file_hash"])
                        response = read_json(response_path, attempt["response_file_hash"])
                        from .artifacts import file_digest
                        self.attach_response(attempt["attempt_id"], response_path, file_digest(response_path))
                        self.record_usage(attempt["attempt_id"], response)
                        validate_transport(request, response)
                        parsed = validate(request, response)
                        self.succeed(attempt["attempt_id"], parsed, response)
                        recovered.append(job["job_id"])
                    except Exception as exc:
                        self.fail(attempt["attempt_id"], "recovery_validation", str(exc), ambiguous=True)
                        invalid.append(job["job_id"])
                elif not attempt["dispatched_at"]:
                    with self.connection:
                        self.connection.execute("UPDATE attempts SET status='cancelled_before_dispatch',lease_until=NULL WHERE attempt_id=?", (attempt["attempt_id"],))
                        self.connection.execute("UPDATE budget_reservations SET status='released',charged_tokens=0 WHERE attempt_id=?", (attempt["attempt_id"],))
                        self.connection.execute("UPDATE jobs SET status='ready' WHERE job_id=?", (job["job_id"],))
                        self.event("recovered_before_dispatch", job["job_id"], attempt["attempt_id"])
                    prepared.append(job["job_id"])
                else:
                    self.fail(attempt["attempt_id"], "unknown_provider_outcome", "Dispatched attempt has no durable response; reconcile before any resubmission", ambiguous=True)
                    uncertain.append(job["job_id"])
            self.refresh_ready()
        return {"recovered": recovered, "uncertain": uncertain, "prepared_reset": prepared, "invalid": invalid}

    def resolve_uncertain(self, job_id: str, *, resolution: str, reason: str):
        """Explicit operator resolution; resubmission must be enabled in manifest."""
        if not reason.strip():
            raise ValueError("Resolution reason is required")
        with self.coordinator_lock(), self.connection:
            job = self.get_job(job_id)
            if job["status"] != "needs_reconciliation":
                raise ValueError("Job does not need reconciliation")
            if resolution == "allow_resubmit":
                policy = self.manifest.get("runtime", self.manifest.get("config", {}).get("runtime", {})).get("ambiguous_outcome_policy", "hold")
                if policy != "allow_resubmit":
                    raise ValueError("Frozen run policy does not permit uncertain resubmission")
                state = "ready"
            elif resolution == "terminal":
                state = "failed_terminal"
            else:
                raise ValueError("Expected allow_resubmit or terminal")
            self.connection.execute("UPDATE attempts SET status='uncertain_resolved' WHERE job_id=? AND status='needs_reconciliation'", (job_id,))
            self.connection.execute("UPDATE jobs SET status=?,last_error=? WHERE job_id=?", (state, reason, job_id))
            self.event("uncertainty_resolved", job_id, resolution=resolution, reason=reason, potential_duplicate_cost=resolution == "allow_resubmit")

    def status(self) -> dict:
        counts = {r[0]: r[1] for r in self.connection.execute("SELECT status,COUNT(*) FROM jobs GROUP BY status")}
        attempts = self.connection.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
        charged = self.connection.execute("SELECT COALESCE(SUM(charged_tokens),0) FROM budget_reservations").fetchone()[0]
        breakdown = {}
        panels = {}
        for job in self.jobs():
            key = "/".join(str(job.get(k, "")) for k in ("call_id", "condition", "model"))
            group = breakdown.setdefault(key, {})
            group[job["status"]] = group.get(job["status"], 0)+1
            identity = {k:job.get(k) for k in ("task", "call_id", "condition", "model", "target_id", "replicate_id")}
            panel = panels.setdefault(digest(identity), {**identity, "expected_jobs": 0, "succeeded_jobs": 0})
            panel["expected_jobs"] += 1
            panel["succeeded_jobs"] += job["status"] == "succeeded"
        for panel in panels.values():
            panel["complete"] = panel["expected_jobs"] == panel["succeeded_jobs"]
        chains = [p for p in panels.values() if p["condition"] == "G-sequential-different"]
        panel_summary = {"expected_panels":len(panels), "completed_panels":sum(p["complete"] for p in panels.values()),
                         "expected_sequential_chains":len(chains), "completed_sequential_chains":sum(p["complete"] for p in chains)}
        total = sum(counts.values())
        usage_rows = [json.loads(r[0] or '{}') for r in self.connection.execute("SELECT usage_json FROM attempts WHERE dispatched_at IS NOT NULL")]
        usage = {"known_input_tokens": sum(int(u.get("input_tokens") or 0) for u in usage_rows),
                 "known_output_tokens": sum(int(u.get("output_tokens") or 0) for u in usage_rows),
                 "attempts_with_unknown_total_usage": sum(u.get("total_tokens") is None and (u.get("input_tokens") is None or u.get("output_tokens") is None) for u in usage_rows)}
        return {"usage": usage, "run_id": self.run_id, "total_jobs": total, "counts": counts, "attempts": attempts,
                "charged_or_reserved_tokens": charged, "complete": bool(total) and counts.get("succeeded", 0) == total,
                "all_jobs_resolved": bool(total) and all(x in TERMINAL for x in counts), "by_cell": breakdown,
                "panel_summary":panel_summary, "panels":list(panels.values())}

    def export(self, path: str | Path | None = None) -> dict:
        selected = self.selected_outputs()
        destination = Path(path) if path else self.run_dir / "exports"
        destination.mkdir(parents=True, exist_ok=True)
        records = []
        generation_records = []
        for job in self.jobs():
            record = dict(job)
            if job["job_id"] in selected:
                record["output"] = selected[job["job_id"]]
                attempt = self.get_attempt(job["selected_attempt"])
                envelope = read_json(self.run_dir / attempt["response_path"], attempt["response_file_hash"])
                generation_records.append({
                    **{key: job.get(key) for key in ("job_id", "task", "call_id", "condition", "model", "target_id", "slot_index", "replicate_id")},
                    "run_id": self.run_id, "attempt_id": attempt["attempt_id"],
                    "request_hash": attempt["request_hash"], "request_path": attempt["request_path"],
                    "response_path": attempt["response_path"], "response_hash": attempt["response_file_hash"],
                    "returned_model": envelope.get("returned_model"), "provider_request_id": envelope.get("request_id"),
                    "usage": envelope.get("usage"), "finish_reason": envelope.get("finish_reason"),
                    "output": record["output"]})
            records.append(record)
        # Exports are derived snapshots, allowed to change as this run progresses.
        atomic_json(destination / "jobs.json", records, overwrite=True)
        atomic_json(destination / "status.json", self.status(), overwrite=True)
        atomic_json(destination / "attempts.json", [dict(r) for r in self.connection.execute("SELECT * FROM attempts ORDER BY created_at")], overwrite=True)
        atomic_jsonl(destination / "generation_records.jsonl", generation_records)
        return {"directory": str(destination), "jobs": str(destination / "jobs.json"),
                "generation_records": str(destination / "generation_records.jsonl"), "status": self.status()}
