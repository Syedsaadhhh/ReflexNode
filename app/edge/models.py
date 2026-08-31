"""Edge Runtime Domain Models for Reflex Node."""
import time
import uuid
from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class ProfileType(str, Enum):
    LOCAL_SERVICE_RELEASE = "local_service_release"
    BATCH_JOB = "batch_job"


class TriggerConfig(BaseModel):
    nonzero_exit: bool = True
    unhealthy_http: bool = True
    timeout: bool = True


class HealthConfig(BaseModel):
    url: str
    timeout_seconds: float = 10.0
    healthy_status: int = 200
    max_retries: int = 4
    retry_delay_seconds: float = 0.5


class RecoveryConfig(BaseModel):
    last_good_manifest: str
    mutable_manifest: str
    max_attempts: int = 2


class PermissionConfig(BaseModel):
    automatic: List[str] = Field(default_factory=list)
    approval_required: List[str] = Field(default_factory=list)


class JobProfile(BaseModel):
    id: str
    type: ProfileType = ProfileType.LOCAL_SERVICE_RELEASE
    description: str = ""
    start_argv: List[str]
    health: Optional[HealthConfig] = None
    triggers: TriggerConfig = Field(default_factory=TriggerConfig)
    recovery: Optional[RecoveryConfig] = None
    permissions: PermissionConfig = Field(default_factory=PermissionConfig)
    enabled: bool = True


class WorkspaceConfig(BaseModel):
    version: int = 1
    workspace_id: str
    root: str
    profiles: Dict[str, JobProfile] = Field(default_factory=dict)


class ProcessOwnershipToken(BaseModel):
    job_id: str
    pid: int
    port: Optional[int] = None
    workspace_root: str
    created_at: float = Field(default_factory=time.time)
    token_hash: str = Field(default_factory=lambda: f"tok_{uuid.uuid4().hex[:12]}")


class HealthCheckResult(BaseModel):
    url: str
    status_code: Optional[int] = None
    is_healthy: bool = False
    latency_ms: float = 0.0
    response_json: Optional[Dict[str, Any]] = None
    raw_text: str = ""
    error: Optional[str] = None
    timestamp: float = Field(default_factory=time.time)


class ObservedJobSignal(BaseModel):
    signal_id: str = Field(default_factory=lambda: f"sig_{uuid.uuid4().hex[:8]}")
    job_id: str
    profile_id: str
    correlation_id: str
    pid: Optional[int] = None
    ownership_token: Optional[str] = None
    port: Optional[int] = None
    argv_preview: str = ""
    start_time: float
    end_time: float
    duration_seconds: float
    exit_code: Optional[int] = None
    stdout_tail: List[str] = Field(default_factory=list)
    stderr_tail: List[str] = Field(default_factory=list)
    health_result: Optional[HealthCheckResult] = None
    fingerprint: str = ""
    failed: bool = False
    reason_code: str = ""
    summary: str = ""


class RecoveryReceipt(BaseModel):
    receipt_id: str = Field(default_factory=lambda: f"rec_edge_{uuid.uuid4().hex[:12]}")
    mission_id: str
    job_id: str
    profile_id: str
    assigned_port: int
    initial_pid: int
    final_pid: int
    initial_health_status: int
    final_health_status: int
    initial_revision: str
    final_revision: str
    manifest_before_hash: str
    manifest_after_hash: str
    actions_executed: List[str] = Field(default_factory=list)
    smoke_check_passed: bool = True
    status: str = "PASSED"
    timestamp: float = Field(default_factory=time.time)


class NotificationPayload(BaseModel):
    state: str  # "detected", "reauctioning", "recovered", "failed"
    title: str
    subtitle: str
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    action_url: Optional[str] = None
    timestamp: float = Field(default_factory=time.time)


class EdgeStatus(BaseModel):
    daemon_active: bool = False
    daemon_pid: Optional[int] = None
    uptime_seconds: float = 0.0
    api_url: str = "http://127.0.0.1:8000"
    registered_profiles_count: int = 0
    enabled_profiles: List[str] = Field(default_factory=list)
    active_owned_jobs_count: int = 0
    active_owned_pids: List[int] = Field(default_factory=list)
    last_mission_id: Optional[str] = None
    last_mission_status: Optional[str] = None
