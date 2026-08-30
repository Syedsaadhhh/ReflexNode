"""Execution policy enforcer: guarantees permissions, boundaries, and idempotency."""
from typing import Dict, Any, List, Optional
from app.domain.models import Award, AgentCard, Action, AwardStatus


class PolicyViolationError(PermissionError):
    """Raised when an agent attempts an unauthorized action."""
    pass


class ExecutionPolicy:
    """Deterministic security, boundary, and state integrity policy enforcer."""

    @staticmethod
    def validate_action_eligibility(
        award: Award,
        actor_agent_id: str,
        tool_name: str,
        agent_card: AgentCard,
        allowed_actions: Optional[List[str]] = None,
        mission_world_version: Optional[int] = None,
    ) -> None:
        if award is None:
            raise PolicyViolationError("Cannot execute action: No active award exists.")

        # 1. Award must be in COMMITTED or EXECUTING state
        if award.status not in (AwardStatus.COMMITTED, AwardStatus.EXECUTING):
            raise PolicyViolationError(
                f"Cannot execute action: Award {award.id} is in {award.status} state, not COMMITTED/EXECUTING."
            )

        # 2. Mission world version check (prevent stale mutations)
        if mission_world_version is not None and award.world_version != mission_world_version:
            raise PolicyViolationError(
                f"Stale award world version mismatch: Award version {award.world_version} != Mission version {mission_world_version}."
            )

        # 3. Agent must be part of the winning coalition
        if actor_agent_id not in award.selected_agent_ids:
            raise PolicyViolationError(
                f"Agent {actor_agent_id} is not part of winning coalition {award.selected_agent_ids} for Award {award.id}."
            )

        # 4. Tool must be in agent's allowed tool scopes
        if tool_name not in agent_card.tool_scopes:
            raise PolicyViolationError(
                f"Tool '{tool_name}' is not in authorized tool scopes {agent_card.tool_scopes} for agent {actor_agent_id}."
            )

        # 5. Tool must be in work package allowed actions
        if allowed_actions is not None and tool_name not in allowed_actions:
            raise PolicyViolationError(
                f"Tool '{tool_name}' is not in work package allowed actions {allowed_actions}."
            )
