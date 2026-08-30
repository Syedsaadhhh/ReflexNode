"""Tests for Worker Crash Recovery, Checkpoint Reconciliation, and No-Duplicate Resumption."""
import pytest
import os
import tempfile
from pathlib import Path
from app.adapters.sqlite_store import SQLiteStore
from app.adapters.ops_sandbox import OpsSandbox
from app.adapters.github_issues import GitHubIssueAdapter
from app.agents.factory import AgentFactory
from app.execution.orchestrator import MissionOrchestrator
from app.execution.reconciler import StartupReconciler
from app.domain.models import MissionStatus


@pytest.mark.asyncio
async def test_restart_resumes_without_duplicate_actions():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = str(Path(tmpdir) / "test_resume.db")

        # Session 1: Start mission, fail, execute Step 1
        store1 = SQLiteStore(db_path)
        sandbox1 = OpsSandbox()
        orch1 = MissionOrchestrator(store=store1, sandbox=sandbox1, use_gemini=False)

        mission_id = "mission_resume_test"
        orch1.seed_initial_mission(mission_id)
        await orch1.trigger_failure(mission_id)
        step1_res = await orch1.run_step(mission_id)

        assert step1_res["step"] == "FIRST_AWARD_EXECUTED"
        chk1 = store1.get_checkpoint(mission_id)
        assert len(chk1.completed_idempotency_keys) == 2
        initial_keys = list(chk1.completed_idempotency_keys)
        snapshot_after_step1 = sandbox1.get_state_snapshot()

        # SIMULATE CRASH & WORKER RESTART: Create brand new instances from the same database file
        store2 = SQLiteStore(db_path)
        sandbox2 = OpsSandbox()
        github2 = GitHubIssueAdapter(enabled=False)
        orch2 = MissionOrchestrator(
            store=store2,
            sandbox=sandbox2,
            github_adapter=github2,
            use_gemini=False,
        )

        # Run Startup Reconciler
        reconcile_result = orch2.reconciler.reconcile_mission(mission_id)
        assert reconcile_result["status"] == "RECONCILED"
        assert reconcile_result["completed_actions_count"] == 2
        assert reconcile_result["completed_idempotency_keys"] == initial_keys

        # Ensure sandbox2 reconstructed the exact snapshot from Session 1
        snapshot_reconstructed = sandbox2.get_state_snapshot()
        assert snapshot_reconstructed["current_revision"] == snapshot_after_step1["current_revision"]
        assert snapshot_reconstructed["last_good_revision"] == snapshot_after_step1["last_good_revision"]
        assert snapshot_reconstructed["active_optional_features"] == snapshot_after_step1["active_optional_features"]
        assert snapshot_reconstructed["repair_items_count"] == snapshot_after_step1["repair_items_count"]

        # Ensure sandbox2 now has cached receipts from session 1
        for key in initial_keys:
            assert key in sandbox2.executed_actions
            assert key in sandbox2.receipts

        # Re-running an action with an existing idempotency key produces no new mutation
        repeat_act = sandbox2.create_or_update_repair_item(
            award_id="award_repeat",
            actor_agent_id="repair",
            item_data={"title": "Fix regression in rev_v1.0.0"},
            idempotency_key=initial_keys[0],
        )
        assert repeat_act.idempotency_key == initial_keys[0]
        assert len(sandbox2.repair_work_items) == 1  # Exactly 1 item preserved, no duplicate item added

        # Resume Step 2 to completion
        step2_res = await orch2.run_step(mission_id)
        assert step2_res["step"] == "RECOVERY_VERIFIED_GREEN"

        final_mission = store2.get_mission(mission_id)
        assert final_mission.status == MissionStatus.GREEN
        assert final_mission.world_version == 9

        chk2 = store2.get_checkpoint(mission_id)
        assert len(chk2.completed_idempotency_keys) == 5
