"""Comprehensive regression test suite for truth enforcement, safe re-auction, CAS, reconciler, smoke receipt, and Gemini 3.5+ validation."""
import pytest
import asyncio
import time
import tempfile
from pathlib import Path
from unittest.mock import MagicMock

from app.domain.models import Mission, MissionStatus, Award, AwardStatus, Event, Action, ActionStatus, Checkpoint, WorkPackage, BidStatus
from app.adapters.sqlite_store import SQLiteStore
from app.adapters.ops_sandbox import OpsSandbox
from app.agents.factory import AgentFactory
from app.agents.model_validator import is_gemini_35_or_newer, parse_gemini_generation
from app.execution.orchestrator import MissionOrchestrator
from app.execution.reconciler import StartupReconciler
from app.detection.backrunner import BackRunnerBridge
from app.detection.models import BackRunnerStatus
from app.domain.state_machine import StaleWorldVersionError, InvalidStateTransitionError
from scripts.verify_demo_proof import verify_proof_evidence
from scripts.secret_scan import run_secret_scan


# =========================================================================
# Defect 1: Strict Gemini 3.5+ Model Generation Validation Tests
# =========================================================================

def test_gemini_model_generation_validation():
    # Compliant 3.5+ models
    assert is_gemini_35_or_newer("gemini-3.5-flash") is True
    assert is_gemini_35_or_newer("gemini-3.5-pro") is True
    assert is_gemini_35_or_newer("models/gemini-3.5-flash") is True
    assert is_gemini_35_or_newer("gemini-3.5-flash-001") is True
    assert is_gemini_35_or_newer("gemini-3.6-flash") is True

    # Compliant future Gemini 4+ models
    assert is_gemini_35_or_newer("gemini-4-flash") is True
    assert is_gemini_35_or_newer("gemini-4.0-flash") is True
    assert is_gemini_35_or_newer("gemini-4.5-pro") is True
    assert is_gemini_35_or_newer("gemini-5-flash") is True

    # Non-compliant Gemini 3.0 preview and older generations
    assert is_gemini_35_or_newer("gemini-3-flash-preview") is False
    assert is_gemini_35_or_newer("gemini-3.0-flash") is False
    assert is_gemini_35_or_newer("gemini-2.5-flash") is False
    assert is_gemini_35_or_newer("gemini-2.0-flash") is False
    assert is_gemini_35_or_newer("gemini-1.5-pro") is False
    assert is_gemini_35_or_newer("gemini-1.5-flash") is False
    assert is_gemini_35_or_newer("claude-3-opus") is False
    assert is_gemini_35_or_newer("gemini-3.5garbage") is False
    assert is_gemini_35_or_newer("gemini-4@untrusted") is False
    assert is_gemini_35_or_newer("gemini-3..5-flash") is False
    assert is_gemini_35_or_newer("gemini-3.5-flash-") is False
    assert is_gemini_35_or_newer("") is False
    assert is_gemini_35_or_newer(None) is False


def test_proof_verification_rejects_gemini_30_only_models():
    """Prove that real_gemini proof evidence containing only 3.0 preview models is rejected."""
    gemini_30_evidence = {
        "product": "Reflex Node",
        "engine": "Fallback Assembly",
        "detector": "Back-Runner Signal Bridge",
        "execution_mode": "real_gemini",
        "selected_persistence_backend": "firestore",
        "mission_id": "mission_seeded_001",
        "trace_id": "trc_12345678",
        "final_mission_status": "GREEN",
        "first_coalition": ["investigator", "repair", "release"],
        "second_coalition": ["investigator", "release", "scope"],
        "actual_predicate_results": {"smoke_check_passed": True, "critical_api_operational": True},
        "gemini_bids_count": 4,
        "effective_model_ids": ["gemini-3-flash-preview"],  # Non-compliant
        "firestore_write_read_confirmed": True,
        "firestore_proof_document_path": "reflex_node_proof_runs/trc_12345678",
    }
    ok, errs = verify_proof_evidence(gemini_30_evidence)
    assert ok is False
    assert any("below required Gemini 3.5+ generation" in e for e in errs)


@pytest.mark.asyncio
async def test_non_compliant_fallback_does_not_count_as_gemini_bid():
    """Prove that fallback error bids do not count as Gemini bids and have source='fallback_after_error'."""
    factory = AgentFactory(google_api_key="mock_key", model_name="gemini-3.5-flash", fallback_model_name="gemini-3-flash-preview")
    agent = factory.get_agent("investigator")
    assert agent.fallback_model_name == ""  # Rejected by factory initialization

    # Force simulated error
    agent._genai_client = MagicMock()
    agent._call_gemini_sync = MagicMock(side_effect=RuntimeError("API quota exhausted"))

    wp = WorkPackage(
        mission_id="m_fallback_count",
        trigger_event_id="e_test",
        required_capabilities=["diagnose_failure"],
        deadline=1800.0,
        world_version=1,
    )

    bid = await agent.generate_bid(wp, use_gemini=True)
    assert bid.source == "fallback_after_error"
    assert bid.model_id == ""


# =========================================================================
# Defect 2: Forced Missing Smoke-Check Receipt Tests
# =========================================================================

