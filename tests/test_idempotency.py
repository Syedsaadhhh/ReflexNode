"""Tests for Action Idempotency, Receipts, and GitHub Issue Adapter."""
import pytest
from app.adapters.ops_sandbox import OpsSandbox
from app.adapters.github_issues import GitHubIssueAdapter
from app.domain.models import ActionStatus


def test_sandbox_action_idempotency():
    sandbox = OpsSandbox()
    
    # 1. First execution
    action1 = sandbox.remove_optional_feature(
        award_id="award_1",
        actor_agent_id="scope",
        feature_name="advanced_analytics_v2",
        idempotency_key="idemp_scope_test_01",
    )
    
    assert action1.status == ActionStatus.COMPLETED
    assert "advanced_analytics_v2" not in sandbox.active_optional_features
    receipt1 = action1.receipt
    assert receipt1["status"] == "SUCCESS"
    
    # 2. Second execution with SAME idempotency key
    action2 = sandbox.remove_optional_feature(
        award_id="award_1",
        actor_agent_id="scope",
        feature_name="advanced_analytics_v2",
        idempotency_key="idemp_scope_test_01",
    )
    
    assert action2.idempotency_key == action1.idempotency_key
    assert action2.receipt["receipt_id"] == receipt1["receipt_id"]
    # Verify no second mutation occurred
    assert len(sandbox.executed_actions) == 1


def test_github_adapter_idempotency_and_marker():
    adapter = GitHubIssueAdapter(enabled=False)
    
    # First call
    act1 = adapter.create_or_update_recovery_issue(
        mission_id="mission_100",
        award_id="award_100",
        actor_agent_id="investigator",
        title="Incident Mitigation",
        body="Recovery in progress",
        idempotency_key="idemp_gh_100",
    )
    
    assert act1.status == ActionStatus.COMPLETED
    assert "<!-- fallback-assembly-mission:mission_100 -->" in act1.receipt["mission_marker"]
    assert "Controlled sandbox — GitHub write disabled" in act1.receipt["status"]
    
    # Second call with same idempotency key
    act2 = adapter.create_or_update_recovery_issue(
        mission_id="mission_100",
        award_id="award_100",
        actor_agent_id="investigator",
        title="Incident Mitigation",
        body="Recovery in progress",
        idempotency_key="idemp_gh_100",
    )
    
    assert act2.receipt["receipt_id"] == act1.receipt["receipt_id"]
    assert len(adapter._mock_issues) == 1
