"""Startup reconciler for fault tolerance, crash-recovery, and idempotency resumption."""
import time
from typing import Optional, Dict, Any, List
from app.domain.models import Mission, Checkpoint, Action, Event, MissionStatus, Award, AwardStatus
from app.adapters.sqlite_store import SQLiteStore
from app.adapters.ops_sandbox import OpsSandbox


class StartupReconciler:
    """Reconciles persisted state upon startup or worker restart."""

    def __init__(self, store: SQLiteStore, sandbox: OpsSandbox):
        self.store = store
        self.sandbox = sandbox

    def reconcile_mission(self, mission_id: str) -> Dict[str, Any]:
        """
        Loads mission and checkpoint from persistent store.
        Re-synchronizes sandbox state and ensures no duplicate actions occur.
        """
        mission = self.store.get_mission(mission_id)
        if not mission:
            return {"status": "NO_MISSION_FOUND", "mission_id": mission_id}

        checkpoint = self.store.get_checkpoint(mission_id)
        events = self.store.get_events(mission_id)

        # Reconstruct sandbox state from completed idempotency keys
        completed_keys = checkpoint.completed_idempotency_keys if checkpoint else []
        reconciled_actions = []

        for ikey in completed_keys:
            action = self.store.get_action_by_idempotency_key(ikey)
            if action:
                # Restore sandbox state tracking
                self.sandbox.executed_actions[ikey] = action
                self.sandbox.receipts[ikey] = action.receipt
                reconciled_actions.append(action)

        return {
            "status": "RECONCILED",
            "mission_id": mission.id,
            "mission_status": mission.status.value,
            "world_version": mission.world_version,
            "completed_actions_count": len(reconciled_actions),
            "completed_idempotency_keys": completed_keys,
            "event_count": len(events),
        }
