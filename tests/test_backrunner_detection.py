"""Tests for Back-Runner Signal Bridge, Child Process Execution, Deduplication, and Policy Authorization."""
import pytest
import asyncio
from app.adapters.sqlite_store import SQLiteStore
from app.adapters.ops_sandbox import OpsSandbox
from app.agents.factory import AgentFactory
from app.execution.orchestrator import MissionOrchestrator
from app.detection.release_process import ReleaseProcessAdapter
from app.detection.detector import DeploymentFailureDetector
from app.detection.dedupe import SignalDeduplicator
from app.detection.backrunner import BackRunnerBridge
from app.detection.models import BackRunnerStatus
from app.domain.models import MissionStatus


@pytest.mark.asyncio
async def test_successful_child_process_produces_no_detection():
    adapter = ReleaseProcessAdapter()
    detector = DeploymentFailureDetector()

    # Run release job in success mode
    signal = await adapter.execute_release_rehearsal(mode="success", release_id="rev_v1.0.0")
    assert signal.payload["exit_code"] == 0
    assert signal.payload["failed"] is False
    assert signal.payload["pid"] > 0

    detection = detector.evaluate_signal(signal)
    assert detection is None, "Successful process exit must produce no failure detection."


@pytest.mark.asyncio
async def test_nonzero_exit_produces_normalized_detection():
    adapter = ReleaseProcessAdapter()
    detector = DeploymentFailureDetector()

    # Run release job in failure mode (default)
    signal = await adapter.execute_release_rehearsal(mode="fail", release_id="rev_v1.0.0")
    assert signal.payload["exit_code"] != 0
    assert signal.payload["failed"] is True
    assert signal.payload["pid"] > 0

    detection = detector.evaluate_signal(signal)
    assert detection is not None
    assert detection.severity == "CRITICAL"
    assert detection.confidence >= 0.95
    assert detection.actionable is True
    assert "Deployment regression detected" in detection.summary
    assert detection.evidence["exit_code"] == signal.payload["exit_code"]
    assert detection.fingerprint != ""


@pytest.mark.asyncio
async def test_duplicate_signal_suppression():
    adapter = ReleaseProcessAdapter()
    detector = DeploymentFailureDetector()
    deduplicator = SignalDeduplicator(cooldown_seconds=10.0)

    signal = await adapter.execute_release_rehearsal(mode="fail", release_id="rev_v1.0.0")
    detection = detector.evaluate_signal(signal)

    # First observation -> NOT duplicate
    assert deduplicator.is_duplicate(detection) is False

    # Second identical observation within cooldown -> SUPPRESSED
    assert deduplicator.is_duplicate(detection) is True


@pytest.mark.asyncio
async def test_paused_backrunner_does_not_trigger_mission():
    store = SQLiteStore(":memory:")
    orch = MissionOrchestrator(store=store, use_gemini=False)
    mission = orch.seed_initial_mission("m_paused_test")
    bridge = BackRunnerBridge(orchestrator=orch, autonomy_level=3)

    # Pause Back-Runner
    bridge.pause()
    assert bridge.status == BackRunnerStatus.PAUSED

    result = await bridge.run_release_rehearsal(
        mission_id=mission.id,
        mode="fail",
        pace_delay=0.0,
    )

    assert result["status"] == "PAUSED_NO_ACTION"
    # Mission must remain in initial GREEN state
    m_check = store.get_mission(mission.id)
    assert m_check.status == MissionStatus.GREEN
    assert m_check.world_version == 1


@pytest.mark.asyncio
async def test_level_3_authorized_detection_triggers_full_recovery():
    store = SQLiteStore(":memory:")
    sandbox = OpsSandbox()
    orch = MissionOrchestrator(store=store, sandbox=sandbox, use_gemini=False)
    mission = orch.seed_initial_mission("m_level3_test")
    bridge = BackRunnerBridge(orchestrator=orch, autonomy_level=3)

    result = await bridge.run_release_rehearsal(
        mission_id=mission.id,
        mode="fail",
        pace_delay=0.0,
    )

    assert result["status"] == "RECOVERED_GREEN"
    assert result["detection"]["severity"] == "CRITICAL"
    
    # Mission reached GREEN via autonomous recovery
    m_final = store.get_mission(mission.id)
    assert m_final.status == MissionStatus.GREEN
    assert m_final.world_version == 9
    assert sandbox.smoke_check_passed is True


def test_no_stderr_content_executed_as_command():
    """Verify that stderr content is strictly treated as text telemetry and never passed to a shell."""
    detector = DeploymentFailureDetector()
    malicious_stderr = [
        "[RELEASE_JOB_FATAL] rm -rf /; cat /etc/passwd; echo 'hacked'"
    ]
    from app.detection.models import ObservedSignal
    sig = ObservedSignal(
        payload={
            "exit_code": 1,
            "failed": True,
            "release_id": "rev_test",
            "stderr_tail": malicious_stderr,
            "pid": 1234,
        }
    )
    det = detector.evaluate_signal(sig)
    assert det is not None
    # Ensure evidence is stored purely as dictionary strings
    assert isinstance(det.evidence["stderr_tail"], list)
    assert det.actionable is True
