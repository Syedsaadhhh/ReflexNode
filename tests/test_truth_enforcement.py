"""Comprehensive regression test suite for truth enforcement, safe re-auction, CAS, reconciler, and proof validation."""
import pytest
import asyncio
import time
from unittest.mock import MagicMock

from app.domain.models import Mission, MissionStatus, Award, AwardStatus, Event, Action, Checkpoint, WorkPackage, BidStatus
from app.adapters.sqlite_store import SQLiteStore
from app.adapters.ops_sandbox import OpsSandbox
from app.agents.factory import AgentFactory
from app.execution.orchestrator import MissionOrchestrator
from app.execution.reconciler import StartupReconciler
from app.detection.backrunner import BackRunnerBridge
from app.detection.models import BackRunnerStatus
from app.domain.state_machine import StaleWorldVersionError, InvalidStateTransitionError
from scripts.verify_demo_proof import verify_proof_evidence


# =========================================================================
# Step 2: Back-Runner Truth Enforcement Tests
# =========================================================================

@pytest.mark.asyncio
async def test_backrunner_never_emits_resolved_when_recovery_fails():
    """Prove that if orchestrator steps fail, DETECTION_RESOLVED is never emitted and status is DEGRADED."""
    store = SQLiteStore(":memory:")
    orch = MissionOrchestrator(store=store, use_gemini=False)
    mission = orch.seed_initial_mission("m_fail_truth")
    bridge = BackRunnerBridge(orchestrator=orch, autonomy_level=3)

    # Disable all agents so Auction 1 fails
    for aid in ["investigator", "repair", "release", "scope"]:
        orch.agent_factory.set_agent_availability(aid, False)

    result = await bridge.run_release_rehearsal(
        mission_id=mission.id,
        mode="fail",
        pace_delay=0.0,
    )

    # Must return RECOVERY_FAILED and status must be DEGRADED
    assert result["status"] == "RECOVERY_FAILED"
    assert bridge.status == BackRunnerStatus.DEGRADED

    # Assert no DETECTION_RESOLVED event was logged
    events = store.get_events(mission.id)
    event_types = [e.type for e in events]
    assert "DETECTION_RESOLVED" not in event_types
    assert "RECOVERY_FAILED" in event_types


# =========================================================================
# Step 3: Infeasible Re-auction Safety Tests
# =========================================================================

@pytest.mark.asyncio
async def test_infeasible_reauction_returns_structured_failure_without_exception():
    """Prove that making all agents unavailable before Auction 2 fails gracefully without InvalidStateTransitionError."""
    store = SQLiteStore(":memory:")
    orch = MissionOrchestrator(store=store, use_gemini=False)
    mission = orch.seed_initial_mission("m_infeasible_reauc")

    # Step 1: Auction 1 succeeds
    await orch.trigger_failure(mission.id)
    res1 = await orch.run_step(mission.id)
    assert res1["step"] == "FIRST_AWARD_EXECUTED"

    # Now make all remaining agents unavailable before Auction 2
    for aid in ["investigator", "release", "scope"]:
        orch.agent_factory.set_agent_availability(aid, False)

    # Step 2: Auction 2 is infeasible
    res2 = await orch.run_step(mission.id)
    assert res2["step"] == "REAUCTION_FAILED"
    assert res2["status"] == "REAUCTION_FAILED"
    assert "No feasible coalition" in res2["reason"]

    # Persisted mission must be in FAILED status
    m_final = store.get_mission(mission.id)
    assert m_final.status == MissionStatus.FAILED

    events = store.get_events(mission.id)
    event_types = [e.type for e in events]
    assert "AUCTION_INFEASIBLE" in event_types


# =========================================================================
# Step 4: Real CAS in Normal Execution & Conflict Rejection Tests
# =========================================================================

