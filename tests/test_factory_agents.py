"""Tests for Capability Agents, Factory, Bid Sources, and Structured Gemini Bidding."""
import pytest
import asyncio
import time
from unittest.mock import MagicMock, patch
from app.domain.models import WorkPackage, Bid, BidStatus
from app.agents.factory import AgentFactory, CapabilityAgent, AgentBidResponse, load_agent_cards
from app.broker.auction import AuctionHouse
from app.broker.solver import OrToolsCoalitionSelector


def test_four_separate_agents_with_distinct_identity():
    factory = AgentFactory(google_api_key="")
    cards = factory.get_all_cards()
    
    assert len(cards) == 4
    assert set(cards.keys()) == {"investigator", "repair", "release", "scope"}
    
    # Verify each agent instance has unique session_id and boundary
    session_ids = set()
    for aid, agent in factory.agents.items():
        assert agent.session_id.startswith(f"sess_{aid}_")
        assert agent.session_id not in session_ids
        session_ids.add(agent.session_id)
        assert agent.card.name != ""
        assert len(agent.card.capabilities) > 0
        assert agent.card.id in agent._system_prompt


def test_bid_source_labeling():
    factory = AgentFactory(google_api_key="")
    wp = WorkPackage(
        mission_id="m_src",
        trigger_event_id="e_src",
        required_capabilities=["diagnose_failure"],
        deadline=1800.0,
        world_version=1,
    )
    
    agent = factory.get_agent("investigator")
    bid = agent.generate_bid_deterministic(wp)
    assert bid.source == "deterministic_test"
    
    # Fallback bid
    fallback_bid = agent.generate_bid_deterministic(wp, source="fallback_after_error")
    assert fallback_bid.source == "fallback_after_error"


@pytest.mark.asyncio
async def test_concurrent_gemini_calls_overlap():
    """Proves that multiple agent bid generations overlap in time using async execution."""
    factory = AgentFactory(google_api_key="mock_key", model_name="gemini-3.5-flash")
    
    # Mock genai client with a sleep simulating 0.2s network latency
    active_calls = 0
    max_concurrent = 0

    def fake_sync_call(prompt, target_model=""):
        nonlocal active_calls, max_concurrent
        active_calls += 1
        max_concurrent = max(max_concurrent, active_calls)
        time.sleep(0.4)
        active_calls -= 1
        return '{"can_fulfill": true, "offered_capabilities": ["diagnose_failure"], "duration_minutes": 2.0, "cost": 0.5, "risk": 0.05, "rationale": "Overlapping async call test"}'

    for agent in factory.agents.values():
        agent._genai_client = MagicMock()
        agent._call_gemini_sync = fake_sync_call

    auction = AuctionHouse(factory, OrToolsCoalitionSelector())
    wp = WorkPackage(
        mission_id="m_overlap",
        trigger_event_id="e_overlap",
        required_capabilities=["diagnose_failure", "create_repair_work_item", "rollback_last_good", "remove_optional_scope"],
        deadline=1800.0,
        world_version=1,
    )

    t0 = time.time()
    award, bids = await auction.run_auction(wp, use_gemini=True)
    t_elapsed = time.time() - t0

    assert max_concurrent >= 2, f"Expected concurrency >= 2, got {max_concurrent}"
    assert t_elapsed < 2.5, f"Expected total elapsed < 2.5s, got {t_elapsed:.2f}s"
    
    for b in bids:
        if b.status == BidStatus.SUBMITTED:
            assert b.source == "gemini"
            assert b.model_id == "gemini-3.5-flash"


@pytest.mark.asyncio
async def test_gemini_structured_output_parsing_and_boundary_filter():
    factory = AgentFactory(google_api_key="fake_key_for_test", model_name="gemini-3.5-flash")
    agent = factory.get_agent("repair")
    
    # Mock Gemini client response
    mock_genai_client = MagicMock()
    mock_response = MagicMock()
    mock_response.text = '{"can_fulfill": true, "offered_capabilities": ["create_repair_work_item", "deploy_to_prod"], "duration_minutes": 6.5, "cost": 2.5, "risk": 0.18, "rationale": "Direct hotfix synthesis ready"}'
    mock_genai_client.models.generate_content.return_value = mock_response
    agent._genai_client = mock_genai_client
    
    wp = WorkPackage(
        mission_id="m_llm",
        trigger_event_id="e_llm",
        required_capabilities=["create_repair_work_item", "deploy_to_prod"],
        deadline=1800.0,
        world_version=1,
    )
    
    bid = await agent.generate_bid(wp, use_gemini=True)
    
    assert bid.status == BidStatus.SUBMITTED
    assert bid.source == "gemini"
    assert bid.model_id == "gemini-3.5-flash"
    # Unauthorized 'deploy_to_prod' MUST be filtered out by deterministic security boundary
    assert bid.offered_capabilities == ["create_repair_work_item"]
    assert "deploy_to_prod" not in bid.offered_capabilities
    assert bid.duration_minutes == 6.5
    assert bid.cost == 2.5
    assert bid.risk == 0.18
    assert bid.rationale == "Direct hotfix synthesis ready"


@pytest.mark.asyncio
async def test_gemini_schema_repair_retry_and_fallback():
    factory = AgentFactory(google_api_key="fake_key_for_test", model_name="gemini-3.5-flash")
    agent = factory.get_agent("investigator")
    
    # Mock first call failing with malformed JSON, second retry succeeding
    call_count = 0
    def fake_retry_call(prompt, target_model=""):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return "NOT_VALID_JSON"
        return '{"can_fulfill": true, "offered_capabilities": ["diagnose_failure"], "duration_minutes": 2.0, "cost": 0.5, "risk": 0.05, "rationale": "Recovered on retry"}'

    agent._genai_client = MagicMock()
    agent._call_gemini_sync = fake_retry_call
    
    wp = WorkPackage(
        mission_id="m_retry",
        trigger_event_id="e_retry",
        required_capabilities=["diagnose_failure"],
        deadline=1800.0,
        world_version=1,
    )
    
    bid = await agent.generate_bid(wp, use_gemini=True)
    assert call_count == 2
    assert bid.status == BidStatus.SUBMITTED
    assert bid.source == "gemini"
    assert bid.model_id == "gemini-3.5-flash"
    assert "diagnose_failure" in bid.offered_capabilities
