"""Domain models for Back-Runner Signal Bridge and Detections."""
from __future__ import annotations
from enum import Enum
from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field
import time
import uuid


class BackRunnerStatus(str, Enum):
    STOPPED = "STOPPED"
    MONITORING = "MONITORING"
    DETECTED = "DETECTED"
    RECOVERING = "RECOVERING"
    PAUSED = "PAUSED"
    DEGRADED = "DEGRADED"


class ObservedSignal(BaseModel):
    id: str = Field(default_factory=lambda: f"sig_{uuid.uuid4().hex[:8]}")
    source: str = "release_process"
    source_instance: str = ""  # PID or command name
    observed_at: float = Field(default_factory=time.time)
    kind: str = "PROCESS_EXIT"  # e.g., "PROCESS_EXIT", "HEALTH_CHECK"
    payload: Dict[str, Any] = Field(default_factory=dict)
    correlation_id: str = Field(default_factory=lambda: f"corr_{uuid.uuid4().hex[:8]}")


class Detection(BaseModel):
    id: str = Field(default_factory=lambda: f"det_{uuid.uuid4().hex[:8]}")
    signal_id: str
    detector_id: str = "deployment_failure_detector"
    fingerprint: str
    severity: str = "CRITICAL"  # "INFO", "WARNING", "CRITICAL"
    confidence: float = 0.95
    actionable: bool = True
    summary: str = ""
    evidence: Dict[str, Any] = Field(default_factory=dict)
    created_at: float = Field(default_factory=time.time)
