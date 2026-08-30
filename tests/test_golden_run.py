"""End-to-End Golden Run Test Suite for Fallback Assembly."""
import pytest
from app.adapters.sqlite_store import SQLiteStore
from app.adapters.ops_sandbox import OpsSandbox
from app.adapters.github_issues import GitHubIssueAdapter
from app.agents.factory import AgentFactory
from app.execution.orchestrator import MissionOrchestrator
from app.domain.models import MissionStatus


@pytest.mark.asyncio
async def test_end_to_end_golden_run_verification():
    store = SQLiteStore(":memory:")
    sandbox = OpsSandbox()
    github_adapter = GitHubIssueAdapter(enabled=False)
    orch = MissionOrchestrator(
        store=store,
        sandbox=sandbox,
        github_adapter=github_adapter,
        use_gemini=False,
    )

    # 1. Seed initial mission
    mission = orch.seed_initial_mission("mission_golden_e2e")
    assert mission.status == MissionStatus.GREEN
    assert mission.world_version == 1
    assert mission.current_revision == "rev_v1.0.0_broken"
    assert mission.last_good_revision == "rev_v0.9.9"

    # 2. Trigger deployment failure
    fail_evt = await orch.trigger_failure(mission.id, "500 HTTP errors on /checkout")
    assert fail_evt.type == "MISSION_TRANSITION_THREATENED"
    m_threatened = store.get_mission(mission.id)
    assert m_threatened.status == MissionStatus.THREATENED
    assert m_threatened.world_version == 2

    # 3. First Auction & First Award Execution
    step1 = await orch.run_step(mission.id)
    assert step1["step"] == "FIRST_AWARD_EXECUTED"
    assert sorted(step1["selected_agents"]) == ["investigator", "release", "repair"]
    assert "repair" in step1["selected_agents"]
    
    # Check sandbox state after action 1
    snapshot1 = sandbox.get_state_snapshot()
    assert snapshot1["repair_items_count"] == 1
    assert snapshot1["current_revision"] == "rev_v1.0.0_broken"
    assert snapshot1["smoke_check_passed"] is False

    # 4. Repair agent failure & Second Auction & Verification
    step2 = await orch.run_step(mission.id)
    assert step2["step"] == "RECOVERY_VERIFIED_GREEN"
    assert sorted(step2["selected_agents"]) == ["investigator", "release", "scope"]
    assert "repair" not in step2["selected_agents"]
    assert "scope" in step2["selected_agents"]

    # 5. Verify final system state
    final_mission = store.get_mission(mission.id)
    assert final_mission.status == MissionStatus.GREEN
    assert final_mission.world_version == 9

    final_snapshot = sandbox.get_state_snapshot()
    assert final_snapshot["current_revision"] == "rev_v0.9.9"
    assert "advanced_analytics_v2" not in final_snapshot["active_optional_features"]
    assert final_snapshot["smoke_check_passed"] is True


@pytest.mark.asyncio
async def test_predicates_cannot_be_waived_by_text():
    store = SQLiteStore(":memory:")
    sandbox = OpsSandbox()
    orch = MissionOrchestrator(store=store, sandbox=sandbox, use_gemini=False)
    mission = orch.seed_initial_mission("m_pred_security")

    # Manually attempt to verify without completing sandbox repairs/rollback
    pred_eval = sandbox.check_deterministic_predicates(mission)
    assert pred_eval["passed"] is False
    assert pred_eval["predicate_results"]["smoke_check_passed"] is False
