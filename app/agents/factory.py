"""Configuration-driven Agent Factory creating four Gemini capability agents implemented with the Google GenAI SDK."""
import os
import json
import time
import uuid
import asyncio
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from pydantic import BaseModel, Field

from app.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GEMINI_FALLBACK_MODEL,
    BASE_DIR,
)
from app.metadata import (
    PRODUCT_NAME,
    ENGINE_NAME,
    DETECTOR_NAME,
    FRAMEWORK,
)
from app.domain.models import AgentCard, WorkPackage, Bid, BidStatus
from app.agents.model_validator import is_gemini_35_or_newer

# Load agent cards from configuration
CARDS_FILE = Path(__file__).parent / "cards.json"


def load_agent_cards() -> Dict[str, AgentCard]:
    if not CARDS_FILE.exists():
        raise FileNotFoundError(f"Agent cards configuration not found at {CARDS_FILE}")
    with open(CARDS_FILE, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return {card["id"]: AgentCard(**card) for card in raw}


class AgentBidResponse(BaseModel):
    """Typed Pydantic schema for Gemini structured output."""
    can_fulfill: bool = Field(description="True if agent can offer relevant capabilities for this work package")
    offered_capabilities: List[str] = Field(default_factory=list, description="Specific capabilities offered from agent's allowlist")
    duration_minutes: Optional[float] = Field(default=5.0, description="Estimated completion duration in minutes")
    cost: Optional[float] = Field(default=1.0, description="Estimated compute / operational cost")
    risk: Optional[float] = Field(default=0.1, description="Estimated risk factor between 0.0 and 1.0")
    rationale: str = Field(default="", description="Technical rationale for bid or decline")


class CapabilityAgent:
    """Individual Gemini capability agent instance with separate prompt, tools, session ID, and role boundary."""

    def __init__(
        self,
        card: AgentCard,
        google_api_key: str = GEMINI_API_KEY,
        model_name: str = GEMINI_MODEL,
        fallback_model_name: str = GEMINI_FALLBACK_MODEL,
    ):
        self.card = card
        self.google_api_key = google_api_key
        self.model_name = model_name or "gemini-3.5-flash"
        # Only accept fallback models that pass strict Gemini 3.5+ generation validation
        if fallback_model_name and is_gemini_35_or_newer(fallback_model_name):
            self.fallback_model_name = fallback_model_name
        else:
            self.fallback_model_name = ""
        self.effective_model = self.model_name
        self.session_id = f"sess_{card.id}_{uuid.uuid4().hex[:6]}"
        self._system_prompt = self._build_system_prompt()
        self._genai_client = None

        if self.google_api_key:
            try:
                from google import genai
                self._genai_client = genai.Client(api_key=self.google_api_key)
            except Exception:
                self._genai_client = None

    def _build_system_prompt(self) -> str:
        return f"""You are the {self.card.name} (ID: {self.card.id}) in {PRODUCT_NAME}'s {ENGINE_NAME} release-recovery system.
You are one of four independent Gemini capability agents implemented with the {FRAMEWORK}.
Your authorized capabilities are strictly limited to: {json.dumps(self.card.capabilities)}.
Your allowed tool scopes are: {json.dumps(self.card.tool_scopes)}.
Your role description: {self.card.description}

Boundary Rules:
1. You may ONLY offer capabilities from your authorized capability list.
2. If the work package required capabilities do not intersect with your capabilities, return can_fulfill=False and decline.
3. You must provide a concise technical rationale explaining why your capability helps resolve the specific failure.
4. Never attempt actions outside your tool scopes."""

    def generate_bid_deterministic(self, work_package: WorkPackage, source: str = "deterministic_test") -> Bid:
        """Deterministic bid generation used for testing and baseline execution."""
        if not self.card.available:
            return Bid(
                work_package_id=work_package.id,
                agent_id=self.card.id,
                offered_capabilities=[],
                duration_minutes=self.card.estimated_minutes,
                cost=1.0,
                risk=1.0,
                rationale=f"Agent {self.card.name} is unavailable.",
                source=source,
                model_id="",
                world_version=work_package.world_version,
                status=BidStatus.DECLINED,
            )

        matching_caps = [
            c for c in self.card.capabilities if c in work_package.required_capabilities
        ]

        if not matching_caps:
            return Bid(
                work_package_id=work_package.id,
                agent_id=self.card.id,
                offered_capabilities=[],
                duration_minutes=self.card.estimated_minutes,
                cost=1.0,
                risk=self.card.risk,
                rationale=f"No matching capability for required set: {work_package.required_capabilities}",
                source=source,
                model_id="",
                world_version=work_package.world_version,
                status=BidStatus.DECLINED,
            )

        if self.card.id == "investigator":
            cost = 0.5
            risk = 0.05
            rationale = "Investigator can map threatened release commitments and analyze failure telemetry."
        elif self.card.id == "repair":
            cost = 3.0
            risk = 0.20
            rationale = "Repair can synthesize a hotfix work item to patch deployment regression."
        elif self.card.id == "release":
            cost = 1.5
            risk = 0.10
            rationale = "Release can safely rollback to last-good revision and execute smoke check predicates."
        elif self.card.id == "scope":
            cost = 2.0
            risk = 0.15
            rationale = "Scope can de-scope optional features to satisfy strict deadline predicates."
        else:
            cost = 1.0
            risk = self.card.risk
            rationale = f"{self.card.name} ready to execute {matching_caps}."

        return Bid(
            work_package_id=work_package.id,
            agent_id=self.card.id,
            offered_capabilities=matching_caps,
            duration_minutes=self.card.estimated_minutes,
            cost=cost,
            risk=risk,
            rationale=rationale,
            source=source,
            model_id="",
            world_version=work_package.world_version,
            status=BidStatus.SUBMITTED,
        )

    def _call_gemini_sync(self, prompt: str, target_model: str = "") -> str:
        """Helper to invoke Gemini generate_content synchronously."""
        model = target_model or self.model_name
        from google.genai import types
        response = self._genai_client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=self._system_prompt,
                response_mime_type="application/json",
                response_schema=AgentBidResponse,
                temperature=0.1,
            ),
        )
        return response.text

    async def _execute_with_model_fallback(self, prompt: str) -> Tuple[Optional[AgentBidResponse], str]:
        """
        Attempts primary model first. If transient 429/5xx errors occur, retries with exponential backoff.
        If model access/quota/billing error occurs, falls back only if an explicitly configured 3.5+ model is present.
        Includes 1 schema-repair attempt per model.
        Never falls back to a model below Gemini 3.5.
        """
        # Ensure only validated Gemini 3.5+ models are in candidate list
        models_to_try = []
        if is_gemini_35_or_newer(self.model_name):
            models_to_try.append(self.model_name)
        if self.fallback_model_name and self.fallback_model_name != self.model_name:
            if is_gemini_35_or_newer(self.fallback_model_name):
                models_to_try.append(self.fallback_model_name)

        if not models_to_try:
            return None, ""

        for model_candidate in models_to_try:
            for attempt in range(3):
                try:
                    try:
                        raw_text = await asyncio.to_thread(self._call_gemini_sync, prompt, model_candidate)
                    except TypeError:
                        raw_text = await asyncio.to_thread(self._call_gemini_sync, prompt)

                    parsed = AgentBidResponse.model_validate_json(raw_text)
                    self.effective_model = model_candidate
                    return parsed, model_candidate
                except Exception as e:
                    err_str = str(e).lower()
                    is_transient = any(k in err_str for k in ["429", "500", "503", "unavailable", "rate_limit", "resource_exhausted"])
                    is_access_or_quota = any(k in err_str for k in ["not_found", "quota", "permission_denied", "access", "billing"])

                    if is_transient and attempt < 2:
                        await asyncio.sleep(0.4 * (2 ** attempt))
                        continue

                    if not is_access_or_quota and not is_transient:
                        try:
                            retry_prompt = prompt + "\n\nCRITICAL: Return valid JSON strictly adhering to schema."
                            try:
                                raw_text = await asyncio.to_thread(self._call_gemini_sync, retry_prompt, model_candidate)
                            except TypeError:
                                raw_text = await asyncio.to_thread(self._call_gemini_sync, retry_prompt)
                            parsed = AgentBidResponse.model_validate_json(raw_text)
                            self.effective_model = model_candidate
                            return parsed, model_candidate
                        except Exception:
                            pass
                        break

                    if is_access_or_quota:
                        break

        return None, self.model_name

    async def generate_bid(self, work_package: WorkPackage, use_gemini: bool = True) -> Bid:
        """
        Generates a typed Bid using Google GenAI SDK.
        Uses asyncio.to_thread for true asynchronous concurrency, implements model fallback,
        and labels the bid source and effective model_id accurately.
        """
        if not self.card.available:
            return self.generate_bid_deterministic(work_package, source="deterministic_test")

        if not use_gemini or not self._genai_client or not is_gemini_35_or_newer(self.model_name):
            return self.generate_bid_deterministic(work_package, source="deterministic_test")

        prompt = f"""Work Package:
- ID: {work_package.id}
- Trigger Event: {work_package.trigger_event_id}
- Required Capabilities: {json.dumps(work_package.required_capabilities)}
- World Version: {work_package.world_version}

As {self.card.name}, evaluate if you can fulfill any required capabilities. Return structured JSON."""

        parsed, used_model = await self._execute_with_model_fallback(prompt)
        
        # If call failed or used model is not compliant 3.5+, mark as fallback_after_error
        if parsed is None or not is_gemini_35_or_newer(used_model):
            return self.generate_bid_deterministic(work_package, source="fallback_after_error")

        authorized_offered = [
            c for c in parsed.offered_capabilities
            if c in self.card.capabilities and c in work_package.required_capabilities
        ]

        duration = parsed.duration_minutes if parsed.duration_minutes is not None else self.card.estimated_minutes
        cost = parsed.cost if parsed.cost is not None else 1.0
        risk = parsed.risk if parsed.risk is not None else self.card.risk

        if not parsed.can_fulfill or not authorized_offered:
            return Bid(
                work_package_id=work_package.id,
                agent_id=self.card.id,
                offered_capabilities=[],
                duration_minutes=duration,
                cost=cost,
                risk=risk,
                rationale=parsed.rationale or "Agent declined by Gemini policy evaluation.",
                source="gemini",
                model_id=used_model,
                world_version=work_package.world_version,
                status=BidStatus.DECLINED,
            )

        return Bid(
            work_package_id=work_package.id,
            agent_id=self.card.id,
            offered_capabilities=authorized_offered,
            duration_minutes=duration,
            cost=cost,
            risk=risk,
            rationale=parsed.rationale or f"Gemini bid for {self.card.name}",
            source="gemini",
            model_id=used_model,
            world_version=work_package.world_version,
            status=BidStatus.SUBMITTED,
        )


