"""Deterministic workspace and process actions for Reflex Edge Runtime."""
import os
import json
import time
import hashlib
import asyncio
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from app.edge.models import (
    JobProfile,
    ProcessOwnershipToken,
    RecoveryReceipt,
    HealthCheckResult,
)
from app.edge.config import validate_workspace_path
from app.edge.process_runner import JobProcessRunner
from app.edge.health import check_http_health


def compute_file_sha256(file_path: Path) -> str:
    """Computes SHA-256 hex digest of file contents."""
    if not file_path.exists():
        return "none"
    return hashlib.sha256(file_path.read_bytes()).hexdigest()


class SafeEdgeActionExecutor:
    """Executes pre-authorized, workspace-bounded recovery actions."""

    def __init__(self, workspace_root: Path):
        self.workspace_root = workspace_root.resolve()

    def read_manifest(self, manifest_name: str) -> dict:
        target = validate_workspace_path(self.workspace_root, manifest_name)
        if not target.exists():
            return {}
        with open(target, "r", encoding="utf-8") as f:
            return json.load(f)

    def apply_manifest_recovery(
        self,
        mutable_manifest_name: str,
        last_good_manifest_name: str,
        expected_before_hash: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Atomically applies manifest rollback/de-scoping within the registered workspace.
        """
        mutable_path = validate_workspace_path(self.workspace_root, mutable_manifest_name)
        last_good_path = validate_workspace_path(self.workspace_root, last_good_manifest_name)

        if not last_good_path.exists():
            raise FileNotFoundError(f"Last good manifest not found: {last_good_path}")

        before_hash = compute_file_sha256(mutable_path)
        if expected_before_hash and before_hash != expected_before_hash:
            raise ValueError(f"State conflict: Manifest before hash {before_hash} != expected {expected_before_hash}")

        # Read last good content
        last_good_bytes = last_good_path.read_bytes()
        last_good_data = json.loads(last_good_bytes.decode("utf-8"))

        # Atomic write via temporary file in same workspace directory
        temp_file = mutable_path.parent / f".tmp_{mutable_path.name}_{int(time.time()*1000)}"
        temp_file.write_bytes(last_good_bytes)
        temp_file.replace(mutable_path)

        after_hash = compute_file_sha256(mutable_path)
        return {
            "mutable_manifest": mutable_manifest_name,
            "before_hash": before_hash,
            "after_hash": after_hash,
            "restored_revision": last_good_data.get("revision", "rev_v0.9.9"),
            "active_features": last_good_data.get("optional_features", []),
        }

    async def restart_owned_service(
        self,
        runner: JobProcessRunner,
        profile: JobProfile,
        current_token: ProcessOwnershipToken,
        correlation_id: str,
    ) -> Tuple[ProcessOwnershipToken, int]:
        """
        Stops the existing Reflex-owned process and restarts it on the same loopback port.
        """
        port = current_token.port or 8090
        
        # Stop old child process
        await runner.stop_owned_process(current_token)

        # Launch fresh child process with recovered manifest
        new_token, proc, new_port = await runner.launch_job(
            profile=profile,
            workspace_root=self.workspace_root,
            correlation_id=correlation_id,
            assigned_port=port,
        )

        # Wait for service startup
        await asyncio.sleep(1.0)
        return new_token, new_port

    def build_recovery_receipt(
        self,
        mission_id: str,
        job_id: str,
        profile_id: str,
        assigned_port: int,
        initial_pid: int,
        final_pid: int,
        initial_health_status: int,
        final_health_status: int,
        initial_revision: str,
        final_revision: str,
        manifest_before_hash: str,
        manifest_after_hash: str,
        actions_executed: List[str],
        smoke_check_passed: bool,
    ) -> RecoveryReceipt:
        return RecoveryReceipt(
            mission_id=mission_id,
            job_id=job_id,
            profile_id=profile_id,
            assigned_port=assigned_port,
            initial_pid=initial_pid,
            final_pid=final_pid,
            initial_health_status=initial_health_status,
            final_health_status=final_health_status,
            initial_revision=initial_revision,
            final_revision=final_revision,
            manifest_before_hash=manifest_before_hash,
            manifest_after_hash=manifest_after_hash,
            actions_executed=actions_executed,
            smoke_check_passed=smoke_check_passed,
            status="PASSED" if (smoke_check_passed and final_health_status == 200) else "FAILED",
        )
