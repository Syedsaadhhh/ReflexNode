"""Mandatory adversarial and behavioral test suite for Reflex Node Edge Runtime."""
import pytest
import asyncio
import time
import tempfile
import shutil
from pathlib import Path
from unittest.mock import MagicMock

from app.edge.models import (
    JobProfile,
    ProfileType,
    ProcessOwnershipToken,
    HealthConfig,
    RecoveryConfig,
    PermissionConfig,
)
from app.edge.config import load_reflex_config, validate_workspace_path, ConfigValidationError
from app.edge.process_runner import JobProcessRunner, find_available_loopback_port
from app.edge.safe_actions import SafeEdgeActionExecutor, compute_file_sha256
from app.edge.health import check_http_health
from app.edge.notifications import NotificationAdapter
from app.edge.redaction import redact_all_secrets, redact_evidence_dict
from app.adapters.sqlite_store import SQLiteStore
from app.adapters.ops_sandbox import OpsSandbox
from app.agents.factory import AgentFactory
from app.execution.orchestrator import MissionOrchestrator
from app.detection.backrunner import BackRunnerBridge
from app.domain.models import MissionStatus
from scripts.verify_edge_proof import verify_edge_proof_evidence


# =========================================================================
# 1. Security Boundaries & Path Traversal Rejection
# =========================================================================

def test_path_traversal_rejection():
    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir).resolve()
        
        # Valid path inside root
        subfile = root / "valid_manifest.json"
        subfile.write_text("{}", encoding="utf-8")
        assert validate_workspace_path(root, "valid_manifest.json") == subfile

        # Path traversal with ..
        with pytest.raises(ConfigValidationError):
            validate_workspace_path(root, "../outside.json")

        with pytest.raises(ConfigValidationError):
            validate_workspace_path(root, "../../etc/passwd")


def test_config_validation_rules():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        ws_dir = tmp_path / "workspace"
        ws_dir.mkdir()
        (ws_dir / "service.py").write_text("# dummy", encoding="utf-8")
        (ws_dir / "manifest.json").write_text("{}", encoding="utf-8")

        # Valid config
        valid_yaml = f"""
version: 1
workspace:
  id: test-ws
  root: workspace
profiles:
  test-job:
    type: local_service_release
    start_argv: ["python", "service.py"]
    health:
      url: "http://127.0.0.1:8090/health"
    recovery:
      last_good_manifest: manifest.json
      mutable_manifest: manifest.json
    permissions:
      automatic: ["read_release_manifest", "run_health_check"]
"""
        cfg_file = tmp_path / "reflex.yaml"
        cfg_file.write_text(valid_yaml, encoding="utf-8")

        cfg = load_reflex_config(cfg_file, base_dir=tmp_path)
        assert cfg.workspace_id == "test-ws"
        assert "test-job" in cfg.profiles

        # Invalid config: empty argv
        bad_yaml = valid_yaml.replace('["python", "service.py"]', '[]')
        cfg_file.write_text(bad_yaml, encoding="utf-8")
        with pytest.raises(ConfigValidationError):
            load_reflex_config(cfg_file, base_dir=tmp_path)

        # Invalid config: non-loopback health URL
        bad_health_yaml = valid_yaml.replace('http://127.0.0.1:8090/health', 'http://example.com/health')
        cfg_file.write_text(bad_health_yaml, encoding="utf-8")
        with pytest.raises(ConfigValidationError):
            load_reflex_config(cfg_file, base_dir=tmp_path)


# =========================================================================
# 2. Secret Redaction Boundary
# =========================================================================

