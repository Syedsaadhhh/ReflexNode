"""Release process adapter: executes release commands as real child processes."""
import sys
import os
import asyncio
import time
from pathlib import Path
from typing import Dict, Any, List, Optional
from app.detection.models import ObservedSignal
from app.config import BASE_DIR

SCRIPT_PATH = BASE_DIR / "scripts" / "demo_release_job.py"


class ReleaseProcessAdapter:
    """Spawns and monitors real release jobs as controlled child processes."""

    def __init__(self, script_path: Path = SCRIPT_PATH):
        self.script_path = script_path

    async def execute_release_rehearsal(
        self,
        mode: str = "fail",
        release_id: str = "rev_v1.0.0",
        correlation_id: Optional[str] = None,
    ) -> ObservedSignal:
        """
        Executes demo_release_job.py in a child process, capturing bounded output and exit code.
        """
        start_time = time.time()
        cmd = [sys.executable, str(self.script_path), f"--mode={mode}", f"--release-id={release_id}"]

        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        pid = proc.pid
        stdout_bytes, stderr_bytes = await proc.communicate()
        end_time = time.time()
        exit_code = proc.returncode

        stdout_lines = [line.strip() for line in stdout_bytes.decode("utf-8", errors="replace").splitlines() if line.strip()]
        stderr_lines = [line.strip() for line in stderr_bytes.decode("utf-8", errors="replace").splitlines() if line.strip()]

        signal_payload = {
            "pid": pid,
            "cmd": cmd,
            "mode": mode,
            "release_id": release_id,
            "exit_code": exit_code,
            "duration_sec": round(end_time - start_time, 3),
            "stdout_tail": stdout_lines[-10:],
            "stderr_tail": stderr_lines[-10:],
            "failed": bool(exit_code != 0),
        }

        signal = ObservedSignal(
            source="release_process",
            source_instance=f"PID_{pid}",
            observed_at=end_time,
            kind="PROCESS_EXIT",
            payload=signal_payload,
            correlation_id=correlation_id or f"corr_{int(start_time*1000)}",
        )

        return signal
