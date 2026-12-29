"""Offline scientific contracts shared by ingestion and scheduling."""
from __future__ import annotations
import math

SCHEMA_VERSION = "novo_v1"
MODELS = ("gpt-6.2-astra", "gemini-4-carbon", "claude-fable-5-2")
FUTURE_MODELS = ("gpt-5.6-sol", "gemini-4-carbon", "claude-opus-5-5")
MODEL_PANELS = (MODELS, ("gpt-6.2-astra", "gemini-4-carbon", "claude-opus-5-5"), FUTURE_MODELS, ("gemini-4-carbon",))
PROPOSAL_CONDITIONS = ("G-independent", "G-persona", "G-sequential-different")
REVIEW_CONDITIONS = ("R-independent", "R-persona", "R-focus-diverse")
ACTIVE_PROMPTS = tuple(f"P{i:02d}" for i in range(15) if i not in (4, 6, 11))


class ContractError(ValueError):
    pass


def require_fields(record, fields, context="record"):
    missing = [key for key in fields if key not in record or record[key] is None]
    if missing:
        raise ContractError(f"{context}: missing {', '.join(missing)}")
    return record


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def numeric_score(value):
    if value is None or isinstance(value, bool) or str(value).strip() == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def validate_unique(rows, key, context="records"):
    seen = set()
    for row in rows:
        value = row.get(key)
        if not value or value in seen:
            raise ContractError(f"{context}: missing or duplicate {key}: {value!r}")
        seen.add(value)
    return rows


def eligibility(verified=None, candidate=False, missing_reason="awaiting_scientific_validation"):
    if verified is True:
        return {"eligible": bool(candidate), "status": "verified" if candidate else "ineligible", "reasons": [] if candidate else ["missing_required_text"]}
    if verified is False:
        return {"eligible": False, "status": "ineligible", "reasons": ["excluded_by_policy"]}
    return {"eligible": False, "status": "unresolved", "reasons": [missing_reason]}
