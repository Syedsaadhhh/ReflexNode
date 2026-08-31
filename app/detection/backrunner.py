"""Back-Runner Signal Bridge: connects real process detection to autonomous mission recovery."""
import asyncio
import time
import uuid
from typing import Optional, Dict, Any, Callable
from app.detection.models import BackRunnerStatus, ObservedSignal, Detection
from app.detection.release_process import ReleaseProcessAdapter
from app.detection.detector import DeploymentFailureDetector
from app.detection.dedupe import SignalDeduplicator
from app.domain.models import Event, MissionStatus, ActionStatus
from app.execution.orchestrator import MissionOrchestrator


class BackRunnerBridge:
    """Quiet background signal bridge detecting process failures and authorizing autonomous crew recovery."""

    def __init__(
        self,
        orchestrator: MissionOrchestrator,
        autonomy_level: int = 3,  # Level 3 = Pre-authorized autonomous recovery
        cooldown_seconds: float = 30.0,
    ):
        self.orchestrator = orchestrator
        self.autonomy_level = autonomy_level
        self.status = BackRunnerStatus.MONITORING
        self.adapter = ReleaseProcessAdapter()
        self.detector = DeploymentFailureDetector()
        self.deduplicator = SignalDeduplicator(cooldown_seconds=cooldown_seconds)
        self.active_detection: Optional[Detection] = None
        self.active_correlation_id: Optional[str] = None

    def pause(self):
        """Pauses new automatic recovery triggers without corrupting active work."""
        self.status = BackRunnerStatus.PAUSED

    def resume(self):
        """Resumes background monitoring."""
        self.status = BackRunnerStatus.MONITORING

    def dismiss_active_detection(self):
        """Dismisses current non-critical detection."""
        self.active_detection = None
        if self.status != BackRunnerStatus.PAUSED:
            self.status = BackRunnerStatus.MONITORING

    async def run_release_rehearsal(
        self,
        mission_id: str = "mission_seeded_001",
        mode: str = "fail",
        pace_delay: float = 1.0,
    ) -> Dict[str, Any]:
        """
        Executes a real release child process, detects failure, verifies autonomy level,
        and triggers the Fallback Assembly orchestrator.
        Enforces strict truth verification on recovery completion including smoke-check receipt.
        """
        correlation_id = f"corr_{uuid.uuid4().hex[:8]}"
        self.active_correlation_id = correlation_id
        trace_id = self.orchestrator.trace_id

        # 1. Emit monitoring event
        await self.orchestrator.emit_event(Event(
            type="BACKRUNNER_MONITORING",
            mission_id=mission_id,
            payload={
                "status": self.status.value,
                "autonomy_level": self.autonomy_level,
                "correlation_id": correlation_id,
            },
            trace_id=trace_id,
        ))

        if pace_delay > 0:
            await asyncio.sleep(pace_delay * 0.5)

        # 2. Start real child process
        cmd_preview = f"python demo_release_job.py --mode={mode}"
        await self.orchestrator.emit_event(Event(
            type="RELEASE_PROCESS_STARTED",
            mission_id=mission_id,
            payload={
                "command": cmd_preview,
                "mode": mode,
                "correlation_id": correlation_id,
            },
            trace_id=trace_id,
        ))

        # Real child process execution
        signal: ObservedSignal = await self.adapter.execute_release_rehearsal(
            mode=mode,
            release_id="rev_v1.0.0",
            correlation_id=correlation_id,
        )

        if not signal.payload.get("failed"):
            # Process succeeded cleanly
            await self.orchestrator.emit_event(Event(
                type="RELEASE_PROCESS_SUCCEEDED",
                mission_id=mission_id,
                payload={
                    "pid": signal.payload.get("pid"),
                    "exit_code": 0,
                    "stdout": signal.payload.get("stdout_tail"),
                    "correlation_id": correlation_id,
                },
                trace_id=trace_id,
            ))
            return {"status": "SUCCESS_NO_RECOVERY_NEEDED", "signal": signal.model_dump()}

        # 3. Process failed
        await self.orchestrator.emit_event(Event(
            type="RELEASE_PROCESS_FAILED",
            mission_id=mission_id,
            payload={
                "pid": signal.payload.get("pid"),
                "exit_code": signal.payload.get("exit_code"),
                "stderr": signal.payload.get("stderr_tail"),
                "correlation_id": correlation_id,
            },
            trace_id=trace_id,
        ))

        # 4. Detector converts signal into normalized detection
        detection = self.detector.evaluate_signal(signal)
        if not detection:
            return {"status": "UNRECOGNIZED_SIGNAL"}

        # 5. Deduplication check
        if self.deduplicator.is_duplicate(detection):
            await self.orchestrator.emit_event(Event(
                type="DETECTION_SUPPRESSED_DUPLICATE",
                mission_id=mission_id,
                payload={
                    "fingerprint": detection.fingerprint,
                    "reason": "Duplicate detection suppressed within cooldown window",
                },
                trace_id=trace_id,
            ))
            return {"status": "DUPLICATE_SUPPRESSED", "detection": detection.model_dump()}

        was_paused = (self.status == BackRunnerStatus.PAUSED)
        self.active_detection = detection
        if not was_paused:
            self.status = BackRunnerStatus.DETECTED

        # 6. Emit Detection Raised event
        await self.orchestrator.emit_event(Event(
            type="DETECTION_RAISED",
            mission_id=mission_id,
            payload={
                "detection_id": detection.id,
                "fingerprint": detection.fingerprint,
                "severity": detection.severity,
                "confidence": detection.confidence,
                "summary": detection.summary,
                "evidence": detection.evidence,
                "correlation_id": correlation_id,
            },
            trace_id=trace_id,
        ))

        # 7. Check if Back-Runner is paused
        if was_paused or self.status == BackRunnerStatus.PAUSED:
            await self.orchestrator.emit_event(Event(
                type="RECOVERY_PAUSED",
                mission_id=mission_id,
                payload={"reason": "Back-Runner is paused by operator"},
                trace_id=trace_id,
            ))
            return {"status": "PAUSED_NO_ACTION", "detection": detection.model_dump()}

        # 8. Autonomy Policy Authorization
        if self.autonomy_level >= 3:
            self.status = BackRunnerStatus.RECOVERING
            await self.orchestrator.emit_event(Event(
                type="RECOVERY_POLICY_AUTHORIZED",
                mission_id=mission_id,
                payload={
                    "policy_level": self.autonomy_level,
                    "authorization": "PRE_AUTHORIZED_LOW_RISK_RECOVERY",
                    "detection_id": detection.id,
                    "correlation_id": correlation_id,
                },
                trace_id=trace_id,
            ))

            if pace_delay > 0:
                await asyncio.sleep(pace_delay * 0.5)

            # 9. Trigger existing mission failure state machine
            await self.orchestrator.trigger_failure(mission_id, trigger_reason=detection.summary)

            if pace_delay > 0:
                await asyncio.sleep(pace_delay)

            # 10. Advance recovery lifecycle: Step 1 (Award 1)
            res1 = await self.orchestrator.run_step(mission_id)

            if pace_delay > 0:
                await asyncio.sleep(pace_delay)

            # 11. Advance recovery lifecycle: Step 2 (Repair unavailable -> Award 2 -> Green)
            res2 = await self.orchestrator.run_step(mission_id)

            # 12. Strict Truth-Enforced Resolution Verification
            persisted_mission = self.orchestrator.store.get_mission(mission_id)
            sandbox = self.orchestrator.sandbox
            
            # Check 1: Persisted mission exists and status is exactly GREEN
            # Check 2: Deterministic predicates passed
            # Check 3: Sandbox smoke_check_passed boolean is True
            # Check 4: Explicit smoke-check action receipt exists in store/sandbox with status "PASSED" and smoke_passed=True
            is_truly_green = False
            has_valid_smoke_receipt = False

            if persisted_mission and persisted_mission.status == MissionStatus.GREEN:
                pred_eval = sandbox.check_deterministic_predicates(persisted_mission)
                if pred_eval.get("passed") and sandbox.smoke_check_passed:
                    # Verify actual smoke check receipt
                    checkpoint = self.orchestrator.store.get_checkpoint(mission_id)
                    completed_keys = checkpoint.completed_idempotency_keys if checkpoint else list(sandbox.executed_actions.keys())
                    for ikey in completed_keys:
                        act = self.orchestrator.store.get_action_by_idempotency_key(ikey) or sandbox.executed_actions.get(ikey)
                        if act and act.tool == "run_smoke_check" and act.status == ActionStatus.COMPLETED:
                            receipt = act.receipt or {}
                            if receipt.get("status") == "PASSED" and receipt.get("smoke_passed") is True:
                                if self.orchestrator.current_award and act.award_id == self.orchestrator.current_award.id:
                                    has_valid_smoke_receipt = True
                                    break
                                elif act.award_id:
                                    has_valid_smoke_receipt = True
                                    break

                    if has_valid_smoke_receipt:
                        is_truly_green = True

            if is_truly_green:
                self.status = BackRunnerStatus.MONITORING
                await self.orchestrator.emit_event(Event(
                    type="DETECTION_RESOLVED",
                    mission_id=mission_id,
                    payload={
                        "detection_id": detection.id,
                        "resolution": "Autonomous crew successfully restored release to GREEN",
                        "final_coalition": res2.get("selected_agents", []),
                        "world_version": persisted_mission.world_version,
                        "correlation_id": correlation_id,
                    },
                    trace_id=trace_id,
                ))
                return {
                    "status": "RECOVERED_GREEN",
                    "detection": detection.model_dump(),
                    "step1": res1,
                    "step2": res2,
                    "correlation_id": correlation_id,
                }
            else:
                self.status = BackRunnerStatus.DEGRADED
                failure_reason = "Recovery failed to restore release to GREEN state."
                if not has_valid_smoke_receipt and persisted_mission and persisted_mission.status == MissionStatus.GREEN:
                    failure_reason = "Recovery verification rejected: missing or unverified smoke check receipt."
                elif res2.get("status") == "REAUCTION_FAILED":
                    failure_reason = f"Re-auction failed: {res2.get('reason', 'Infeasible')}"
                elif res1.get("step") == "AUCTION_FAILED":
                    failure_reason = f"Initial auction failed: {res1.get('reason', 'Infeasible')}"

                await self.orchestrator.emit_event(Event(
                    type="RECOVERY_FAILED",
                    mission_id=mission_id,
                    payload={
                        "detection_id": detection.id,
                        "reason": failure_reason,
                        "mission_status": persisted_mission.status.value if persisted_mission else "UNKNOWN",
                        "correlation_id": correlation_id,
                    },
                    trace_id=trace_id,
                ))
                return {
                    "status": "RECOVERY_FAILED",
                    "reason": failure_reason,
                    "detection": detection.model_dump(),
                    "step1": res1,
                    "step2": res2,
                    "correlation_id": correlation_id,
                }
        else:
            return {
                "status": "AWAITING_APPROVAL",
                "detection": detection.model_dump(),
            }