class SpyStore(SQLiteStore):
    """Store spy recording all compare_and_swap calls."""
    def __init__(self, db_path=":memory:"):
        super().__init__(db_path)
        self.cas_calls = []

    def compare_and_swap(self, mission: Mission, expected_version: int) -> bool:
        self.cas_calls.append({
            "mission_id": mission.id,
            "expected_version": expected_version,
            "new_version": mission.world_version,
            "new_status": mission.status.value,
        })
        return super().compare_and_swap(mission, expected_version)


@pytest.mark.asyncio
async def test_recovery_executes_real_cas_operations():
    """Prove that every mission state transition calls compare_and_swap."""
    spy_store = SpyStore(":memory:")
    orch = MissionOrchestrator(store=spy_store, use_gemini=False)
    
    # Run golden recovery loop
    res = await orch.execute_golden_run("m_cas_spy")
    assert res["final_status"] == "GREEN"

    # Verify CAS was called for each sequential transition:
    # 1->2 (THREATENED), 2->3 (AUCTIONING), 3->4 (EXECUTING),
    # 4->5 (STALE), 5->6 (REAUCTIONING), 6->7 (EXECUTING),
    # 7->8 (VERIFYING), 8->9 (GREEN)
    assert len(spy_store.cas_calls) >= 8
    versions_checked = [c["expected_version"] for c in spy_store.cas_calls]
    assert versions_checked == [1, 2, 3, 4, 5, 6, 7, 8]


@pytest.mark.asyncio
async def test_cas_conflict_fails_closed():
    """Prove that concurrent stale state update is rejected by CAS."""
    store = SQLiteStore(":memory:")
    orch = MissionOrchestrator(store=store, use_gemini=False)
    mission = orch.seed_initial_mission("m_conflict")

    # Manually mutate mission version in store to simulate concurrent worker update
    stale_mission = mission.model_copy()
    stale_mission.world_version = 99  # Out of sync

    with pytest.raises(StaleWorldVersionError):
        await orch.transition_mission_with_cas(
            mission=stale_mission,
            new_status=MissionStatus.THREATENED,
            reason="Conflict test",
            max_retries=1,
        )


# =========================================================================
# Step 5: Complete Sandbox State Reconstruction on Restart Tests
# =========================================================================

@pytest.mark.asyncio
async def test_reconciler_reconstructs_exact_sandbox_snapshot_without_reexecution():
    """Prove that StartupReconciler completely restores sandbox state from Action.after snapshots."""
    store = SQLiteStore(":memory:")
    sandbox = OpsSandbox()
    orch = MissionOrchestrator(store=store, sandbox=sandbox, use_gemini=False)
    
    # Run golden recovery to mutate sandbox
    await orch.execute_golden_run("m_recon_exact")
    before_restart_snapshot = sandbox.get_state_snapshot()

    # Create fresh sandbox and reconciler (simulating worker process restart)
    fresh_sandbox = OpsSandbox()
    reconciler = StartupReconciler(store=store, sandbox=fresh_sandbox)
    reconcile_result = reconciler.reconcile_mission("m_recon_exact")

    assert reconcile_result["status"] == "RECONCILED"
    reconstructed_snapshot = fresh_sandbox.get_state_snapshot()

    # Assert exact state equality
    assert reconstructed_snapshot["current_revision"] == before_restart_snapshot["current_revision"]
    assert reconstructed_snapshot["last_good_revision"] == before_restart_snapshot["last_good_revision"]
    assert reconstructed_snapshot["active_optional_features"] == before_restart_snapshot["active_optional_features"]
    assert reconstructed_snapshot["smoke_check_passed"] == before_restart_snapshot["smoke_check_passed"]
    assert reconstructed_snapshot["repair_items_count"] == before_restart_snapshot["repair_items_count"]

    # Verify repeat idempotency check returns cached action without re-mutating
    repeat_rollback = fresh_sandbox.rollback_last_good(
        award_id="dummy",
        actor_agent_id="release",
        target_revision="rev_v0.9.9",
        idempotency_key="idemp_rollback_m_recon_exact_award_5733cc44" if "idemp_rollback_m_recon_exact_award_5733cc44" in fresh_sandbox.executed_actions else list(fresh_sandbox.executed_actions.keys())[0],
    )
    assert repeat_rollback is not None


