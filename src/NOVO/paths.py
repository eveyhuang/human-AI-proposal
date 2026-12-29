"""Repository-root based input and output paths; no dependence on notebook CWD."""
from pathlib import Path
import re
from .provenance import canonical_hash


class PathPolicyError(ValueError):
    pass


def find_project_root(start=None):
    start = Path(start or Path.cwd()).expanduser().resolve()
    if start.is_file():
        start = start.parent
    for candidate in (start, *start.parents):
        if (candidate / "src" / "NOVO").is_dir() and (candidate / "notebooks-NOVO").is_dir():
            return candidate
    raise PathPolicyError("Cannot find NOVO repository root; provide project_root explicitly")


def resolve_path(project_root, path, *, within=None):
    root = Path(project_root).expanduser().resolve()
    path = Path(path).expanduser()
    resolved = (path if path.is_absolute() else root / path).resolve()
    boundary = Path(within).resolve() if within else root
    if resolved != boundary and boundary not in resolved.parents:
        raise PathPolicyError(f"Path outside allowed root {boundary}: {resolved}")
    return resolved


def output_path(project_root, kind, *parts):
    roots = {"prepared": "data/NOVO-data/prepared", "generated": "data/NOVO-data/generated", "results": "results-NOVO"}
    if kind not in roots:
        raise PathPolicyError(f"Unknown output kind: {kind}")
    base = resolve_path(project_root, roots[kind])
    return resolve_path(project_root, base.joinpath(*parts), within=base)


def safe_component(value):
    value = str(value)
    slug = re.sub(r"[^A-Za-z0-9._-]", "_", value).strip("._-")[:48] or "id"
    return f"{slug}-{canonical_hash(value)[:12]}"
