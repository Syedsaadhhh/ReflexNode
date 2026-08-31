"""Domain models for Fallback Assembly."""
from __future__ import annotations
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
import time
import uuid


class MissionStatus(str, Enum):
    GREEN = "GREEN"
    THREATENED = "THREATENED"
    AUCTIONING = "AUCTIONING"
    EXECUTING = "EXECUTING"
    VERIFYING = "VERIFYING"
    STALE = "STALE"
    REAUCTIONING = "REAUCTIONING"
    FAILED = "FAILED"


class AwardStatus(str, Enum):
    PROPOSED = "PROPOSED"
    COMMITTED = "COMMITTED"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    STALE = "STALE"
    DECOMMITTED = "DECOMMITTED"
    FAILED = "FAILED"


class BidStatus(str, Enum):
    SUBMITTED = "SUBMITTED"
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    DECLINED = "DECLINED"


class ActionStatus(str, Enum):
    PENDING = "PENDING"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class AgentCard(BaseModel):
    id: str
    name: str
    capabilities: List[str] = Field(default_factory=list)
    tool_scopes: List[str] = Field(default_factory=list)
    available: bool = True
    capacity: int = 1
    risk: float = 0.1
    estimated_minutes: float = 5.0
    description: str = ""


class WorkPackage(BaseModel):
    id: str = Field(default_factory=lambda: f"wp_{uuid.uuid4().hex[:8]}")
    mission_id: str
    trigger_event_id: str
    required_capabilities: List[str] = Field(default_factory=list)
    deadline: float  # epoch seconds or relative minutes
    allowed_actions: List[str] = Field(default_factory=list)
    world_version: int = 1


class Bid(BaseModel):
    id: str = Field(default_factory=lambda: f"bid_{uuid.uuid4().hex[:8]}")
    work_package_id: str
    agent_id: str
    offered_capabilities: List[str] = Field(default_factory=list)
    duration_minutes: float = 5.0
    cost: float = 1.0
    risk: float = 0.1
    rationale: str = ""
    source: str = "deterministic_test"  # "gemini", "deterministic_test", "fallback_after_error"
    model_id: str = ""
    world_version: int = 1
    status: BidStatus = BidStatus.SUBMITTED


class Award(BaseModel):
    id: str = Field(default_factory=lambda: f"award_{uuid.uuid4().hex[:8]}")
    work_package_id: str
    selected_agent_ids: List[str] = Field(default_factory=list)
    objective_value: float = 0.0
    covered_capabilities: List[str] = Field(default_factory=list)
    constraint_evidence: Dict[str, Any] = Field(default_factory=dict)
    world_version: int = 1
    status: AwardStatus = AwardStatus.PROPOSED


class Action(BaseModel):
    id: str = Field(default_factory=lambda: f"act_{uuid.uuid4().hex[:8]}")
    award_id: str
    actor_agent_id: str
    tool: str
    args_hash: str
    idempotency_key: str
    status: ActionStatus = ActionStatus.PENDING
    before: Dict[str, Any] = Field(default_factory=dict)
    after: Dict[str, Any] = Field(default_factory=dict)
    receipt: Dict[str, Any] = Field(default_factory=dict)


class Event(BaseModel):
    id: str = Field(default_factory=lambda: f"evt_{uuid.uuid4().hex[:8]}")
    type: str
    mission_id: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    created_at: float = Field(default_factory=time.time)
    trace_id: str = Field(default_factory=lambda: f"trc_{uuid.uuid4().hex[:8]}")


class Checkpoint(BaseModel):
    mission_id: str
    last_event_id: str = ""
    pending_action_ids: List[str] = Field(default_factory=list)
    completed_idempotency_keys: List[str] = Field(default_factory=list)
    updated_at: float = Field(default_factory=time.time)


class Mission(BaseModel):
    id: str
    deadline: float  # epoch seconds
    status: MissionStatus = MissionStatus.GREEN
    world_version: int = 1
    required_predicates: List[str] = Field(default_factory=lambda: ["smoke_check_passed", "critical_api_operational"])
    optional_features: List[str] = Field(default_factory=lambda: ["advanced_analytics_v2"])
    current_revision: str = "rev_v1.0.0_broken"
    last_good_revision: str = "rev_v0.9.9"
