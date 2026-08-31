"""Configuration loading and security boundary validation for Reflex Edge Runtime."""
import os
import yaml
from pathlib import Path
from typing import Dict, Any, List, Optional
from app.edge.models import (
    WorkspaceConfig,
    JobProfile,
    ProfileType,
    TriggerConfig,
    HealthConfig,
    RecoveryConfig,
    PermissionConfig,
)
from app.edge.redaction import SECRET_PATTERNS

ALLOWED_AUTOMATIC_ACTIONS = {
    "inspect_bounded_process_output",
    "read_release_manifest",
    "run_health_check",
    "restore_allowlisted_manifest",
    "restart_owned_process",
    "write_recovery_receipt",
}


class ConfigValidationError(ValueError):
    """Raised when reflex.yaml fails security or structure validation."""
    pass


def validate_workspace_path(workspace_root: Path, target_path_str: str, allow_root_itself: bool = False) -> Path:
    """
    Validates that target_path_str strictly resolves inside workspace_root.
    Rejects path traversal, symlink escapes, and parent directory references ('..').
    """
    root_resolved = workspace_root.resolve()
    target_resolved = (root_resolved / target_path_str).resolve()

    if not allow_root_itself and target_resolved == root_resolved:
        raise ConfigValidationError(f"Target path '{target_path_str}' must be a file inside workspace, not workspace root itself.")

    try:
        target_resolved.relative_to(root_resolved)
    except ValueError:
        raise ConfigValidationError(f"Path traversal rejected: '{target_path_str}' resolves outside workspace '{root_resolved}'.")

    return target_resolved


def load_reflex_config(config_path: Path | str, base_dir: Optional[Path] = None) -> WorkspaceConfig:
    """
    Loads, parses, and securely validates reflex.yaml.
    """
    cfg_file = Path(config_path).resolve()
    if not cfg_file.exists():
        raise FileNotFoundError(f"Reflex configuration file not found at: {cfg_file}")

    raw_text = cfg_file.read_text(encoding="utf-8")
    
    # 1. Reject secrets in config text
    for pattern, label in SECRET_PATTERNS:
        if pattern.search(raw_text):
            raise ConfigValidationError(f"Security violation: {label} detected in configuration file '{cfg_file.name}'.")

    try:
        data = yaml.safe_load(raw_text)
    except Exception as e:
        raise ConfigValidationError(f"Invalid YAML syntax in '{cfg_file.name}': {e}")

    if not isinstance(data, dict):
        raise ConfigValidationError(f"Configuration file '{cfg_file.name}' must be a YAML mapping.")

    # 2. Validate workspace root
    ws_data = data.get("workspace", {})
    ws_id = ws_data.get("id")
    if not ws_id or not isinstance(ws_id, str):
        raise ConfigValidationError("workspace.id is required and must be a non-empty string.")

    raw_root = ws_data.get("root")
    if not raw_root or not isinstance(raw_root, str):
        raise ConfigValidationError("workspace.root is required and must be a non-empty string.")

    project_base = base_dir or cfg_file.parent
    workspace_root = (project_base / raw_root).resolve()
    if not workspace_root.exists() or not workspace_root.is_dir():
        raise ConfigValidationError(f"workspace.root '{raw_root}' resolved to non-existent directory '{workspace_root}'.")

    # 3. Validate profiles
    profiles_data = data.get("profiles", {})
    if not isinstance(profiles_data, dict) or not profiles_data:
        raise ConfigValidationError("profiles must contain at least one registered job profile.")

    parsed_profiles: Dict[str, JobProfile] = {}

    for pid, pdata in profiles_data.items():
        if not isinstance(pdata, dict):
            raise ConfigValidationError(f"Profile '{pid}' must be a mapping.")

        ptype_str = pdata.get("type", "local_service_release")
        try:
            ptype = ProfileType(ptype_str)
        except ValueError:
            raise ConfigValidationError(f"Profile '{pid}' has unrecognized type '{ptype_str}'.")

        # Validate start_argv
        argv = pdata.get("start_argv")
        if not isinstance(argv, list) or len(argv) == 0:
            raise ConfigValidationError(f"Profile '{pid}' start_argv must be a non-empty list of command arguments.")
        if any(not isinstance(a, str) or not a.strip() for a in argv):
            raise ConfigValidationError(f"Profile '{pid}' start_argv contains empty or non-string arguments.")

        # Validate argv referenced files reside inside workspace_root
        for idx, arg in enumerate(argv):
            if arg.endswith((".py", ".json", ".yaml", ".yml", ".toml", ".sh")):
                # Check if it's a file relative to workspace
                candidate = workspace_root / arg
                if candidate.exists() and candidate.is_file():
                    validate_workspace_path(workspace_root, arg)

        # Validate health config
        health_cfg = None
        if "health" in pdata and pdata["health"]:
            hdata = pdata["health"]
            hurl = hdata.get("url", "")
            if not hurl or ("127.0.0.1" not in hurl and "localhost" not in hurl):
                raise ConfigValidationError(f"Profile '{pid}' health.url must target a loopback address (127.0.0.1).")
            health_cfg = HealthConfig(
                url=hurl,
                timeout_seconds=float(hdata.get("timeout_seconds", 10.0)),
                healthy_status=int(hdata.get("healthy_status", 200)),
                max_retries=int(hdata.get("max_retries", 4)),
                retry_delay_seconds=float(hdata.get("retry_delay_seconds", 0.5)),
            )

        # Validate recovery config
        recovery_cfg = None
        if "recovery" in pdata and pdata["recovery"]:
            rdata = pdata["recovery"]
            last_good = rdata.get("last_good_manifest")
            mutable = rdata.get("mutable_manifest")
            if not last_good or not mutable:
                raise ConfigValidationError(f"Profile '{pid}' recovery must specify last_good_manifest and mutable_manifest.")
            
            validate_workspace_path(workspace_root, last_good)
            validate_workspace_path(workspace_root, mutable)

            recovery_cfg = RecoveryConfig(
                last_good_manifest=last_good,
                mutable_manifest=mutable,
                max_attempts=int(rdata.get("max_attempts", 2)),
            )

        # Validate permissions
        perm_data = pdata.get("permissions", {})
        auto_perms = perm_data.get("automatic", [])
        for perm in auto_perms:
            if perm not in ALLOWED_AUTOMATIC_ACTIONS:
                raise ConfigValidationError(f"Profile '{pid}' requests unauthorized automatic permission '{perm}'.")

        perm_cfg = PermissionConfig(
            automatic=auto_perms,
            approval_required=perm_data.get("approval_required", []),
        )

        parsed_profiles[pid] = JobProfile(
            id=pid,
            type=ptype,
            description=pdata.get("description", ""),
            start_argv=argv,
            health=health_cfg,
            triggers=TriggerConfig(**pdata.get("triggers", {})),
            recovery=recovery_cfg,
            permissions=perm_cfg,
            enabled=pdata.get("enabled", True),
        )

    return WorkspaceConfig(
        version=int(data.get("version", 1)),
        workspace_id=ws_id,
        root=str(workspace_root),
        profiles=parsed_profiles,
    )
