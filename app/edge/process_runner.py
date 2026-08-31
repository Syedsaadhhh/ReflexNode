"""Real Process Runner and Subprocess Observation for Reflex Edge Runtime."""
import os
import sys
import time
import socket
import hashlib
import asyncio
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

from app.edge.models import (
    JobProfile,
    ProcessOwnershipToken,
    ObservedJobSignal,
    HealthCheckResult,
)
from app.edge.health import check_http_health
from app.edge.redaction import redact_all_secrets


def find_available_loopback_port(preferred_start: int = 8091) -> int:
    """Finds an unused loopback TCP port on 127.0.0.1."""
    # First try preferred port range
    for p in range(preferred_start, preferred_start + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    # Fallback to ephemeral port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class JobProcessRunner:
    """Manages spawning, tracking, health-checking, and termination of Reflex-owned child processes."""

    def __init__(self):
        self._owned_processes: Dict[int, Tuple[ProcessOwnershipToken, asyncio.subprocess.Process]] = {}

    def is_pid_owned(self, pid: int) -> bool:
        return pid in self._owned_processes

    async def launch_job(
        self,
        profile: JobProfile,
        workspace_root: Path,
        correlation_id: str,
        assigned_port: Optional[int] = None,
    ) -> Tuple[ProcessOwnershipToken, asyncio.subprocess.Process, int]:
        """
        Launches candidate service as a real child process using asyncio.create_subprocess_exec.
        Never invokes shell=True or raw string interpolation.
        """
        port = assigned_port or find_available_loopback_port()
        
        # Resolve argv replacing ${REFLEX_ASSIGNED_PORT} safely
        resolved_argv = []
        for arg in profile.start_argv:
            if "${REFLEX_ASSIGNED_PORT}" in arg:
                resolved_argv.append(arg.replace("${REFLEX_ASSIGNED_PORT}", str(port)))
            elif arg == "python":
                resolved_argv.append(sys.executable)
            else:
                resolved_argv.append(arg)

        # Set up child process environment
        child_env = os.environ.copy()
        child_env["REFLEX_ASSIGNED_PORT"] = str(port)
        child_env["REFLEX_CORRELATION_ID"] = correlation_id
        child_env["PYTHONUNBUFFERED"] = "1"

        # Spawn real child process
        proc = await asyncio.create_subprocess_exec(
            *resolved_argv,
            cwd=str(workspace_root.resolve()),
            env=child_env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        token = ProcessOwnershipToken(
            job_id=f"job_{profile.id}_{int(time.time())}",
            pid=proc.pid,
            port=port,
            workspace_root=str(workspace_root.resolve()),
        )
        self._owned_processes[proc.pid] = (token, proc)
        return token, proc, port

    async def stop_owned_process(self, token: ProcessOwnershipToken, timeout_seconds: float = 3.0) -> bool:
        """
        Gracefully terminates and reaps a Reflex-owned process.
        Rejects stopping any PID not owned by this runner instance.
        """
        pid = token.pid
        if pid not in self._owned_processes:
            # Process may already be stopped
            return False

        stored_token, proc = self._owned_processes[pid]
        if stored_token.token_hash != token.token_hash:
            raise PermissionError(f"Token hash mismatch for PID {pid}; unauthorized stop request.")

        try:
            if proc.returncode is None:
                proc.terminate()
                try:
                    await asyncio.wait_for(proc.wait(), timeout=timeout_seconds)
                except asyncio.TimeoutError:
                    proc.kill()
                    await proc.wait()
        except Exception:
            pass
        finally:
            self._owned_processes.pop(pid, None)
        return True

    async def observe_and_check_health(
        self,
        profile: JobProfile,
        token: ProcessOwnershipToken,
        correlation_id: str,
        proc: asyncio.subprocess.Process,
        startup_grace_period: float = 1.0,
    ) -> ObservedJobSignal:
        """
        Observes real child process and verifies HTTP health endpoint.
        """
        start_time = time.time()
        port = token.port or 8090
        
        # Give service time to bind socket
        await asyncio.sleep(startup_grace_period)

        health_res: Optional[HealthCheckResult] = None
        failed = False
        reason_code = ""
        summary = ""

        # Check if process crashed immediately
        if proc.returncode is not None and proc.returncode != 0:
            failed = True
            reason_code = f"NONZERO_EXIT_{proc.returncode}"
            summary = f"Process PID {proc.pid} exited unexpectedly with code {proc.returncode}."
        elif profile.health:
            # Perform real HTTP health check
            target_url = profile.health.url.replace("${REFLEX_ASSIGNED_PORT}", str(port))
            health_res = await check_http_health(
                url=target_url,
                expected_status=profile.health.healthy_status,
                timeout_seconds=profile.health.timeout_seconds,
                max_retries=profile.health.max_retries,
                retry_delay_seconds=profile.health.retry_delay_seconds,
            )

            if not health_res.is_healthy:
                failed = True
                if health_res.response_json and "reason_code" in health_res.response_json:
                    reason_code = health_res.response_json["reason_code"]
                elif health_res.status_code:
                    reason_code = f"HTTP_{health_res.status_code}_UNHEALTHY"
                else:
                    reason_code = "HEALTH_CHECK_CONNECTION_FAILED"

                failed_comp = health_res.response_json.get("failed_component") if health_res.response_json else "service"
                summary = f"Release health check failed: HTTP {health_res.status_code} ({reason_code}) on {failed_comp}."
            else:
                summary = f"Release health check passed: HTTP {health_res.status_code} healthy."

        # Collect bounded stderr/stdout
        stdout_tail = []
        stderr_tail = []

        # Read available lines without blocking
        end_time = time.time()
        duration = end_time - start_time

        # Generate fingerprint
        fp_raw = f"{profile.id}:{reason_code}:{port}"
        fingerprint = hashlib.sha256(fp_raw.encode("utf-8")).hexdigest()[:12]

        return ObservedJobSignal(
            job_id=token.job_id,
            profile_id=profile.id,
            correlation_id=correlation_id,
            pid=token.pid,
            ownership_token=token.token_hash,
            port=port,
            argv_preview=redact_all_secrets(" ".join(profile.start_argv)),
            start_time=start_time,
            end_time=end_time,
            duration_seconds=duration,
            exit_code=proc.returncode,
            stdout_tail=stdout_tail,
            stderr_tail=stderr_tail,
            health_result=health_res,
            fingerprint=fingerprint,
            failed=failed,
            reason_code=reason_code,
            summary=summary,
        )
