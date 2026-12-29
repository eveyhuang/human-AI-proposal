"""Study identities and JSON contracts; no providers are imported here."""
from __future__ import annotations
import hashlib
import json
import math

MODELS = ("gpt-5.6-sol", "claude-opus-5-5", "gemini-4-carbon")
PROPOSAL_CONDITIONS = ("G-independent", "G-sequential-different", "G-persona")
REVIEW_CONDITIONS = ("R-independent", "R-focus-diverse", "R-persona")
CRITERIA = (
    ("scientific_merit_and_innovation", "Scientific Merit and Innovation"),
    ("feasibility", "Feasibility"),
    ("data_sources_and_limitations", "Data Sources and Limitations"),
    ("open_science_compliance", "Open Science Compliance"),
)

def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()).hexdigest()

def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def numeric_score(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (ValueError, TypeError):
        return None
    return result if math.isfinite(result) else None

def clean_text(value):
    return value.strip() if isinstance(value, str) else ""

def source_id(value):
    number = numeric_score(value)
    return str(int(number)) if number is not None and number.is_integer() else str(value).strip()

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    temporary.replace(path)

def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text("".join(json.dumps(r, ensure_ascii=False, allow_nan=False) + "\n" for r in rows))
    temporary.replace(path)
