"""Config loading with exact study identifiers and stage-specific readiness."""
from __future__ import annotations
import json
from pathlib import Path
from .paths import find_project_root, resolve_path, PathPolicyError
from .provenance import canonical_hash
from .novo_contracts import MODEL_PANELS, PROPOSAL_CONDITIONS, REVIEW_CONDITIONS

DEFAULT_PATHS = {
    "source_root": "data/NOVO-data/included-research_projects_investigator",
    "prepared_root": "data/NOVO-data/prepared", "output_root": "data/NOVO-data/generated",
    "results_root": "results-NOVO", "prompt_root": "prompts/novo/v1",
}


def load_config(path, project_root=None):
    path = Path(path).expanduser().resolve()
    raw = path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        try:
            import yaml
        except ImportError as exc:
            raise ValueError("YAML config requires PyYAML; JSON-formatted YAML works without it") from exc
        data = yaml.safe_load(raw)
    if not isinstance(data, dict):
        raise ValueError("Configuration must be an object")
    root = find_project_root(project_root or data.get("project_root") or path.parent)
    result = dict(data)
    result["project_root"] = str(root)
    result["config_path"] = str(path)
    for name, default in DEFAULT_PATHS.items():
        result[name] = str(resolve_path(root, result.get(name) or default))
    report = validate_config(result)
    if report["errors"]:
        raise ValueError("Invalid NOVO configuration: " + "; ".join(report["errors"]))
    result["config_hash"] = canonical_hash({k: v for k, v in result.items() if k not in ("config_path", "config_hash")})
    return result


def validate_config(config, stage="offline"):
    errors, warnings = [], []
    models = config.get('models')
    if (not isinstance(models,list) or any(not isinstance(m,str) for m in models)
            or len(set(models)) != len(models)
            or not any(set(models)==set(panel) for panel in MODEL_PANELS)):
        errors.append(f'models must be exactly one approved panel: {MODEL_PANELS}')
    if config.get('proposal_memory_policy'):
        from .proposal_memory import POLICY, supported
        if not supported(config['proposal_memory_policy']): errors.append('Unsupported proposal memory policy')
        prompt_path=Path(config.get('prompt_root',''))
        version='v9' if config['proposal_memory_policy']==POLICY else 'v8'
        compatible_names={version, version+'_cost_cleanup'}
        if version=='v9':compatible_names.update({'v9_study_format','v10_measurement_parts'})
        if prompt_path.name not in compatible_names or prompt_path.parent.name!='novo': errors.append(f'Compact memory requires frozen {version} prompts or its cost-cleanup bundle')
    for key, allowed in (("proposal_conditions", PROPOSAL_CONDITIONS), ("review_conditions", REVIEW_CONDITIONS)):
        values = config.get(key)
        if not isinstance(values, list) or any(not isinstance(value, str) for value in values) or len(set(values)) != len(values) or set(values) != set(allowed):
            errors.append(f"{key} must contain exactly {list(allowed)}; use dispatch filters for pilot subsets")
    if config.get("schema_version") != "novo_run_v1": errors.append("schema_version must be novo_run_v1")
    if config.get("study", "NOVO") != "NOVO": errors.append("study must be NOVO")
    if config.get("phase") not in ("development", "confirmation"): errors.append("phase must be development or confirmation")
    for key,allowed in (('enabled_proposal_conditions',PROPOSAL_CONDITIONS),('enabled_review_conditions',REVIEW_CONDITIONS)):
        if key in config:
            values=config[key]
            if not isinstance(values,list) or any(not isinstance(v,str) or v not in allowed for v in values) or len(set(values))!=len(values):
                errors.append(f'Invalid pilot condition selection: {key}')
            elif config.get('phase')!='development' and set(values)!=set(allowed):
                approved={'enabled_proposal_conditions':{'G-independent','G-sequential-different'},
                          'enabled_review_conditions':{'R-independent','R-focus-diverse'}}
                if not (config.get('study_design') in ('gemini_cap20_compact_v1','gemini_native_random_memory20_v2')
                        and models==['gemini-4-carbon'] and set(values)==approved[key]
                        and config.get('proposal_memory_policy')):
                    errors.append('Partial condition selection requires an approved Gemini design or development phase')
    root = config.get("project_root")
    if root:
        for key, boundary in (("prepared_root", "data/NOVO-data/prepared"), ("output_root", "data/NOVO-data/generated"), ("results_root", "results-NOVO")):
            try:
                resolve_path(root, config.get(key) or DEFAULT_PATHS[key], within=resolve_path(root, boundary))
            except PathPolicyError as exc:
                errors.append(str(exc))
    if config.get("replicate_count") is not None and (type(config["replicate_count"]) is not int or config["replicate_count"] < 1):
        errors.append("replicate_count must be a positive integer or unresolved null")
    if not isinstance(config.get("analysis", {}),dict):
        errors.append("analysis must be a mapping")
    elif config.get("analysis", {}).get("primary_representation", "verified_neutral") not in ('verified_neutral','scientific_abstract_v1'):
        errors.append("primary representation must be verified_neutral or scientific_abstract_v1")
    required = ["analysis_version", "eligibility_policy", "call_packet_manifest", "call_split_manifest", "replicate_count"]
    for field in required:
        if config.get(field) is None:
            warnings.append(f"unresolved:{field}")
    if stage in ("live", "confirmation"):
        for field in ["run_id", "replicate_count", "source_manifest", "eligibility_policy", "call_packet_manifest"]:
            if not config.get(field): errors.append(f"{stage} requires {field}")
        settings = config.get("provider_settings", {})
        for model in config.get('models',[]):
            if model not in settings: errors.append(f"missing checked provider_settings for {model}")
        runtime = config.get("runtime", {})
        for field in ("max_attempts_per_job", "per_attempt_timeout_seconds", "budget_policy"):
            if not runtime.get(field): errors.append(f"live runtime requires {field}")
    if stage == "confirmation":
        for field in required:
            if config.get(field) is None: errors.append(f"confirmation requires {field}")
    return {"valid": not errors, "stage": stage, "errors": errors, "warnings": warnings}
