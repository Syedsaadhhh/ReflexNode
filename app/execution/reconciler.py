"""Startup reconciler for fault tolerance, crash-recovery, and idempotency resumption."""
import time
from typing import Optional, Dict, Any, List
from app.domain.models import Mission, Checkpoint, Action, Event, MissionStatus, Award, AwardStatus
from app.adapters.sqlite_store import MissionRepository, CheckpointRepository, ActionRepository, EventRepository
from app.adapters.ops_sandbox import OpsSandbox


class StartupReconciler:
    """Reconciles persisted state upon startup or worker restart."""

    def __init__(self, store: Any, sandbox: OpsSandbox):
        self.store = store
        self.sandbox = sandbox

    def reconcile_mission(self, mission_id: str) -> Dict[str, Any]:
        """
        Loads mission and checkpoint from persistent store.
        Re-synchronizes sandbox operational state from persisted Action.after snapshots,
        restores receipt caches, and guarantees zero repeat mutations.
        """
        mission = self.store.get_mission(mission_id)
        if not mission:
            return {"status": "NO_MISSION_FOUND", "mission_id": mission_id}

        checkpoint = self.store.get_checkpoint(mission_id)
        events = self.store.get_events(mission_id)

        # Reset sandbox before replay
        self.sandbox.reset()

        # Reconstruct sandbox state from completed idempotency keys in order
        completed_keys = checkpoint.completed_idempotency_keys if checkpoint else []
        reconciled_actions = []

        for ikey in completed_keys:
            action = self.store.get_action_by_idempotency_key(ikey)
            if action:
                # Restore sandbox cache
                self.sandbox.executed_actions[ikey] = action
                self.sandbox.receipts[ikey] = action.receipt
                reconciled_actions.append(action)

                # Reconstruct operational state from action.after snapshot
                after_snapshot = action.after or {}
                if "current_revision" in after_snapshot:
                    self.sandbox.current_revision = after_snapshot["current_revision"]
                if "last_good_revision" in after_snapshot:
                    self.sandbox.last_good_revision = after_snapshot["last_good_revision"]
                if "active_optional_features" in after_snapshot:
                    self.sandbox.active_optional_features = list(after_snapshot["active_optional_features"])
                if "smoke_check_passed" in after_snapshot:
                    self.sandbox.smoke_check_passed = bool(after_snapshot["smoke_check_passed"])
                if "repair_items" in after_snapshot and isinstance(after_snapshot["repair_items"], list):
                    for item in after_snapshot["repair_items"]:
                        if isinstance(item, dict) and "id" in item:
                            self.sandbox.repair_work_items[item["id"]] = item

        return {
            "status": "RECONCILED",
            "mission_id": mission.id,
            "mission_status": mission.status.value,
            "world_version": mission.world_version,
            "completed_actions_count": len(reconciled_actions),
            "completed_idempotency_keys": completed_keys,
            "event_count": len(events),
            "reconstructed_state": self.sandbox.get_state_snapshot(),
        }
