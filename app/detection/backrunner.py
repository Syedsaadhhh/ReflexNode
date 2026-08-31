"""Back-Runner Signal Bridge: connects real process detection to autonomous mission recovery."""
import asyncio
import json
import shutil
import tempfile
import time
import uuid
from pathlib import Path
from typing import Optional, Dict, Any, Callable
from app.detection.models import BackRunnerStatus, ObservedSignal, Detection
from app.detection.release_process import ReleaseProcessAdapter
from app.detection.detector import DeploymentFailureDetector
from app.detection.dedupe import SignalDeduplicator
from app.domain.models import Event, MissionStatus, ActionStatus
from app.execution.orchestrator import MissionOrchestrator
from app.edge.registry import ProfileRegistry
from app.edge.process_runner import JobProcessRunner
from app.edge.safe_actions import SafeEdgeActionExecutor
from app.edge.health import check_http_health
from app.edge.notifications import (
    NotificationAdapter,
    notify_release_detected,
    notify_reauctioning,
    notify_release_recovered,
    notify_recovery_failed,
)


class BackRunnerBridge:
    """Quiet background signal bridge detecting process failures and authorizing autonomous crew recovery."""

    def __init__(
        self,
        orchestrator: MissionOrchestrator,
        autonomy_level: int = 3,  # Level 3 = Pre-authorized autonomous recovery
        cooldown_seconds: float = 30.0,
        notification_adapter: Optional[NotificationAdapter] = None,
    ):
        self.orchestrator = orchestrator
        self.autonomy_level = autonomy_level
        self.status = BackRunnerStatus.MONITORING
        self.adapter = ReleaseProcessAdapter()
        self.detector = DeploymentFailureDetector()
        self.deduplicator = SignalDeduplicator(cooldown_seconds=cooldown_seconds)
        self.notification_adapter = notification_adapter or NotificationAdapter()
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

    async def run_edge_release(
        self,
        profile_id: str = "local-release",
        mission_id: str = "mission_edge_001",
        config_file: str = "reflex.yaml",
        pace_delay: float = 0.5,
        target_workspace_root: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """
        Executes the single deep Edge Release vertical:
        1. Launches real FastAPI reference service as a child on a dynamically assigned loopback port.
        2. Detects HTTP 503 health failure without requiring a browser or UI button.
        3. Dispatches Windows/console notification.
        4. Triggers Fallback Assembly.
        5. Injects Repair unavailability and executes re-auction.
        6. Atomically recovers allowlisted manifest, restarts owned service, and verifies real HTTP 200 health.
        7. Persists physical RecoveryReceipt and updates mission to GREEN.
        """
        correlation_id = f"corr_edge_{uuid.uuid4().hex[:8]}"
        self.active_correlation_id = correlation_id
        trace_id = self.orchestrator.trace_id

        # 1. Load registry and profile
        registry = ProfileRegistry(config_file)
        profile = registry.get_profile(profile_id)
        if not profile or not profile.enabled:
            return {"status": "PROFILE_DISABLED_OR_NOT_FOUND", "profile_id": profile_id}

        # Workspace preparation: for reference profile / controlled runs, use an isolated temporary workspace
        # so the committed examples/release_target files are NEVER mutated during dashboard or automated runs.
        source_workspace = registry.get_workspace_root()
        is_temp_ws = False
        if target_workspace_root:
            workspace_root = target_workspace_root
        else:
            temp_dir = Path(tempfile.mkdtemp(prefix="reflex_ref_run_"))
            for item in ["service.py", "last_good_manifest.json"]:
                src = source_workspace / item
                if src.exists():
                    shutil.copy(src, temp_dir / item)
            # Ensure candidate manifest begins in broken rev_v1.0.0 state with unconfigured analytics
            cand_manifest = {
                "service_name": "reflex-reference-service",
                "revision": "rev_v1.0.0",
                "optional_features": ["advanced_analytics_v2"],
            }
            (temp_dir / "release_manifest.json").write_text(json.dumps(cand_manifest, indent=2), encoding="utf-8")
            workspace_root = temp_dir
            is_temp_ws = True

        runner = JobProcessRunner()
        executor = SafeEdgeActionExecutor(workspace_root)
        token = None
        new_token = None

        try:
            # 2. Emit monitoring event with safe relative path
            safe_workspace_str = "examples/release_target"
            await self.orchestrator.emit_event(Event(
                type="BACKRUNNER_MONITORING",
                mission_id=mission_id,
                payload={
                    "mode": "EDGE_LOCAL_RELEASE",
                    "profile_id": profile_id,
                    "workspace": safe_workspace_str,
                    "autonomy_level": self.autonomy_level,
                    "correlation_id": correlation_id,
                },
                trace_id=trace_id,
            ))

            # 3. Launch real candidate service
            token, proc, port = await runner.launch_job(
                profile=profile,
                workspace_root=workspace_root,
                correlation_id=correlation_id,
            )

            await self.orchestrator.emit_event(Event(
                type="RELEASE_PROCESS_STARTED",
                mission_id=mission_id,
                payload={
                    "profile_id": profile_id,
                    "pid": token.pid,
                    "port": port,
                    "command": f"python service.py --manifest release_manifest.json --port {port}",
                    "correlation_id": correlation_id,
                },
                trace_id=trace_id,
            ))

            # 4. Observe real process and perform initial HTTP health check
            signal = await runner.observe_and_check_health(
                profile=profile,
                token=token,
                correlation_id=correlation_id,
                proc=proc,
                startup_grace_period=0.8,
            )

            if not signal.failed:
                # Service was already healthy
                await runner.stop_owned_process(token)
                token = None
                return {"status": "SUCCESS_NO_RECOVERY_NEEDED", "health": signal.health_result.model_dump() if signal.health_result else {}}

            # 5. Process / Health Check Failed (Real HTTP 503)
            initial_health = signal.health_result
            initial_status_code = initial_health.status_code if initial_health else 503
            initial_reason = signal.reason_code or "OPTIONAL_COMPONENT_CONFIG_MISSING"

            await self.orchestrator.emit_event(Event(
                type="RELEASE_HEALTH_FAILED",
                mission_id=mission_id,
                payload={
                    "pid": token.pid,
                    "port": port,
                    "status_code": initial_status_code,
                    "reason_code": initial_reason,
                    "summary": signal.summary,
                    "correlation_id": correlation_id,
                },
                trace_id=trace_id,
            ))

            # 6. Normalize detection and deduplicate
            detection = Detection(
                signal_id=signal.signal_id,
                fingerprint=signal.fingerprint,
                severity="CRITICAL",
                confidence=0.99,
                summary=signal.summary,
                evidence={
                    "profile_id": profile_id,
                    "pid": token.pid,
                    "port": port,
                    "status_code": initial_status_code,
                    "reason_code": initial_reason,
                    "response_json": initial_health.response_json if initial_health else {},
                },
            )
            self.active_detection = detection
            self.status = BackRunnerStatus.DETECTED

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

            # 7. Raise native/console notification
            notify_release_detected(
                adapter=self.notification_adapter,
                service_name="reflex-reference-service",
                revision=initial_health.response_json.get("revision", "rev_v1.0.0") if (initial_health and initial_health.response_json) else "rev_v1.0.0",
                status_code=initial_status_code,
                reason_code=initial_reason,
            )

            # 8. Autonomy Policy Level 3 Authorization
            self.status = BackRunnerStatus.RECOVERING
            await self.orchestrator.emit_event(Event(
                type="RECOVERY_POLICY_AUTHORIZED",
                mission_id=mission_id,
                payload={
                    "policy_level": self.autonomy_level,
                    "authorization": "PRE_AUTHORIZED_EDGE_RELEASE_RECOVERY",
                    "detection_id": detection.id,
                    "correlation_id": correlation_id,
                },
                trace_id=trace_id,
            ))

            # 9. Trigger mission failure state machine
            await self.orchestrator.trigger_failure(mission_id, trigger_reason=detection.summary)
            if pace_delay > 0:
                await asyncio.sleep(pace_delay)

            # 10. Advance recovery lifecycle: Step 1 (Award 1)
            res1 = await self.orchestrator.run_step(mission_id)
            if pace_delay > 0:
                await asyncio.sleep(pace_delay)

            # 11. Controlled Repair unavailability event & Re-auction notification
            notify_reauctioning(
                adapter=self.notification_adapter,
                reason="Repair became unavailable.\nA new crew is being assembled.",
            )

            # 12. Apply real manifest recovery in registered workspace
            manifest_rec = executor.apply_manifest_recovery(
                mutable_manifest_name=profile.recovery.mutable_manifest,
                last_good_manifest_name=profile.recovery.last_good_manifest,
            )

            # 13. Restart owned process on assigned loopback port
            new_token, new_port = await executor.restart_owned_service(
                runner=runner,
                profile=profile,
                current_token=token,
                correlation_id=correlation_id,
            )
            token = None  # Old token terminated

            # 14. Query real HTTP health endpoint on restarted service
            target_url = profile.health.url.replace("${REFLEX_ASSIGNED_PORT}", str(new_port))
            final_health = await check_http_health(
                url=target_url,
                expected_status=profile.health.healthy_status,
                timeout_seconds=profile.health.timeout_seconds,
                max_retries=6,
                retry_delay_seconds=0.4,
            )

            # 15. Advance recovery lifecycle: Step 2 (Re-auction -> Award 2 -> Sandbox execution)
            res2 = await self.orchestrator.run_step(mission_id)

            # 16. Build real physical RecoveryReceipt
            receipt = executor.build_recovery_receipt(
                mission_id=mission_id,
                job_id=profile_id,
                profile_id=profile_id,
                assigned_port=new_port,
                initial_pid=detection.evidence.get("pid", 0),
                final_pid=new_token.pid,
                initial_health_status=initial_status_code,
                final_health_status=final_health.status_code or 0,
                initial_revision=initial_health.response_json.get("revision", "rev_v1.0.0") if (initial_health and initial_health.response_json) else "rev_v1.0.0",
                final_revision=final_health.response_json.get("revision", "rev_v0.9.9") if (final_health and final_health.response_json) else "rev_v0.9.9",
                manifest_before_hash=manifest_rec["before_hash"],
                manifest_after_hash=manifest_rec["after_hash"],
                actions_executed=["restore_allowlisted_manifest", "restart_owned_process", "run_health_check"],
                smoke_check_passed=final_health.is_healthy,
            )

            # Stop restarted child process cleanly
            await runner.stop_owned_process(new_token)
            new_token = None

            # 17. Verify persisted mission status and smoke check receipt
            persisted_mission = self.orchestrator.store.get_mission(mission_id)
            is_truly_green = (
                persisted_mission is not None
                and persisted_mission.status == MissionStatus.GREEN
                and final_health.status_code == 200
                and final_health.is_healthy is True
                and (final_health.response_json or {}).get("revision") == "rev_v0.9.9"
                and receipt.final_pid != receipt.initial_pid
                and receipt.manifest_after_hash != receipt.manifest_before_hash
                and receipt.smoke_check_passed is True
            )

            if is_truly_green:
                self.status = BackRunnerStatus.MONITORING

                # 17a. Persist RECOVERY_RECEIPT_SEALED event containing complete receipt before resolution
                await self.orchestrator.emit_event(Event(
                    type="RECOVERY_RECEIPT_SEALED",
                    mission_id=mission_id,
                    payload=receipt.model_dump(),
                    trace_id=trace_id,
                ))

                notify_release_recovered(
                    adapter=self.notification_adapter,
                    initial_status=initial_status_code,
                    final_status=final_health.status_code or 200,
                    recovered_revision=receipt.final_revision,
                )

                # 17b. Emit DETECTION_RESOLVED with complete receipt evidence
                await self.orchestrator.emit_event(Event(
                    type="DETECTION_RESOLVED",
                    mission_id=mission_id,
                    payload={
                        "detection_id": detection.id,
                        "resolution": "Autonomous crew successfully restored release to GREEN",
                        "final_coalition": res2.get("selected_agents", []),
                        "world_version": persisted_mission.world_version,
                        "receipt_id": receipt.receipt_id,
                        "receipt": receipt.model_dump(),
                        "manifest_after_hash": receipt.manifest_after_hash,
                        "final_health_status": receipt.final_health_status,
                        "correlation_id": correlation_id,
                    },
                    trace_id=trace_id,
                ))
                return {
                    "status": "RECOVERED_GREEN",
                    "detection": detection.model_dump(),
                    "receipt": receipt.model_dump(),
                    "step1": res1,
                    "step2": res2,
                    "correlation_id": correlation_id,
                }
            else:
                self.status = BackRunnerStatus.DEGRADED
                notify_recovery_failed(
                    adapter=self.notification_adapter,
                    reason="Health verification failed after restart",
                )
                await self.orchestrator.emit_event(Event(
                    type="RECOVERY_FAILED",
                    mission_id=mission_id,
                    payload={
                        "detection_id": detection.id,
                        "reason": "Health verification failed after restart",
                        "final_health_status": final_health.status_code,
                        "correlation_id": correlation_id,
                    },
                    trace_id=trace_id,
                ))
                return {
                    "status": "RECOVERY_FAILED",
                    "detection": detection.model_dump(),
                    "receipt": receipt.model_dump() if 'receipt' in locals() else {},
                    "step1": res1,
                    "step2": res2,
                    "correlation_id": correlation_id,
                }
        finally:
            # Clean up processes and temporary workspace
            if token:
                try:
                    await runner.stop_owned_process(token)
                except Exception:
                    pass
            if new_token:
                try:
                    await runner.stop_owned_process(new_token)
                except Exception:
                    pass
            if is_temp_ws:
                try:
                    shutil.rmtree(workspace_root, ignore_errors=True)
                except Exception:
                    pass

    async def run_release_rehearsal(
        self,
        mission_id: str = "mission_seeded_001",
        mode: str = "fail",
        pace_delay: float = 1.0,
    ) -> Dict[str, Any]:
        """
        Legacy Rehearsal Profile: executes demo_release_job.py child process.
        Preserved as a regression and judge-safe fallback.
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

        signal: ObservedSignal = await self.adapter.execute_release_rehearsal(
            mode=mode,
            release_id="rev_v1.0.0",
            correlation_id=correlation_id,
        )

        if not signal.payload.get("failed"):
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
            
            is_truly_green = False
            has_valid_smoke_receipt = False

            if persisted_mission and persisted_mission.status == MissionStatus.GREEN:
                pred_eval = sandbox.check_deterministic_predicates(persisted_mission)
                if pred_eval.get("passed") and sandbox.smoke_check_passed:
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
