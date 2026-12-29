"""Atomic, inspectable artifacts for the NOVO job runner (no network imports)."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from typing import Any


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def file_digest(path: str | Path) -> str:
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else hashlib.sha256(stream.read()).hexdigest()


def safe_component(value: Any) -> str:
    text = str(value)
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}", text) and text not in {".", ".."}:
        return text
    return "id-" + hashlib.sha256(text.encode()).hexdigest()[:32]


def atomic_json(path: str | Path, value: Any, *, overwrite: bool = False) -> str:
    """Publish one JSON artifact durably; existing different data is an error."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (canonical_json(value) + "\n").encode("utf-8")
    if path.exists():
        if path.read_bytes() == data:
            return file_digest(path)
        if not overwrite:
            raise FileExistsError(f"Refusing to replace immutable artifact: {path}")
    fd, temporary = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if overwrite:
            os.replace(temporary, path)
        else:
            # Same-directory hard-link publication is atomic and never clobbers.
            # Another constructor can publish the manifest before our link call.
            try:
                os.link(temporary, path)
            except FileExistsError:
                if path.read_bytes() != data:
                    raise FileExistsError(f"Refusing to replace immutable artifact: {path}") from None
            os.unlink(temporary)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return file_digest(path)


def read_json(path: str | Path, expected_hash: str | None = None) -> Any:
    path = Path(path)
    if expected_hash and file_digest(path) != expected_hash:
        raise ValueError(f"Artifact integrity mismatch: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def job_directory(run_dir: str | Path, job: dict) -> Path:
    path = Path(run_dir).resolve()
    for key, default in (("call_id", "no-call"), ("condition", "measurement"), ("model", "offline"), ("replicate_id", "r1"), ("job_id", None)):
        value = job.get(key, default)
        if value is None:
            raise ValueError(f"Missing artifact identity: {key}")
        path = path / safe_component(value)
    return path


def atomic_jsonl(path: str | Path, records: list[dict]) -> str:
    """Publish a replaceable derived JSONL export, never a live job ledger."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".export-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            for record in records:
                stream.write(canonical_json(record) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return file_digest(path)