class AgentFactory:
    """Factory creating and managing four Gemini capability agents implemented with the Google GenAI SDK."""

    def __init__(
        self,
        google_api_key: str = GEMINI_API_KEY,
        model_name: str = GEMINI_MODEL,
        fallback_model_name: str = GEMINI_FALLBACK_MODEL,
    ):
        self.cards = load_agent_cards()
        self.google_api_key = google_api_key
        self.model_name = model_name or "gemini-3.5-flash"
        self.fallback_model_name = fallback_model_name if (fallback_model_name and is_gemini_35_or_newer(fallback_model_name)) else ""
        self.agents: Dict[str, CapabilityAgent] = {
            aid: CapabilityAgent(
                card,
                google_api_key=self.google_api_key,
                model_name=self.model_name,
                fallback_model_name=self.fallback_model_name,
            )
            for aid, card in self.cards.items()
        }

    def get_agent(self, agent_id: str) -> Optional[CapabilityAgent]:
        return self.agents.get(agent_id)

    def set_agent_availability(self, agent_id: str, available: bool) -> None:
        if agent_id in self.cards:
            self.cards[agent_id].available = available
            self.agents[agent_id].card.available = available

    def get_all_cards(self) -> Dict[str, AgentCard]:
        return {aid: agent.card.model_copy() for aid, agent in self.agents.items()}
