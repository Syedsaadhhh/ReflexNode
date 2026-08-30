"""Tests for OR-Tools CP-SAT Coalition Solver."""
import pytest
from app.domain.models import WorkPackage, Bid, AgentCard, AwardStatus, BidStatus
from app.broker.solver import OrToolsCoalitionSelector
from app.agents.factory import load_agent_cards


def test_required_capabilities_covered():
    cards = load_agent_cards()
    solver = OrToolsCoalitionSelector()
    
    wp = WorkPackage(
        mission_id="m1",
        trigger_event_id="e1",
        required_capabilities=["diagnose_failure", "rollback_last_good", "run_smoke_check"],
        deadline=1800.0,
        allowed_actions=["rollback_last_good", "run_smoke_check"],
        world_version=1,
    )
    
    bids = [
        Bid(work_package_id=wp.id, agent_id="investigator", offered_capabilities=["diagnose_failure"], world_version=1),
        Bid(work_package_id=wp.id, agent_id="release", offered_capabilities=["rollback_last_good", "run_smoke_check"], world_version=1),
        Bid(work_package_id=wp.id, agent_id="scope", offered_capabilities=["remove_optional_scope"], world_version=1),
    ]
    
    award = solver.select_coalition(wp, cards, bids)
    assert award.status == AwardStatus.PROPOSED
    assert "investigator" in award.selected_agent_ids
    assert "release" in award.selected_agent_ids
    for cap in wp.required_capabilities:
        assert cap in award.covered_capabilities


def test_unavailable_agent_cannot_win():
    cards = load_agent_cards()
    cards["repair"].available = False
    solver = OrToolsCoalitionSelector()
    
    wp = WorkPackage(
        mission_id="m1",
        trigger_event_id="e1",
        required_capabilities=["create_repair_work_item"],
        deadline=1800.0,
        allowed_actions=["create_or_update_repair_item"],
        world_version=1,
    )
    
    bids = [
        Bid(work_package_id=wp.id, agent_id="repair", offered_capabilities=["create_repair_work_item"], world_version=1),
    ]
    
    award = solver.select_coalition(wp, cards, bids)
    assert award.status == AwardStatus.FAILED
    assert "repair" not in award.selected_agent_ids


def test_permission_mismatch_rejects_unauthorized_bid():
    cards = load_agent_cards()
    solver = OrToolsCoalitionSelector()
    
    wp = WorkPackage(
        mission_id="m1",
        trigger_event_id="e1",
        required_capabilities=["rollback_last_good"],
        deadline=1800.0,
        allowed_actions=["rollback_last_good"],
        world_version=1,
    )
    
    # Scope agent attempts to offer rollback_last_good (which is NOT in its card capabilities)
    bids = [
        Bid(work_package_id=wp.id, agent_id="scope", offered_capabilities=["rollback_last_good"], world_version=1),
    ]
    
    award = solver.select_coalition(wp, cards, bids)
    assert award.status == AwardStatus.FAILED
    assert "scope" not in award.selected_agent_ids


def test_deterministic_award_consistency():
    cards = load_agent_cards()
    solver = OrToolsCoalitionSelector()
    
    wp = WorkPackage(
        mission_id="m1",
        trigger_event_id="e1",
        required_capabilities=["diagnose_failure", "create_repair_work_item", "rollback_last_good", "run_smoke_check"],
        deadline=1800.0,
        allowed_actions=["create_or_update_repair_item", "rollback_last_good", "run_smoke_check"],
        world_version=1,
    )
    
    bids = [
        Bid(work_package_id=wp.id, agent_id="investigator", offered_capabilities=["diagnose_failure"], world_version=1, risk=0.05, cost=0.5),
        Bid(work_package_id=wp.id, agent_id="repair", offered_capabilities=["create_repair_work_item"], world_version=1, risk=0.2, cost=3.0),
        Bid(work_package_id=wp.id, agent_id="release", offered_capabilities=["rollback_last_good", "run_smoke_check"], world_version=1, risk=0.1, cost=1.5),
        Bid(work_package_id=wp.id, agent_id="scope", offered_capabilities=["remove_optional_scope"], world_version=1, risk=0.15, cost=2.0),
    ]
    
    award1 = solver.select_coalition(wp, cards, bids)
    award2 = solver.select_coalition(wp, cards, bids)
    
    assert sorted(award1.selected_agent_ids) == sorted(award2.selected_agent_ids)
    assert award1.objective_value == award2.objective_value


def test_availability_change_produces_different_award():
    cards = load_agent_cards()
    solver = OrToolsCoalitionSelector()
    
    # WP 1 with all agents available
    wp1 = WorkPackage(
        mission_id="m1",
        trigger_event_id="e1",
        required_capabilities=["diagnose_failure", "create_repair_work_item", "run_smoke_check"],
        deadline=1800.0,
        allowed_actions=[],
        world_version=1,
    )
    bids1 = [
        Bid(work_package_id=wp1.id, agent_id="investigator", offered_capabilities=["diagnose_failure"], world_version=1),
        Bid(work_package_id=wp1.id, agent_id="repair", offered_capabilities=["create_repair_work_item"], world_version=1),
        Bid(work_package_id=wp1.id, agent_id="release", offered_capabilities=["run_smoke_check"], world_version=1),
    ]
    award1 = solver.select_coalition(wp1, cards, bids1)
    assert sorted(award1.selected_agent_ids) == ["investigator", "release", "repair"]
    
    # Now repair becomes unavailable and recovery requires de-scoping + rollback
    cards["repair"].available = False
    wp2 = WorkPackage(
        mission_id="m1",
        trigger_event_id="e2",
        required_capabilities=["diagnose_failure", "remove_optional_scope", "rollback_last_good", "run_smoke_check"],
        deadline=1800.0,
        allowed_actions=[],
        world_version=2,
    )
    bids2 = [
        Bid(work_package_id=wp2.id, agent_id="investigator", offered_capabilities=["diagnose_failure"], world_version=2),
        Bid(work_package_id=wp2.id, agent_id="repair", offered_capabilities=["create_repair_work_item"], world_version=2),
        Bid(work_package_id=wp2.id, agent_id="scope", offered_capabilities=["remove_optional_scope"], world_version=2),
        Bid(work_package_id=wp2.id, agent_id="release", offered_capabilities=["rollback_last_good", "run_smoke_check"], world_version=2),
    ]
    award2 = solver.select_coalition(wp2, cards, bids2)
    assert sorted(award2.selected_agent_ids) == ["investigator", "release", "scope"]
    assert "repair" not in award2.selected_agent_ids
