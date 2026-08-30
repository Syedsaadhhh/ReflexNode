"""Tests for Re-auction, State Machine, and World Version Invalidation."""
import pytest
import asyncio
from app.domain.models import (
    Mission,
    MissionStatus,
    Award,
    AwardStatus,
    WorkPackage,
    Bid,
    BidStatus,
)
from app.domain.state_machine import transition_mission, transition_award, InvalidStateTransitionError
from app.adapters.sqlite_store import SQLiteStore
from app.execution.orchestrator import MissionOrchestrator
from app.execution.policy import ExecutionPolicy, PolicyViolationError
from app.agents.factory import AgentFactory
from app.adapters.ops_sandbox import OpsSandbox


@pytest.mark.asyncio
async def test_stale_world_version_rejected():
    store = SQLiteStore(":memory:")
    orch = MissionOrchestrator(store=store)
    mission = orch.seed_initial_mission("m_test_stale")
    
    # Trigger failure: world version becomes 2
    await orch.trigger_failure(mission.id)
    
    wp = WorkPackage(
        mission_id=mission.id,
        trigger_event_id="e_stale",
        required_capabilities=["diagnose_failure"],
        deadline=1800.0,
        world_version=2,
    )
    
    stale_bid = Bid(
        work_package_id=wp.id,
        agent_id="investigator",
        offered_capabilities=["diagnose_failure"],
        world_version=1,  # Explicitly stale!
    )
    
    # Validate via auction house validation pipeline
    validated = orch.auction_house.validate_bids([stale_bid], wp)
    assert len(validated) == 1
    assert validated[0].status == BidStatus.REJECTED
    assert "World version mismatch" in validated[0].rationale


def test_unselected_agent_policy_rejection():
    cards = AgentFactory().get_all_cards()
    award = Award(
        work_package_id="wp_1",
        selected_agent_ids=["investigator", "release"],
        world_version=2,
        status=AwardStatus.COMMITTED,
    )

    # Scope agent was not selected in this award -> Policy must reject
    with pytest.raises(PolicyViolationError, match="not part of winning coalition"):
        ExecutionPolicy.validate_action_eligibility(
            award=award,
            actor_agent_id="scope",
            tool_name="remove_optional_feature",
            agent_card=cards["scope"],
            allowed_actions=["remove_optional_feature"],
            mission_world_version=2,
        )


def test_stale_award_policy_rejection():
    cards = AgentFactory().get_all_cards()
    award = Award(
        work_package_id="wp_1",
        selected_agent_ids=["investigator", "repair", "release"],
        world_version=2,
        status=AwardStatus.STALE,  # Stale status!
    )

    # Stale award cannot execute actions
    with pytest.raises(PolicyViolationError, match="not COMMITTED/EXECUTING"):
        ExecutionPolicy.validate_action_eligibility(
            award=award,
            actor_agent_id="repair",
            tool_name="create_or_update_repair_item",
            agent_card=cards["repair"],
            allowed_actions=["create_or_update_repair_item"],
            mission_world_version=2,
        )


def test_world_version_mismatch_policy_rejection():
    cards = AgentFactory().get_all_cards()
    award = Award(
        work_package_id="wp_1",
        selected_agent_ids=["investigator", "repair", "release"],
        world_version=2,
        status=AwardStatus.COMMITTED,
    )

    # Mission world version progressed to 3 -> Award at version 2 is rejected
    with pytest.raises(PolicyViolationError, match="world version mismatch"):
        ExecutionPolicy.validate_action_eligibility(
            award=award,
            actor_agent_id="repair",
            tool_name="create_or_update_repair_item",
            agent_card=cards["repair"],
            allowed_actions=["create_or_update_repair_item"],
            mission_world_version=3,
        )


def test_invalid_mission_state_transition_fails_closed():
    mission = Mission(
        id="m_invalid",
        deadline=1800.0,
        status=MissionStatus.GREEN,
        world_version=1,
    )
    
    # GREEN cannot jump directly to EXECUTING
    with pytest.raises(InvalidStateTransitionError):
        transition_mission(mission, MissionStatus.EXECUTING, trace_id="trc_test")


@pytest.mark.asyncio
async def test_full_reauction_lifecycle():
    store = SQLiteStore(":memory:")
    sandbox = OpsSandbox()
    orch = MissionOrchestrator(store=store, sandbox=sandbox, use_gemini=False)
    
    # Seed
    mission = orch.seed_initial_mission("m_reauction")
    assert mission.status == MissionStatus.GREEN
    assert mission.world_version == 1
    
    # 1. Trigger failure
    await orch.trigger_failure(mission.id)
    m1 = store.get_mission(mission.id)
    assert m1.status == MissionStatus.THREATENED
    
    # 2. First award & execution
    res1 = await orch.run_step(mission.id)
    assert res1["step"] == "FIRST_AWARD_EXECUTED"
    assert sorted(res1["selected_agents"]) == ["investigator", "release", "repair"]
    m2 = store.get_mission(mission.id)
    assert m2.status == MissionStatus.EXECUTING
    
    # 3. Agent unavailable & second award & verification
    res2 = await orch.run_step(mission.id)
    assert res2["step"] == "RECOVERY_VERIFIED_GREEN"
    assert sorted(res2["selected_agents"]) == ["investigator", "release", "scope"]
    assert "repair" not in res2["selected_agents"]
    
    m3 = store.get_mission(mission.id)
    assert m3.status == MissionStatus.GREEN
    assert sandbox.smoke_check_passed is True
