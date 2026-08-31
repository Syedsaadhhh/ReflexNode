"""Approval policies and tracking for Reflex Edge Runtime."""
import time
import uuid
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class ApprovalRequest(BaseModel):
    id: str = Field(default_factory=lambda: f"appr_{uuid.uuid4().hex[:8]}")
    mission_id: str
    action_type: str
    target_path: Optional[str] = None
    rationale: str = ""
    status: str = "PENDING"  # PENDING, APPROVED, REJECTED
    created_at: float = Field(default_factory=time.time)
    resolved_at: Optional[float] = None
    resolved_by: Optional[str] = None


class ApprovalManager:
    """Tracks pending and resolved approval requests."""

    def __init__(self):
        self._requests: Dict[str, ApprovalRequest] = {}

    def request_approval(self, mission_id: str, action_type: str, target_path: Optional[str] = None, rationale: str = "") -> ApprovalRequest:
        req = ApprovalRequest(
            mission_id=mission_id,
            action_type=action_type,
            target_path=target_path,
            rationale=rationale,
        )
        self._requests[req.id] = req
        return req

    def resolve(self, request_id: str, approved: bool, actor: str = "operator") -> Optional[ApprovalRequest]:
        req = self._requests.get(request_id)
        if not req:
            return None
        req.status = "APPROVED" if approved else "REJECTED"
        req.resolved_at = time.time()
        req.resolved_by = actor
        return req

    def get_pending(self, mission_id: Optional[str] = None) -> List[ApprovalRequest]:
        return [
            r for r in self._requests.values()
            if r.status == "PENDING" and (mission_id is None or r.mission_id == mission_id)
        ]
