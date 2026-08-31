"""Verification script for live Gemini capability-agent bidding."""
import asyncio
import sys
import os
import json
import time
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import GEMINI_API_KEY, GEMINI_MODEL, GEMINI_FALLBACK_MODEL
from app.metadata import PRODUCT_NAME, ENGINE_NAME, FRAMEWORK
from app.domain.models import WorkPackage, BidStatus
from app.agents.factory import AgentFactory
from app.agents.model_validator import is_gemini_35_or_newer
from app.broker.auction import AuctionHouse
from app.broker.solver import OrToolsCoalitionSelector


async def verify_live_gemini() -> bool:
    print("=======================================================")
    print(f"  {PRODUCT_NAME.upper()} — LIVE GEMINI BIDDING PROOF ")
    print("=======================================================")
    print(f"Framework            : {FRAMEWORK}")
    print(f"Primary Model Target : {GEMINI_MODEL}")
    print(f"Fallback Model Target: {GEMINI_FALLBACK_MODEL or '(disabled)'}")
    print(f"Key Configured       : {'Yes' if bool(GEMINI_API_KEY) else 'No'}\n")

    if not GEMINI_API_KEY:
        print("[BLOCKED] GEMINI_API_KEY is not set in environment.")
        return False

    if not is_gemini_35_or_newer(GEMINI_MODEL):
        print(f"[FAIL] Configured GEMINI_MODEL '{GEMINI_MODEL}' is below required Gemini 3.5+ generation.")
        return False

    factory = AgentFactory(
        google_api_key=GEMINI_API_KEY,
        model_name=GEMINI_MODEL,
        fallback_model_name=GEMINI_FALLBACK_MODEL,
    )
    auction = AuctionHouse(factory, OrToolsCoalitionSelector())

    wp = WorkPackage(
        mission_id="m_live_gemini_proof",
        trigger_event_id="e_live_test",
        required_capabilities=[
            "diagnose_failure",
            "map_threatened_commitments",
            "create_repair_work_item",
            "rollback_last_good",
            "run_smoke_check",
        ],
        deadline=1800.0,
        allowed_actions=[
            "create_or_update_repair_item",
            "rollback_last_good",
            "run_smoke_check",
        ],
        world_version=1,
    )

    print("[1/3] Concurrently soliciting bids from 4 Gemini agents...")
    t0 = time.time()
    award, bids = await auction.run_auction(wp, use_gemini=True, timeout_seconds=20.0)
    elapsed = time.time() - t0

    print(f"[2/3] Received {len(bids)} bids in {elapsed:.2f}s:\n")
    gemini_count = 0
    fallback_count = 0
    det_count = 0
    compliant_gemini_models = set()

    for b in bids:
        print(f"  - Agent: {b.agent_id.upper()}")
        print(f"    Status   : {b.status.value}")
        print(f"    Source   : {b.source}")
        print(f"    Model ID : {b.model_id or '(none)'}")
        print(f"    Offered  : {b.offered_capabilities}")
        print(f"    Duration : {b.duration_minutes}m, Risk: {b.risk}, Cost: {b.cost}")
        print(f"    Rationale: {b.rationale}\n")
        
        if b.source == "gemini" and is_gemini_35_or_newer(b.model_id):
            gemini_count += 1
            compliant_gemini_models.add(b.model_id)
        elif b.source == "fallback_after_error":
            fallback_count += 1
        else:
            det_count += 1

    print("[3/3] Consuming live bids with OR-Tools CP-SAT...")
    print(f"  Selected Coalition: {award.selected_agent_ids}")
    print(f"  Solver Status     : {award.constraint_evidence.get('status')}")
    print(f"  Objective Value   : {award.objective_value}")
    print(f"  Explanation       : {award.constraint_evidence.get('explanation')}")

    print("\n-------------------------------------------------------")
    print(f"Compliant Gemini 3.5+ Bids : {gemini_count}")
    print(f"Observed Compliant Models  : {list(compliant_gemini_models)}")
    print(f"Fallback Error Bids        : {fallback_count}")
    print(f"Deterministic Bids         : {det_count}")

    if gemini_count >= 2:
        print("[SUCCESS] Live Gemini capability-agent bidding PASSED.")
        return True
    else:
        print(f"[FAIL] Required >= 2 live Gemini bids with 3.5+ compliant models, but got {gemini_count}.")
        return False


if __name__ == "__main__":
    success = asyncio.run(verify_live_gemini())
    sys.exit(0 if success else 1)