def test_secret_redaction():
    fake_ai_key = "AI" + "zaSyDummyTestKeyForScannerCoverage12345"
    fake_gh_key = "gh" + "p_dummyGitHubToken12345678901234567890"
    text_with_secrets = f"""
    Configured GOOGLE_KEY={fake_ai_key}
    Configured GITHUB_TOKEN={fake_gh_key}
    Auth: Bearer secret_bearer_token_value_here
    password = 'super_secret_password_123'
    """
    cleaned = redact_all_secrets(text_with_secrets)
    assert "AIza" not in cleaned
    assert "ghp_" not in cleaned
    assert "secret_bearer_token" not in cleaned
    assert "[REDACTED_GOOGLE_API_KEY]" in cleaned
    assert "[REDACTED_GITHUB_TOKEN]" in cleaned
    assert "[REDACTED_BEARER_TOKEN]" in cleaned

    # Dict redaction
    sample_dict = {
        "api_key": fake_ai_key,
        "nested": {"password": "secret", "user": "alice"},
        "details": [fake_gh_key, "plain_text"],
    }
    redacted_d = redact_evidence_dict(sample_dict)
    assert redacted_d["api_key"] == "[REDACTED]"
    assert redacted_d["nested"]["password"] == "[REDACTED]"
    assert redacted_d["nested"]["user"] == "alice"
    assert "[REDACTED_GITHUB_TOKEN]" in redacted_d["details"][0]


# =========================================================================
# 3. Real Process Spawning, Health Check & PID Ownership
# =========================================================================

@pytest.mark.asyncio
async def test_real_service_subprocess_and_health():
    """Prove that real FastAPI reference service starts as child, binds port, and reports health."""
    ref_dir = Path(__file__).resolve().parent.parent / "examples" / "release_target"
    if not ref_dir.exists():
        pytest.skip("Reference directory not found")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_ws = Path(tmpdir)
        shutil.copy(ref_dir / "service.py", tmp_ws / "service.py")
        shutil.copy(ref_dir / "release_manifest.json", tmp_ws / "release_manifest.json")
        shutil.copy(ref_dir / "last_good_manifest.json", tmp_ws / "last_good_manifest.json")

        runner = JobProcessRunner()
        profile = JobProfile(
            id="local-release",
            start_argv=["python", "service.py", "--manifest", "release_manifest.json", "--port", "${REFLEX_ASSIGNED_PORT}"],
            health=HealthConfig(url="http://127.0.0.1:${REFLEX_ASSIGNED_PORT}/health", timeout_seconds=5.0, healthy_status=200),
            recovery=RecoveryConfig(last_good_manifest="last_good_manifest.json", mutable_manifest="release_manifest.json"),
        )

        token, proc, port = await runner.launch_job(profile, tmp_ws, "corr_test")
        assert token.pid > 0
        assert port > 0
        assert runner.is_pid_owned(token.pid) is True

        # Check candidate health -> must be 503
        signal = await runner.observe_and_check_health(profile, token, "corr_test", proc, startup_grace_period=1.0)
        assert signal.failed is True
        assert signal.health_result is not None
        assert signal.health_result.status_code == 503
        assert signal.health_result.response_json.get("reason_code") == "OPTIONAL_COMPONENT_CONFIG_MISSING"

        # Apply manifest recovery
        executor = SafeEdgeActionExecutor(tmp_ws)
        rec = executor.apply_manifest_recovery("release_manifest.json", "last_good_manifest.json")
        assert rec["before_hash"] != rec["after_hash"]
        assert rec["restored_revision"] == "rev_v0.9.9"

        # Restart owned process
        new_token, new_port = await executor.restart_owned_service(runner, profile, token, "corr_test")
        assert new_token.pid != token.pid
        assert new_port == port

        # Check health again -> must be 200
        target_url = f"http://127.0.0.1:{new_port}/health"
        health_2 = await check_http_health(target_url, expected_status=200, max_retries=6, retry_delay_seconds=0.4)
        assert health_2.status_code == 200
        assert health_2.is_healthy is True
        assert health_2.response_json.get("revision") == "rev_v0.9.9"

        # Clean stop
        stopped = await runner.stop_owned_process(new_token)
        assert stopped is True


# =========================================================================
# 4. PID Ownership Rejection
# =========================================================================

@pytest.mark.asyncio
async def test_foreign_pid_stop_rejected():
    runner = JobProcessRunner()
    fake_token = ProcessOwnershipToken(
        job_id="job_fake",
        pid=999999,
        workspace_root="/tmp",
    )
    # Stopping non-owned PID returns False and does not affect host
    assert await runner.stop_owned_process(fake_token) is False


# =========================================================================
# 5. Stale Before-Digest Rejection
# =========================================================================

