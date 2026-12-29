"""Independent NCEMS config validation; never weakens NOVO's study boundary."""
from __future__ import annotations
import json
from pathlib import Path
from .contracts import MODELS, PROPOSAL_CONDITIONS, REVIEW_CONDITIONS, canonical_hash
from .paths import find_project_root, resolve_path, PathPolicyError

ROOTS = {
    "source_root": "data/NCEMS-data", "prepared_root": "data/NCEMS-data/prepared",
    "generated_root": "data/NCEMS-data/generated", "embedding_root": "data/NCEMS-data/embeddings",
    "results_root": "results/NCEMS", "prompt_root": "prompts/ncems",
}

def load_config(path, project_root=None):
    p = Path(path).expanduser()
    if not p.is_absolute():
        p = find_project_root(project_root) / p
    p = p.resolve()
    try:
        config = json.loads(p.read_text())
    except json.JSONDecodeError:
        import yaml
        config = yaml.safe_load(p.read_text())
    if not isinstance(config, dict):
        raise ValueError("NCEMS config must be a mapping")
    root = find_project_root(project_root or config.get("project_root") or p.parent)
    config.update(project_root=str(root), config_path=str(p))
    for key, boundary in ROOTS.items():
        value = config.get(key, boundary + ("/v2_sequential_reviews" if key == "prompt_root" else ""))
        config[key] = str(resolve_path(root, value, within=root / boundary))
    config["output_root"] = config["generated_root"]
    config["sources_path"] = str(resolve_path(root, config.get("sources_path", "configs/ncems/sources_v1.json")))
    report = validate_config(config)
    if not report["valid"]:
        raise ValueError("Invalid NCEMS config: " + "; ".join(report["errors"]))
    config["config_hash"] = canonical_hash({k:v for k,v in config.items() if k not in ("config_hash", "config_path")})
    return config

def validate_config(config, stage="offline"):
    errors, unresolved = [], []
    if config.get('persona_temporal_policy','no_cutoff')!='no_cutoff':
        errors.append('NCEMS persona_temporal_policy must be no_cutoff')
    for key, allowed in (("models", MODELS), ("proposal_conditions", PROPOSAL_CONDITIONS), ("review_conditions", REVIEW_CONDITIONS), ("enabled_proposal_conditions", PROPOSAL_CONDITIONS), ("enabled_review_conditions", REVIEW_CONDITIONS)):
        values = config.get(key)
        if not isinstance(values, list) or any(not isinstance(v,str) for v in values) or len(values)!=len(allowed) or set(values)!=set(allowed):
            errors.append(f"{key} must contain exactly {list(allowed)}")
    for key, expected in (("schema_version","ncems_run_v1"),("study","NCEMS"),("call_id","ncems_pooled"),("scientific_audit_required",False),("measurement_acceptance_policy","accept_all_returned_v1")):
        if config.get(key) != expected:
            errors.append(f"{key} must be {expected!r}")
    if type(config.get("replicate_count")) is not int or config["replicate_count"] < 1:
        errors.append("replicate_count must be a positive integer")
    expected_routes={"independent_proposals":"provider_batch","persona_proposals":"provider_batch","sequential_proposals":"standard","independent_reviews":"provider_batch","persona_reviews":"provider_batch","focus_diverse_reviews":"standard","measurements":"google_batch"}
    if config.get("execution") != expected_routes:
        errors.append("execution must preserve Batch independent/persona routes and standard sequential proposal/review routes")
    runtime=config.get("runtime",{})
    if runtime.get("max_attempts_per_job") != 1 or runtime.get("automatic_model_fallback") is not False or runtime.get("automatic_standard_fallback") is not False:
        errors.append("Runtime requires one attempt and no automatic fallback")
    from NOVO.proposal_memory import POLICY
    if config.get("proposal_memory_policy") != POLICY:
        errors.append("proposal_memory_policy must be compact_random_predecessors_v2")
    for key in ("per_attempt_timeout_seconds", "budget_policy"):
        if not runtime.get(key): unresolved.append("runtime."+key)
    for model in (*MODELS, "gemini-3.8-flash"):
        readiness=config.get("provider_readiness",{}).get(model,{})
        for key in ("account_access_verified","batch_compatible","context_window_tokens") + (("standard_compatible",) if model in MODELS else ()):
            if not readiness.get(key): unresolved.append(f"provider_readiness.{model}.{key}")
    for encoder in ("biolinkbert","specter2"):
        spec=config.get("encoders",{}).get(encoder,{})
        for key in (("encoder_revision","tokenizer_revision","adapter_revision") if encoder=="specter2" else ("encoder_revision","tokenizer_revision")):
            if not spec.get(key): unresolved.append(f"encoders.{encoder}.{key}")
    if stage in ("live", "confirmation"):
        errors.extend("unresolved:"+x for x in unresolved if not x.startswith("encoders."))
    root=config.get("project_root")
    if root:
        for key,boundary in ROOTS.items():
            try: resolve_path(root,config.get(key,boundary),within=Path(root)/boundary)
            except PathPolicyError as exc: errors.append(str(exc))
    return {"valid":not errors,"ready":not errors and not unresolved,"stage":stage,"errors":errors,"warnings":["unresolved:"+v for v in unresolved],"unresolved_inputs":unresolved}