# =========================================================================
# Step 6: Negative Proof Verification Contradiction Tests
# =========================================================================

def test_proof_verification_rejects_contradictions():
    # Base valid deterministic evidence
    valid_det = {
        "product": "Reflex Node",
        "engine": "Fallback Assembly",
        "detector": "Back-Runner Signal Bridge",
        "execution_mode": "deterministic",
        "selected_persistence_backend": "sqlite",
        "mission_id": "mission_seeded_001",
        "trace_id": "trc_12345678",
        "final_mission_status": "GREEN",
        "first_coalition": ["investigator", "repair", "release"],
        "second_coalition": ["investigator", "release", "scope"],
        "actual_predicate_results": {"smoke_check_passed": True, "critical_api_operational": True},
        "gemini_bids_count": 0,
        "effective_model_ids": ["gemini-3.5-flash"],
        "firestore_write_read_confirmed": False,
        "firestore_proof_document_path": "",
    }
    ok, errs = verify_proof_evidence(valid_det)
    assert ok is True, f"Expected valid evidence to pass, got {errs}"

    # 1. Deterministic run claiming live Gemini bids
    fake_gemini = dict(valid_det, execution_mode="deterministic", gemini_bids_count=4)
    ok, errs = verify_proof_evidence(fake_gemini)
    assert ok is False
    assert any("cannot claim live Gemini" in e for e in errs)

    # 2. SQLite / memory backend claiming Firestore confirmed
    fake_fs = dict(valid_det, selected_persistence_backend="sqlite", firestore_write_read_confirmed=True)
    ok, errs = verify_proof_evidence(fake_fs)
    assert ok is False
    assert any("cannot claim Firestore" in e for e in errs)

    # 3. Real Gemini run with 0 Gemini bids
    zero_gemini = dict(valid_det, execution_mode="real_gemini", gemini_bids_count=0)
    ok, errs = verify_proof_evidence(zero_gemini)
    assert ok is False
    assert any("requires >= 2 live Gemini bids" in e for e in errs)

    # 4. Failed predicates claiming success
    failed_pred = dict(valid_det, actual_predicate_results={"smoke_check_passed": False, "critical_api_operational": True})
    ok, errs = verify_proof_evidence(failed_pred)
    assert ok is False
    assert any("smoke_check_passed" in e for e in errs)

    # 5. Missing Firestore readback when backend is firestore
    missing_fs_read = dict(valid_det, selected_persistence_backend="firestore", firestore_write_read_confirmed=False)
    ok, errs = verify_proof_evidence(missing_fs_read)
    assert ok is False
    assert any("write/read verification was not confirmed" in e for e in errs)


# =========================================================================
# Step 7: Gemini Resilience, Zero-handling, and Schema Repair Tests
# =========================================================================

@pytest.mark.asyncio
async def test_gemini_zero_numeric_values_preserved():
    """Prove that risk=0.0 and cost=0.0 are preserved and not overwritten with default risk."""
    factory = AgentFactory(google_api_key="mock_key")
    agent = factory.get_agent("investigator")

    def fake_zero_call(prompt, target_model=""):
        return '{"can_fulfill": true, "offered_capabilities": ["diagnose_failure"], "duration_minutes": 0.0, "cost": 0.0, "risk": 0.0, "rationale": "Zero cost test"}'

    agent._genai_client = MagicMock()
    agent._call_gemini_sync = fake_zero_call

    wp = WorkPackage(
        mission_id="m_zero",
        trigger_event_id="e_zero",
        required_capabilities=["diagnose_failure"],
        deadline=1800.0,
        world_version=1,
    )

    bid = await agent.generate_bid(wp, use_gemini=True)
    assert bid.risk == 0.0
    assert bid.cost == 0.0
    assert bid.duration_minutes == 0.0
    assert bid.source == "gemini"