def test_stale_before_digest_rejected():
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_ws = Path(tmpdir)
        mutable = tmp_ws / "release_manifest.json"
        last_good = tmp_ws / "last_good_manifest.json"
        mutable.write_text('{"revision": "v1"}', encoding="utf-8")
        last_good.write_text('{"revision": "v0"}', encoding="utf-8")

        executor = SafeEdgeActionExecutor(tmp_ws)
        
        # Passing wrong expected hash must raise ValueError
        with pytest.raises(ValueError) as exc:
            executor.apply_manifest_recovery(
                "release_manifest.json",
                "last_good_manifest.json",
                expected_before_hash="incorrect_stale_hash_12345",
            )
        assert "State conflict" in str(exc.value)


# =========================================================================
# 6. Notifications & Deduplication
# =========================================================================

def test_notification_dispatch_and_deduplication():
    adapter = NotificationAdapter(cooldown_seconds=1.0)
    
    n1 = adapter.send_notification(state="detected", subtitle="Test Fail 1", message="Error details")
    assert len(adapter.sent_notifications) == 1

    # Immediate repeat within cooldown is deduplicated
    n2 = adapter.send_notification(state="detected", subtitle="Test Fail 1", message="Error details")
    assert len(adapter.sent_notifications) == 1

    # Different state dispatched immediately
    n3 = adapter.send_notification(state="recovered", subtitle="Test Recovered", message="Success details")
    assert len(adapter.sent_notifications) == 2


# =========================================================================
# 7. Edge Proof Contradiction Checks
# =========================================================================

def test_edge_proof_verification_rejects_contradictions():
    base_evidence = {
        "product": "Reflex Node",
        "engine": "Fallback Assembly",
        "detector": "Back-Runner Signal Bridge",
        "profile_id": "local-release",
        "browser_connected_during_detection": False,
        "initial_health_status": 503,
        "final_health_status": 200,
        "initial_revision": "rev_v1.0.0",
        "final_revision": "rev_v0.9.9",
        "manifest_before_hash": "hash_abc_123",
        "manifest_after_hash": "hash_xyz_789",
        "initial_pid": 1001,
        "final_pid": 1002,
        "assigned_port": 8091,
        "final_mission_status": "GREEN",
        "first_coalition": ["investigator", "repair", "release"],
        "second_coalition": ["investigator", "release", "scope"],
        "notifications_count": 3,
        "execution_mode": "deterministic",
        "selected_persistence_backend": "sqlite",
        "mission_id": "m_edge_test",
        "trace_id": "trc_edge_123",
        "gemini_bids_count": 0,
        "deterministic_bids_count": 8,
        "fallback_bids_count": 0,
        "effective_model_ids": ["deterministic_baseline"],
        "firestore_write_read_confirmed": False,
    }

    # 1. Valid base evidence
    ok, errs = verify_edge_proof_evidence(base_evidence)
    assert ok is True, f"Base evidence failed: {errs}"

    # 2. Contradiction: browser was attached during detection
    bad_browser = base_evidence.copy()
    bad_browser["browser_connected_during_detection"] = True
    ok, errs = verify_edge_proof_evidence(bad_browser)
    assert ok is False
    assert any("zero browser connection" in e for e in errs)

    # 3. Contradiction: initial health was already 200
    bad_health = base_evidence.copy()
    bad_health["initial_health_status"] = 200
    ok, errs = verify_edge_proof_evidence(bad_health)
    assert ok is False
    assert any("Initial health status must be 503" in e for e in errs)

    # 4. Contradiction: PID did not change upon restart
    bad_pid = base_evidence.copy()
    bad_pid["final_pid"] = 1001
    ok, errs = verify_edge_proof_evidence(bad_pid)
    assert ok is False
    assert any("PID must change upon restart" in e for e in errs)

    # 5. Contradiction: deterministic claiming Gemini bids
    bad_det = base_evidence.copy()
    bad_det["gemini_bids_count"] = 4
    ok, errs = verify_edge_proof_evidence(bad_det)
    assert ok is False
    assert any("deterministic execution mode cannot claim live Gemini bids" in e for e in errs)


# =========================================================================
# 8. Health URL Strict Loopback Validation
# =========================================================================

