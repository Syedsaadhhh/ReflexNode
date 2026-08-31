"""Mission Execution Orchestrator driving the autonomous recovery lifecycle."""
import asyncio
import time
import uuid
from typing import Dict, Any, List, Optional, Tuple, Callable

from app.domain.models import (
    Mission,
    MissionStatus,
    WorkPackage,
    Bid,
    Award,
    AwardStatus,
    Action,
    ActionStatus,
    Event,
    Checkpoint,
)
from app.domain.state_machine import transition_mission, transition_award, StaleWorldVersionError
from app.agents.factory import AgentFactory
from app.broker.auction import AuctionHouse
from app.broker.solver import OrToolsCoalitionSelector
from app.adapters.sqlite_store import SQLiteStore
from app.adapters.local_events import EventTransport, LocalEventTransport
from app.adapters.ops_sandbox import OpsSandbox
from app.adapters.github_issues import GitHubIssueAdapter
from app.execution.policy import ExecutionPolicy, PolicyViolationError
from app.execution.reconciler import StartupReconciler


class MissionOrchestrator:
    """Orchestrates mission lifecycle, auctions, executions, re-awards, and verification."""

    def __init__(
        self,
        store: Any,
        transport: EventTransport = None,
        agent_factory: AgentFactory = None,
        sandbox: OpsSandbox = None,
        github_adapter: GitHubIssueAdapter = None,
        use_gemini: bool = False,
    ):
        self.store = store
        self.transport = transport or LocalEventTransport()
        self.agent_factory = agent_factory or AgentFactory()
        self.sandbox = sandbox or OpsSandbox()
        self.github_adapter = github_adapter or GitHubIssueAdapter()
        self.auction_house = AuctionHouse(self.agent_factory, OrToolsCoalitionSelector())
        self.reconciler = StartupReconciler(self.store, self.sandbox)
        self.use_gemini = use_gemini
        self.active_mission_id: Optional[str] = None
        self.current_award: Optional[Award] = None
        self.trace_id: str = f"trc_{uuid.uuid4().hex[:8]}"

    def seed_initial_mission(self, mission_id: str = "mission_seeded_001") -> Mission:
        """Seeds or resets the standard demo mission in GREEN state."""
        self.active_mission_id = mission_id
        self.current_award = None
        self.trace_id = f"trc_{uuid.uuid4().hex[:8]}"
        self.sandbox.reset()
        
        # Reset agent availability
        for aid in ["investigator", "repair", "release", "scope"]:
            self.agent_factory.set_agent_availability(aid, True)

        mission = Mission(
            id=mission_id,
            deadline=time.time() + 1800.0,  # 30 minute deadline
            status=MissionStatus.GREEN,
            world_version=1,
            required_predicates=["smoke_check_passed", "critical_api_operational"],
            optional_features=["advanced_analytics_v2"],
            current_revision="rev_v1.0.0_broken",
            last_good_revision="rev_v0.9.9",
        )
        self.store.save_mission(mission)
        
        # Save initial checkpoint
        checkpoint = Checkpoint(
            mission_id=mission.id,
            last_event_id="",
            pending_action_ids=[],
            completed_idempotency_keys=[],
            updated_at=time.time(),
        )
        self.store.save_checkpoint(checkpoint)
        return mission

    async def emit_event(self, event: Event) -> None:
        self.store.append_event(event)
        await self.transport.publish(event)

    async def transition_mission_with_cas(
        self,
        mission: Mission,
        new_status: MissionStatus,
        reason: str = "",
        extra_payload: Optional[Dict[str, Any]] = None,
        max_retries: int = 3,
    ) -> Tuple[Mission, Event]:
        """
        Transitions a mission using state machine validation and atomic Compare-And-Swap (CAS).
        Retains previous world version, applies transition, calls compare_and_swap,
        and emits the event only after CAS succeeds.
        On conflict, reloads from store and retries up to max_retries, or fails closed.
        """
        current_mission = mission
        for attempt in range(max_retries):
            prev_version = current_mission.world_version
            updated_mission, event = transition_mission(
                mission=current_mission,
                new_status=new_status,
                trace_id=self.trace_id,
                reason=reason,
                payload=extra_payload,
            )
            cas_success = self.store.compare_and_swap(updated_mission, expected_version=prev_version)
            if cas_success:
                await self.emit_event(event)
                return updated_mission, event

            # Conflict detected - reload latest state
            latest = self.store.get_mission(current_mission.id)
            if not latest:
                break
            current_mission = latest

        # Conflict failed closed
        conflict_evt = Event(
            type="STALE_STATE_CONFLICT",
            mission_id=mission.id,
            payload={
                "attempted_from_version": mission.world_version,
                "attempted_status": new_status.value,
                "reason": "CAS atomic update conflict; state was modified concurrently.",
            },
            trace_id=self.trace_id,
        )
        await self.emit_event(conflict_evt)
        raise StaleWorldVersionError(
            f"CAS atomic update failed for mission {mission.id} from v{mission.world_version} to {new_status.value}."
        )

    async def trigger_failure(self, mission_id: str, trigger_reason: str = "Deployment regression detected in rev_v1.0.0") -> Event:
        """Injects failure event and transitions mission to THREATENED using CAS."""
        mission = self.store.get_mission(mission_id)
        if not mission:
            raise ValueError(f"Mission {mission_id} not found")

        updated_mission, event = await self.transition_mission_with_cas(
            mission=mission,
            new_status=MissionStatus.THREATENED,
            reason=trigger_reason,
            extra_payload={"failure_type": "DEPLOYMENT_REGRESSION", "current_revision": mission.current_revision},
        )
        return event

    async def run_step(self, mission_id: str) -> Dict[str, Any]:
        """
        Advances the mission state machine by one autonomous cycle using atomic CAS.
        """
        mission = self.store.get_mission(mission_id)
        if not mission:
            return {"error": "Mission not found"}

        if mission.status == MissionStatus.THREATENED:
            # 1. Transition THREATENED -> AUCTIONING via CAS
            mission, evt = await self.transition_mission_with_cas(
                mission=mission,
                new_status=MissionStatus.AUCTIONING,
                reason="Soliciting recovery bids from capability agents",
            )

            # Create WorkPackage 1 (direct repair prioritized)
            wp1 = WorkPackage(
                mission_id=mission.id,
                trigger_event_id=evt.id,
                required_capabilities=[
                    "diagnose_failure",
                    "map_threatened_commitments",
                    "create_repair_work_item",
                    "rollback_last_good",
                    "run_smoke_check",
                ],
                deadline=mission.deadline,
                allowed_actions=[
                    "create_or_update_repair_item",
                    "rollback_last_good",
                    "run_smoke_check",
                    "create_or_update_recovery_issue",
                ],
                world_version=mission.world_version,
            )

            # Run Auction 1
            award, bids = await self.auction_house.run_auction(
                work_package=wp1,
                use_gemini=self.use_gemini,
            )

            # Emit bid events
            for b in bids:
                await self.emit_event(Event(
                    type=f"BID_{b.status.value}",
                    mission_id=mission.id,
                    payload={"agent_id": b.agent_id, "offered": b.offered_capabilities, "risk": b.risk, "rationale": b.rationale, "source": b.source, "model_id": b.model_id},
                    trace_id=self.trace_id,
                ))

            # If solver returned FAILED / Infeasible, transition to FAILED and return
            if award.status == AwardStatus.FAILED or not award.selected_agent_ids or award.constraint_evidence.get("status") != "OPTIMAL":
                mission, fail_evt = await self.transition_mission_with_cas(
                    mission=mission,
                    new_status=MissionStatus.FAILED,
                    reason=f"Auction 1 solver failed: {award.constraint_evidence.get('explanation', 'No feasible coalition covers required capabilities')}",
                    extra_payload={"missing_capabilities": award.constraint_evidence.get("missing_capabilities", wp1.required_capabilities)},
                )
                await self.emit_event(Event(
                    type="AUCTION_INFEASIBLE",
                    mission_id=mission.id,
                    payload={"work_package_id": wp1.id, "evidence": award.constraint_evidence},
                    trace_id=self.trace_id,
                ))
                return {
                    "step": "AUCTION_FAILED",
                    "status": "AUCTION_FAILED",
                    "reason": "No feasible coalition covers required capabilities",
                    "evidence": award.constraint_evidence,
                    "award": award.model_dump(),
                }

            # Emit award event
            await self.emit_event(Event(
                type="AWARD_PROPOSED",
                mission_id=mission.id,
                payload={
                    "award_id": award.id,
                    "selected_agents": award.selected_agent_ids,
                    "covered_capabilities": award.covered_capabilities,
                    "evidence": award.constraint_evidence,
                },
                trace_id=self.trace_id,
            ))

            # Commit Award 1
            award, award_evt = transition_award(
                award=award,
                new_status=AwardStatus.COMMITTED,
                trace_id=self.trace_id,
                mission_id=mission.id,
                reason="OR-Tools solver selected optimal coalition",
            )
            await self.emit_event(award_evt)

            # Transition Award to EXECUTING
            award, award_exec_evt = transition_award(
                award=award,
                new_status=AwardStatus.EXECUTING,
                trace_id=self.trace_id,
                mission_id=mission.id,
                reason="Award executing active recovery crew actions.",
            )
            self.current_award = award
            await self.emit_event(award_exec_evt)

            # Transition Mission AUCTIONING -> EXECUTING via CAS
            mission, exec_evt = await self.transition_mission_with_cas(
                mission=mission,
                new_status=MissionStatus.EXECUTING,
                reason="Coalition committed. Initiating recovery actions.",
                extra_payload={"award_id": award.id, "selected_agents": award.selected_agent_ids},
            )

            # Synchronize award world version to active mission world version
            award.world_version = mission.world_version
            self.current_award = award

            # Validate Action 1 with Execution Policy
            actor_repair = "repair" if "repair" in award.selected_agent_ids else award.selected_agent_ids[0]
            ExecutionPolicy.validate_action_eligibility(
                award=self.current_award,
                actor_agent_id=actor_repair,
                tool_name="create_or_update_repair_item",
                agent_card=self.agent_factory.cards[actor_repair],
                allowed_actions=wp1.allowed_actions,
                mission_world_version=mission.world_version,
            )

            # Execute Action 1: Create repair work item
            repair_action = self.sandbox.create_or_update_repair_item(
                award_id=award.id,
                actor_agent_id=actor_repair,
                item_data={"title": "Fix regression in rev_v1.0.0", "severity": "CRITICAL"},
                idempotency_key=f"idemp_repair_item_{mission.id}_{award.id}",
            )
            repair_action.receipt["policy_decision"] = "AUTHORIZED"
            repair_action.receipt["mission_world_version"] = mission.world_version
            self.store.save_action(repair_action)
            await self.emit_event(Event(
                type="ACTION_COMPLETED",
                mission_id=mission.id,
                payload={"tool": repair_action.tool, "actor": repair_action.actor_agent_id, "receipt": repair_action.receipt},
                trace_id=self.trace_id,
            ))

            # Validate GitHub status issue action with Execution Policy
            ExecutionPolicy.validate_action_eligibility(
                award=self.current_award,
                actor_agent_id=actor_repair,
                tool_name="create_or_update_recovery_issue",
                agent_card=self.agent_factory.cards[actor_repair],
                allowed_actions=wp1.allowed_actions,
                mission_world_version=mission.world_version,
            )

            # Execute GitHub status issue update
            gh_action = self.github_adapter.create_or_update_recovery_issue(
                mission_id=mission.id,
                award_id=award.id,
                actor_agent_id=actor_repair,
                title=f"[Recovery] Incident Mitigation for Mission {mission.id}",
                body=f"Automated recovery initiated. Coalition: {', '.join(award.selected_agent_ids)}.\nRepair active.",
                idempotency_key=f"idemp_gh_issue_{mission.id}",
            )
            gh_action.receipt["policy_decision"] = "AUTHORIZED"
            gh_action.receipt["mission_world_version"] = mission.world_version
            self.store.save_action(gh_action)
            await self.emit_event(Event(
                type="ACTION_COMPLETED",
                mission_id=mission.id,
                payload={"tool": gh_action.tool, "actor": gh_action.actor_agent_id, "receipt": gh_action.receipt},
                trace_id=self.trace_id,
            ))

            # Update Checkpoint
            chk = self.store.get_checkpoint(mission.id) or Checkpoint(mission_id=mission.id)
            chk.completed_idempotency_keys.extend([repair_action.idempotency_key, gh_action.idempotency_key])
            self.store.save_checkpoint(chk)

            return {
                "step": "FIRST_AWARD_EXECUTED",
                "award": award.model_dump(),
                "selected_agents": award.selected_agent_ids,
                "world_version": mission.world_version,
            }

        elif mission.status == MissionStatus.EXECUTING:
            # World-state event occurs: Repair agent fails
            self.agent_factory.set_agent_availability("repair", False)
            unavail_evt = Event(
                type="AGENT_UNAVAILABLE",
                mission_id=mission.id,
                payload={"agent_id": "repair", "reason": "Repair agent crashed / container OOMKilled"},
                trace_id=self.trace_id,
            )
            await self.emit_event(unavail_evt)

            # Invalidate Award 1 -> STALE
            if self.current_award:
                award1_stale, a1_stale_evt = transition_award(
                    award=self.current_award,
                    new_status=AwardStatus.STALE,
                    trace_id=self.trace_id,
                    mission_id=mission.id,
                    reason="Active coalition member 'repair' became unavailable.",
                )
                self.current_award = award1_stale
                await self.emit_event(a1_stale_evt)

            # Transition Mission to STALE -> REAUCTIONING via CAS
            mission, stale_evt = await self.transition_mission_with_cas(
                mission=mission,
                new_status=MissionStatus.STALE,
                reason="Active coalition member 'repair' became unavailable.",
            )

            mission, reauc_evt = await self.transition_mission_with_cas(
                mission=mission,
                new_status=MissionStatus.REAUCTIONING,
                reason="Re-auctioning recovery work package with updated agent availability.",
            )

            # WorkPackage 2: Recovery via Scope reduction + Rollback
            wp2 = WorkPackage(
                mission_id=mission.id,
                trigger_event_id=unavail_evt.id,
                required_capabilities=[
                    "diagnose_failure",
                    "map_threatened_commitments",
                    "remove_optional_scope",
                    "rollback_last_good",
                    "run_smoke_check",
                ],
                deadline=mission.deadline,
                allowed_actions=[
                    "remove_optional_feature",
                    "rollback_last_good",
                    "run_smoke_check",
                    "create_or_update_recovery_issue",
                ],
                world_version=mission.world_version,
            )

            # Run Auction 2
            award2, bids2 = await self.auction_house.run_auction(
                work_package=wp2,
                use_gemini=self.use_gemini,
            )

            # Emit bid events
            for b in bids2:
                await self.emit_event(Event(
                    type=f"BID_{b.status.value}",
                    mission_id=mission.id,
                    payload={"agent_id": b.agent_id, "offered": b.offered_capabilities, "risk": b.risk, "rationale": b.rationale, "source": b.source, "model_id": b.model_id},
                    trace_id=self.trace_id,
                ))

            # If solver returned FAILED / Infeasible, transition to FAILED and return
            if award2.status == AwardStatus.FAILED or not award2.selected_agent_ids or award2.constraint_evidence.get("status") != "OPTIMAL":
                mission, fail_evt = await self.transition_mission_with_cas(
                    mission=mission,
                    new_status=MissionStatus.FAILED,
                    reason=f"Re-auction solver failed: {award2.constraint_evidence.get('explanation', 'No feasible coalition covers required capabilities')}",
                    extra_payload={"missing_capabilities": award2.constraint_evidence.get("missing_capabilities", wp2.required_capabilities)},
                )
                await self.emit_event(Event(
                    type="AUCTION_INFEASIBLE",
                    mission_id=mission.id,
                    payload={"work_package_id": wp2.id, "evidence": award2.constraint_evidence},
                    trace_id=self.trace_id,
                ))
                return {
                    "step": "REAUCTION_FAILED",
                    "status": "REAUCTION_FAILED",
                    "reason": "No feasible coalition covers required capabilities",
                    "evidence": award2.constraint_evidence,
                    "award": award2.model_dump(),
                }

            # Emit award 2 event
            await self.emit_event(Event(
                type="AWARD_PROPOSED",
                mission_id=mission.id,
                payload={
                    "award_id": award2.id,
                    "selected_agents": award2.selected_agent_ids,
                    "covered_capabilities": award2.covered_capabilities,
                    "evidence": award2.constraint_evidence,
                },
                trace_id=self.trace_id,
            ))

            # Commit Award 2
            award2, a2_commit_evt = transition_award(
                award=award2,
                new_status=AwardStatus.COMMITTED,
                trace_id=self.trace_id,
                mission_id=mission.id,
                reason="Second coalition committed: Scope Agent + Release Agent + Investigator.",
            )
            await self.emit_event(a2_commit_evt)

            # Transition Award 2 to EXECUTING
            award2, a2_exec_evt = transition_award(
                award=award2,
                new_status=AwardStatus.EXECUTING,
                trace_id=self.trace_id,
                mission_id=mission.id,
                reason="Executing second coalition actions.",
            )
            self.current_award = award2
            await self.emit_event(a2_exec_evt)

            # Transition Mission REAUCTIONING -> EXECUTING via CAS
            mission, exec2_evt = await self.transition_mission_with_cas(
                mission=mission,
                new_status=MissionStatus.EXECUTING,
                reason="Second coalition committed: Scope Agent + Release Agent + Investigator.",
                extra_payload={"award_id": award2.id, "selected_agents": award2.selected_agent_ids},
            )

            # Synchronize world version
            award2.world_version = mission.world_version
            self.current_award = award2

            # Validate Action 1: Remove optional feature (Scope Agent)
            actor_scope = "scope" if "scope" in award2.selected_agent_ids else award2.selected_agent_ids[0]
            ExecutionPolicy.validate_action_eligibility(
                award=self.current_award,
                actor_agent_id=actor_scope,
                tool_name="remove_optional_feature",
                agent_card=self.agent_factory.cards[actor_scope],
                allowed_actions=wp2.allowed_actions,
                mission_world_version=mission.world_version,
            )

            # Execute Recovery Actions:
            scope_act = self.sandbox.remove_optional_feature(
                award_id=award2.id,
                actor_agent_id=actor_scope,
                feature_name="advanced_analytics_v2",
                idempotency_key=f"idemp_scope_rem_{mission.id}_{award2.id}",
            )
            scope_act.receipt["policy_decision"] = "AUTHORIZED"
            scope_act.receipt["mission_world_version"] = mission.world_version
            self.store.save_action(scope_act)
            await self.emit_event(Event(
                type="ACTION_COMPLETED",
                mission_id=mission.id,
                payload={"tool": scope_act.tool, "actor": scope_act.actor_agent_id, "receipt": scope_act.receipt},
                trace_id=self.trace_id,
            ))

            # Validate Action 2: Rollback to last good revision (Release Agent)
            actor_release = "release" if "release" in award2.selected_agent_ids else award2.selected_agent_ids[0]
            ExecutionPolicy.validate_action_eligibility(
                award=self.current_award,
                actor_agent_id=actor_release,
                tool_name="rollback_last_good",
                agent_card=self.agent_factory.cards[actor_release],
                allowed_actions=wp2.allowed_actions,
                mission_world_version=mission.world_version,
            )

            rollback_act = self.sandbox.rollback_last_good(
                award_id=award2.id,
                actor_agent_id=actor_release,
                target_revision="rev_v0.9.9",
                idempotency_key=f"idemp_rollback_{mission.id}_{award2.id}",
            )
            rollback_act.receipt["policy_decision"] = "AUTHORIZED"
            rollback_act.receipt["mission_world_version"] = mission.world_version
            self.store.save_action(rollback_act)
            await self.emit_event(Event(
                type="ACTION_COMPLETED",
                mission_id=mission.id,
                payload={"tool": rollback_act.tool, "actor": rollback_act.actor_agent_id, "receipt": rollback_act.receipt},
                trace_id=self.trace_id,
            ))

            # Validate Action 3: Run smoke check (Release Agent)
            ExecutionPolicy.validate_action_eligibility(
                award=self.current_award,
                actor_agent_id=actor_release,
                tool_name="run_smoke_check",
                agent_card=self.agent_factory.cards[actor_release],
                allowed_actions=wp2.allowed_actions,
                mission_world_version=mission.world_version,
            )

            smoke_act = self.sandbox.run_smoke_check(
                award_id=award2.id,
                actor_agent_id=actor_release,
                idempotency_key=f"idemp_smoke_{mission.id}_{award2.id}",
            )
            smoke_act.receipt["policy_decision"] = "AUTHORIZED"
            smoke_act.receipt["mission_world_version"] = mission.world_version
            self.store.save_action(smoke_act)
            await self.emit_event(Event(
                type="ACTION_COMPLETED",
                mission_id=mission.id,
                payload={"tool": smoke_act.tool, "actor": smoke_act.actor_agent_id, "receipt": smoke_act.receipt},
                trace_id=self.trace_id,
            ))

            # Transition EXECUTING -> VERIFYING via CAS
            mission, verif_evt = await self.transition_mission_with_cas(
                mission=mission,
                new_status=MissionStatus.VERIFYING,
                reason="Verifying release predicates in sandbox.",
            )

            # Pure deterministic predicate check
            pred_eval = self.sandbox.check_deterministic_predicates(mission)
            if pred_eval["passed"]:
                # Award 2 completed
                award2_comp, a2_comp_evt = transition_award(
                    award=award2,
                    new_status=AwardStatus.COMPLETED,
                    trace_id=self.trace_id,
                    mission_id=mission.id,
                    reason="All recovery actions successfully verified.",
                )
                self.current_award = award2_comp
                await self.emit_event(a2_comp_evt)

                # Transition VERIFYING -> GREEN via CAS
                mission, green_evt = await self.transition_mission_with_cas(
                    mission=mission,
                    new_status=MissionStatus.GREEN,
                    reason="All deterministic release predicates verified.",
                    extra_payload=pred_eval,
                )

                # Update Checkpoint
                chk = self.store.get_checkpoint(mission.id) or Checkpoint(mission_id=mission.id)
                chk.completed_idempotency_keys.extend([
                    scope_act.idempotency_key,
                    rollback_act.idempotency_key,
                    smoke_act.idempotency_key,
                ])
                self.store.save_checkpoint(chk)

                return {
                    "step": "RECOVERY_VERIFIED_GREEN",
                    "award": award2.model_dump(),
                    "selected_agents": award2.selected_agent_ids,
                    "predicates": pred_eval,
                    "final_world_version": mission.world_version,
                }
            else:
                return {
                    "step": "VERIFICATION_FAILED",
                    "predicates": pred_eval,
                }

        return {"status": mission.status.value, "world_version": mission.world_version}

    async def execute_golden_run(
        self,
        mission_id: str = "mission_seeded_001",
        step_delay_seconds: float = 0.0,
    ) -> Dict[str, Any]:
        """
        Executes the entire end-to-end golden run sequence autonomously.
        """
        # 1. Seed mission
        mission = self.seed_initial_mission(mission_id)
        if step_delay_seconds > 0:
            await asyncio.sleep(step_delay_seconds)

        # 2. Failure arrival
        await self.trigger_failure(mission_id)
        if step_delay_seconds > 0:
            await asyncio.sleep(step_delay_seconds)

        # 3. First auction & execution
        res1 = await self.run_step(mission_id)
        if step_delay_seconds > 0:
            await asyncio.sleep(step_delay_seconds)

        # 4. Agent failure & Re-auction & Verification
        res2 = await self.run_step(mission_id)

        final_mission = self.store.get_mission(mission_id)
        events = self.store.get_events(mission_id)
        checkpoint = self.store.get_checkpoint(mission_id)

        return {
            "mission_id": mission_id,
            "final_status": final_mission.status.value if final_mission else "UNKNOWN",
            "final_world_version": final_mission.world_version if final_mission else 1,
            "first_coalition": res1.get("selected_agents", []),
            "second_coalition": res2.get("selected_agents", []),
            "total_events": len(events),
            "completed_idempotency_keys": checkpoint.completed_idempotency_keys if checkpoint else [],
            "trace_id": self.trace_id,
            "sandbox_state": self.sandbox.get_state_snapshot(),
        }
