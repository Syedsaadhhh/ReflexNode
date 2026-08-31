"""Auction coordinator: solicits bids from capability agents and invokes coalition solver."""
import asyncio
from typing import List, Dict, Any, Tuple, Optional
from app.domain.models import WorkPackage, Bid, Award, AgentCard, BidStatus
from app.agents.factory import AgentFactory
from app.broker.solver import CoalitionSelector, OrToolsCoalitionSelector


class AuctionHouse:
    """Coordinates auction rounds for work packages."""

    def __init__(self, agent_factory: AgentFactory, solver: CoalitionSelector = None):
        self.agent_factory = agent_factory
        self.solver = solver or OrToolsCoalitionSelector()

    def validate_bids(self, raw_bids: List[Bid], work_package: WorkPackage) -> List[Bid]:
        """Validates bids against agent availability, permissions, and world version."""
        validated_bids: List[Bid] = []
        cards = self.agent_factory.get_all_cards()

        for bid in raw_bids:
            card = cards.get(bid.agent_id)
            if not card or not card.available:
                bid.status = BidStatus.DECLINED
            elif bid.world_version != work_package.world_version:
                bid.status = BidStatus.REJECTED
                bid.rationale = f"World version mismatch ({bid.world_version} != {work_package.world_version})"
            else:
                # Sanitize offered capabilities against agent card allowlist
                sanitized_caps = [
                    c for c in bid.offered_capabilities if c in card.capabilities
                ]
                bid.offered_capabilities = sanitized_caps
            validated_bids.append(bid)
        return validated_bids

    async def run_auction(
        self,
        work_package: WorkPackage,
        use_gemini: bool = False,
        timeout_seconds: float = 45.0,
        provided_bids: Optional[List[Bid]] = None,
    ) -> Tuple[Award, List[Bid]]:
        """
        Solicits bids from all registered agents concurrently (or uses provided_bids),
        validates them against hard boundaries, and invokes the coalition solver.
        """
        if provided_bids is not None:
            raw_bids = provided_bids
        else:
            agents = list(self.agent_factory.agents.values())
            
            # Concurrent bid solicitation with micro-stagger for free-tier rate limit smoothing
            async def fetch_bid(idx: int, agent):
                if use_gemini and idx > 0:
                    await asyncio.sleep(idx * 0.2)
                try:
                    return await asyncio.wait_for(
                        agent.generate_bid(work_package, use_gemini=use_gemini),
                        timeout=timeout_seconds,
                    )
                except Exception as e:
                    # Agent timeout or exception -> automatic decline
                    return Bid(
                        work_package_id=work_package.id,
                        agent_id=agent.card.id,
                        offered_capabilities=[],
                        duration_minutes=agent.card.estimated_minutes,
                        cost=1.0,
                        risk=1.0,
                        rationale=f"Bid timed out or failed: {e}",
                        source="fallback_after_error",
                        model_id="",
                        world_version=work_package.world_version,
                        status=BidStatus.DECLINED,
                    )

            raw_bids = await asyncio.gather(*[fetch_bid(i, agent) for i, agent in enumerate(agents)])
        
        validated_bids = self.validate_bids(raw_bids, work_package)
        cards = self.agent_factory.get_all_cards()

        # Run solver
        award = self.solver.select_coalition(
            work_package=work_package,
            agent_cards=cards,
            bids=validated_bids,
        )

        return award, validated_bids