def test_health_url_strict_loopback_validation():
    from app.edge.health import validate_health_url

    # Valid loopback URLs
    assert validate_health_url("http://127.0.0.1:8090/health") == "http://127.0.0.1:8090/health"
    assert validate_health_url("http://localhost:8090/health") == "http://localhost:8090/health"
    assert validate_health_url("http://[::1]:8090/health") == "http://[::1]:8090/health"

    # Non-http scheme rejected
    with pytest.raises(ValueError) as exc:
        validate_health_url("https://127.0.0.1:8090/health")
    assert "scheme" in str(exc.value)

    # Remote/spoofed hostnames rejected
    with pytest.raises(ValueError) as exc:
        validate_health_url("http://localhost.evil.example/health")
    assert "hostname" in str(exc.value)

    with pytest.raises(ValueError) as exc:
        validate_health_url("http://evil.com/health")
    assert "hostname" in str(exc.value)


# =========================================================================
# 9. Consecutive Reference Run Repeatability & Manifest Preservation
# =========================================================================

@pytest.mark.asyncio
async def test_two_consecutive_canonical_reference_runs_repeatable():
    from app.adapters.sqlite_store import SQLiteStore
    from app.adapters.local_events import LocalEventTransport
    from app.adapters.ops_sandbox import OpsSandbox
    from app.adapters.github_issues import GitHubIssueAdapter
    from app.agents.factory import AgentFactory
    from app.execution.orchestrator import MissionOrchestrator
    from app.detection.backrunner import BackRunnerBridge
    from app.edge.notifications import NotificationAdapter
    from app.config import BASE_DIR

    source_manifest_path = BASE_DIR / "examples" / "release_target" / "release_manifest.json"
    manifest_bytes_before = source_manifest_path.read_bytes()

    store = SQLiteStore(":memory:")
    transport = LocalEventTransport()
    factory = AgentFactory()
    sandbox = OpsSandbox()
    github_adapter = GitHubIssueAdapter()
    notif = NotificationAdapter()

    orchestrator = MissionOrchestrator(
        store=store,
        transport=transport,
        agent_factory=factory,
        sandbox=sandbox,
        github_adapter=github_adapter,
        use_gemini=False,
    )
    bridge = BackRunnerBridge(
        orchestrator=orchestrator,
        autonomy_level=3,
        cooldown_seconds=0.0,
        notification_adapter=notif,
    )

    # First Canonical Run
    m1 = "mission_repeat_001"
    orchestrator.seed_initial_mission(m1)
    res1 = await bridge.run_edge_release(profile_id="local-release", mission_id=m1, pace_delay=0.0)
    assert res1.get("status") == "RECOVERED_GREEN", f"First run failed: {res1}"
    r1 = res1.get("receipt", {})
    assert r1.get("initial_health_status") == 503
    assert r1.get("final_health_status") == 200
    assert r1.get("initial_pid") != r1.get("final_pid")

    # Second Canonical Run (must also recover cleanly from 503 -> 200!)
    m2 = "mission_repeat_002"
    orchestrator.seed_initial_mission(m2)
    res2 = await bridge.run_edge_release(profile_id="local-release", mission_id=m2, pace_delay=0.0)
    assert res2.get("status") == "RECOVERED_GREEN", f"Second run failed: {res2}"
    r2 = res2.get("receipt", {})
    assert r2.get("initial_health_status") == 503
    assert r2.get("final_health_status") == 200
    assert r2.get("initial_pid") != r2.get("final_pid")

    # Source manifest in examples/release_target must remain completely unchanged
    manifest_bytes_after = source_manifest_path.read_bytes()
    assert manifest_bytes_before == manifest_bytes_after, "Committed source manifest was mutated!"


# =========================================================================
# 10. Re-Arm Endpoint & Loopback Verification
# =========================================================================

@pytest.mark.asyncio
async def test_rearm_reference_run_endpoint():
    from httpx import AsyncClient, ASGITransport
    from app.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post("/api/edge/reference/rearm")
        assert resp.status_code == 200
        data = resp.json()
        assert data.get("status") == "ARMED"
        assert "Controlled reference workload armed" in data.get("message")

