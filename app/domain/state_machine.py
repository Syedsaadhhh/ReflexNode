"""State machine validators and transition logic for Mission and Award."""
from typing import Set, Tuple, Optional, Dict, Any
from app.domain.models import Mission, MissionStatus, Award, AwardStatus, Event
import time
import uuid


class InvalidStateTransitionError(ValueError):
    """Raised when an invalid state transition is attempted."""
    pass


class StaleWorldVersionError(ValueError):
    """Raised when an operation targets a stale world version."""
    pass


# Valid (from_status, to_status) transitions for Mission
VALID_MISSION_TRANSITIONS: Set[Tuple[MissionStatus, MissionStatus]] = {
    (MissionStatus.GREEN, MissionStatus.THREATENED),
    (MissionStatus.THREATENED, MissionStatus.AUCTIONING),
    (MissionStatus.AUCTIONING, MissionStatus.EXECUTING),
    (MissionStatus.AUCTIONING, MissionStatus.FAILED),
    (MissionStatus.EXECUTING, MissionStatus.VERIFYING),
    (MissionStatus.VERIFYING, MissionStatus.GREEN),
    # Failure & Re-auction branches
    (MissionStatus.EXECUTING, MissionStatus.STALE),
    (MissionStatus.EXECUTING, MissionStatus.FAILED),
    (MissionStatus.VERIFYING, MissionStatus.FAILED),
    (MissionStatus.STALE, MissionStatus.REAUCTIONING),
    (MissionStatus.FAILED, MissionStatus.REAUCTIONING),
    (MissionStatus.REAUCTIONING, MissionStatus.AUCTIONING),
    (MissionStatus.REAUCTIONING, MissionStatus.EXECUTING),
    (MissionStatus.REAUCTIONING, MissionStatus.FAILED),
}

# Valid (from_status, to_status) transitions for Award
VALID_AWARD_TRANSITIONS: Set[Tuple[AwardStatus, AwardStatus]] = {
    (AwardStatus.PROPOSED, AwardStatus.COMMITTED),
    (AwardStatus.PROPOSED, AwardStatus.FAILED),
    (AwardStatus.PROPOSED, AwardStatus.STALE),
    (AwardStatus.COMMITTED, AwardStatus.EXECUTING),
    (AwardStatus.EXECUTING, AwardStatus.COMPLETED),
    # Invalidation / Decommitment branches
    (AwardStatus.COMMITTED, AwardStatus.STALE),
    (AwardStatus.EXECUTING, AwardStatus.STALE),
    (AwardStatus.COMMITTED, AwardStatus.DECOMMITTED),
    (AwardStatus.EXECUTING, AwardStatus.DECOMMITTED),
    (AwardStatus.COMMITTED, AwardStatus.FAILED),
    (AwardStatus.EXECUTING, AwardStatus.FAILED),
}


def transition_mission(
    mission: Mission,
    new_status: MissionStatus,
    trace_id: str,
    reason: str = "",
    payload: Optional[Dict[str, Any]] = None,
) -> Tuple[Mission, Event]:
    """
    Validates and performs a state transition on a Mission.
    Increments the world version and returns the updated Mission and corresponding Event.
    Fails closed if the transition is not allowed.
    """
    if (mission.status, new_status) not in VALID_MISSION_TRANSITIONS:
        raise InvalidStateTransitionError(
            f"Invalid Mission state transition: {mission.status} -> {new_status}"
        )
    
    old_status = mission.status
    old_version = mission.world_version
    new_version = old_version + 1
    
    # Create updated mission copy
    updated_mission = mission.model_copy(deep=True)
    updated_mission.status = new_status
    updated_mission.world_version = new_version
    
    event_payload = {
        "old_status": old_status.value,
        "new_status": new_status.value,
        "old_world_version": old_version,
        "new_world_version": new_version,
        "reason": reason,
        **(payload or {})
    }
    
    event = Event(
        type=f"MISSION_TRANSITION_{new_status.value}",
        mission_id=mission.id,
        payload=event_payload,
        created_at=time.time(),
        trace_id=trace_id,
    )
    
    return updated_mission, event


def transition_award(
    award: Award,
    new_status: AwardStatus,
    trace_id: str,
    mission_id: str,
    reason: str = "",
    payload: Optional[Dict[str, Any]] = None,
) -> Tuple[Award, Event]:
    """
    Validates and performs a state transition on an Award.
    Fails closed if the transition is not allowed.
    """
    if (award.status, new_status) not in VALID_AWARD_TRANSITIONS:
        raise InvalidStateTransitionError(
            f"Invalid Award state transition: {award.status} -> {new_status}"
        )
    
    old_status = award.status
    updated_award = award.model_copy(deep=True)
    updated_award.status = new_status
    
    event_payload = {
        "award_id": award.id,
        "work_package_id": award.work_package_id,
        "old_status": old_status.value,
        "new_status": new_status.value,
        "reason": reason,
        **(payload or {})
    }
    
    event = Event(
        type=f"AWARD_TRANSITION_{new_status.value}",
        mission_id=mission_id,
        payload=event_payload,
        created_at=time.time(),
        trace_id=trace_id,
    )
    
    return updated_award, event