@pytest.mark.asyncio
async def test_backrunner_rejects_green_without_smoke_check_receipt():
    """A GREEN state without the final smoke receipt must fail closed."""
    store = SQLiteStore(":memory:")
    orch = MissionOrchestrator(store=store, use_gemini=False)
    mission = orch.seed_initial_mission("m_no_receipt")
    bridge = BackRunnerBridge(orchestrator=orch, autonomy_level=3)

    # Let recovery run normally, then remove the smoke receipt immediately
    # after the second step and before Back-Runner performs its final check.
    original_run_step = orch.run_step
    step_count = 0

    async def run_step_without_final_receipt(mission_id):
        nonlocal step_count
        step_count += 1
        result = await original_run_step(mission_id)
        if step_count == 2:
            checkpoint = store.get_checkpoint(mission_id)
            checkpoint.completed_idempotency_keys = [
                key for key in checkpoint.completed_idempotency_keys
                if "smoke" not in key
            ]
            store.save_checkpoint(checkpoint)
            orch.sandbox.executed_actions = {
                key: action
                for key, action in orch.sandbox.executed_actions.items()
                if action.tool != "run_smoke_check"
            }
        return result

    orch.run_step = run_step_without_final_receipt

    # Run rehearsal
    result = await bridge.run_release_rehearsal(
        mission_id=mission.id,
        mode="fail",
        pace_delay=0.0,
    )

    events = store.get_events(mission.id)
    resolved_events = [e for e in events if e.type == "DETECTION_RESOLVED"]
    
    assert result["status"] == "RECOVERY_FAILED"
    assert bridge.status == BackRunnerStatus.DEGRADED
    assert len(resolved_events) == 0
    assert any(e.type == "RECOVERY_FAILED" for e in events)


# =========================================================================
# Defect 3: Read-Only Secret Scanner Tests
# =========================================================================

def test_secret_scanner_is_strictly_read_only():
    """Prove that the secret scanner never unlinks, modifies, or deletes database files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        db_file = tmp_path / "app_state.db"
        dummy_bytes = b"SQLITE_FORMAT_3_TEST_DATA_PRESERVED_12345"
        db_file.write_bytes(dummy_bytes)

        # Create a text file with dynamically constructed fake secret pattern
        secret_file = tmp_path / "candidate.py"
        prefix = "AI" + "za"
        secret_file.write_text(f'API_KEY = "{prefix}SyDummyTestKeyForScannerCoverage12345"', encoding="utf-8")

        # Run scan
        findings = run_secret_scan(str(tmp_path))

        # 1. DB file must still exist and bytes must be unchanged
        assert db_file.exists() is True
        assert db_file.read_bytes() == dummy_bytes

        # 2. Secret scan must find the candidate secret without exposing raw secret value in output
        assert len(findings) == 1
        file_found, line_no, label = findings[0]
        assert "candidate.py" in file_found
        assert line_no == 1
        assert label == "Google API Key"


# =========================================================================
# Infeasible Re-auction & CAS & Reconciler Regressions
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

    # Make all remaining agents unavailable before Auction 2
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

    assert len(spy_store.cas_calls) >= 8
    versions_checked = [c["expected_version"] for c in spy_store.cas_calls]
    assert versions_checked == [1, 2, 3, 4, 5, 6, 7, 8]


@pytest.mark.asyncio
async def test_cas_conflict_fails_closed():
    """Prove that concurrent stale state update is rejected by CAS."""
    store = SQLiteStore(":memory:")
    orch = MissionOrchestrator(store=store, use_gemini=False)
    mission = orch.seed_initial_mission("m_conflict")

    stale_mission = mission.model_copy()
    stale_mission.world_version = 99

    with pytest.raises(StaleWorldVersionError):
        await orch.transition_mission_with_cas(
            mission=stale_mission,
            new_status=MissionStatus.THREATENED,
            reason="Conflict test",
            max_retries=1,
        )


@pytest.mark.asyncio
async def test_reconciler_reconstructs_exact_sandbox_snapshot_without_reexecution():
    """Prove that StartupReconciler completely restores sandbox state from Action.after snapshots."""
    store = SQLiteStore(":memory:")
    sandbox = OpsSandbox()
    orch = MissionOrchestrator(store=store, sandbox=sandbox, use_gemini=False)
    
    # Run golden recovery
    await orch.execute_golden_run("m_recon_exact")
    before_restart_snapshot = sandbox.get_state_snapshot()

    # Reconcile on fresh sandbox
    fresh_sandbox = OpsSandbox()
    reconciler = StartupReconciler(store=store, sandbox=fresh_sandbox)
    reconcile_result = reconciler.reconcile_mission("m_recon_exact")

    assert reconcile_result["status"] == "RECONCILED"
    reconstructed_snapshot = fresh_sandbox.get_state_snapshot()

    assert reconstructed_snapshot["current_revision"] == before_restart_snapshot["current_revision"]
    assert reconstructed_snapshot["last_good_revision"] == before_restart_snapshot["last_good_revision"]
    assert reconstructed_snapshot["active_optional_features"] == before_restart_snapshot["active_optional_features"]
    assert reconstructed_snapshot["smoke_check_passed"] == before_restart_snapshot["smoke_check_passed"]
    assert reconstructed_snapshot["repair_items_count"] == before_restart_snapshot["repair_items_count"]


@pytest.mark.asyncio
async def test_gemini_zero_numeric_values_preserved():
    """Prove that risk=0.0 and cost=0.0 are preserved and not overwritten with default risk."""
    factory = AgentFactory(google_api_key="mock_key", model_name="gemini-3.5-flash")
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
    assert bid.model_id == "gemini-3.5-flash"
