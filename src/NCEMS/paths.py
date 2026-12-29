"""Repository-root resolution and symlink-aware NCEMS output isolation."""
from pathlib import Path

class PathPolicyError(ValueError):
    pass

def find_project_root(start=None):
    candidate = Path(start or Path.cwd()).expanduser().resolve()
    if candidate.is_file():
        candidate = candidate.parent
    for parent in (candidate, *candidate.parents):
        if (parent / "notebooks-NCEMS").is_dir() and (parent / "src").is_dir():
            return parent
    raise PathPolicyError("Cannot resolve repository containing notebooks-NCEMS/ and src/")

def resolve_path(root, path, *, within=None):
    root = Path(root).resolve()
    candidate = Path(path).expanduser()
    candidate = (root / candidate).resolve() if not candidate.is_absolute() else candidate.resolve()
    boundary = Path(within).resolve() if within is not None else root
    if not candidate.is_relative_to(boundary):
        raise PathPolicyError(f"Path escapes allowed root {boundary}: {candidate}")
    return candidate

def version_path(root, version):
    if not isinstance(version, str) or not version or version in (".", "..") or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_- ." for c in version) or "/" in version:
        raise PathPolicyError("Version/run ID must be a nonempty filesystem-safe name")
    return resolve_path(root, version, within=root)
