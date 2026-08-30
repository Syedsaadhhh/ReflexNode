"""Deployment failure detector: converts raw process signals into actionable detections."""
import json
import hashlib
from typing import Optional, Dict, Any
from app.detection.models import ObservedSignal, Detection


class DeploymentFailureDetector:
    """Detects and structures deployment failure events from observed process signals."""

    def __init__(self, detector_id: str = "deployment_failure_detector"):
        self.detector_id = detector_id

    def evaluate_signal(self, signal: ObservedSignal) -> Optional[Detection]:
        """
        Analyzes an observed process signal. Returns a Detection if a regression/failure is confirmed.
        """
        payload = signal.payload or {}
        exit_code = payload.get("exit_code", 0)
        failed = payload.get("failed", False) or exit_code != 0

        if not failed:
            return None

        release_id = payload.get("release_id", "unknown_release")
        stderr_tail = payload.get("stderr_tail", [])
        
        # Extract structured error information from stderr if present
        error_type = "DEPLOYMENT_REGRESSION"
        error_msg = f"Release process failed with non-zero exit code {exit_code}"
        failed_component = None

        for line in stderr_tail:
            if "[RELEASE_JOB_FATAL]" in line:
                try:
                    json_str = line.split("[RELEASE_JOB_FATAL]", 1)[1].strip()
                    parsed_err = json.loads(json_str)
                    error_type = parsed_err.get("error_type", error_type)
                    error_msg = parsed_err.get("error_message", error_msg)
                    failed_component = parsed_err.get("failed_component")
                except Exception:
                    pass

        # Generate deterministic fingerprint for deduplication
        fingerprint_raw = f"{release_id}:{error_type}:{exit_code}:{failed_component or 'all'}"
        fingerprint = hashlib.sha256(fingerprint_raw.encode()).hexdigest()[:12]

        summary = f"Deployment regression detected in {release_id}: {error_msg}"

        detection = Detection(
            signal_id=signal.id,
            detector_id=self.detector_id,
            fingerprint=fingerprint,
            severity="CRITICAL",
            confidence=0.98,
            actionable=True,
            summary=summary,
            evidence={
                "pid": payload.get("pid"),
                "release_id": release_id,
                "exit_code": exit_code,
                "error_type": error_type,
                "failed_component": failed_component,
                "stderr_tail": stderr_tail,
                "correlation_id": signal.correlation_id,
            },
            created_at=signal.observed_at,
        )

        return detection
