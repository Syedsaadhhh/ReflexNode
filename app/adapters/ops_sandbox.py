"""Controlled operations sandbox with deterministic state mutations and idempotency."""
import json
import time
import hashlib
from typing import Dict, Any, List, Optional
from app.domain.models import Action, ActionStatus, Mission


class OpsSandbox:
    """Stateful sandbox representing the controlled deployment and release environment."""

    def __init__(self):
        self.reset()

    def reset(self):
        """Reset sandbox to initial broken release state."""
        self.repair_work_items: Dict[str, Dict[str, Any]] = {}
        self.current_revision: str = "rev_v1.0.0_broken"
        self.last_good_revision: str = "rev_v0.9.9"
        self.active_optional_features: List[str] = ["advanced_analytics_v2"]
        self.smoke_check_passed: bool = False
        self.receipts: Dict[str, Dict[str, Any]] = {}
        self.executed_actions: Dict[str, Action] = {}

    @property
    def critical_api_operational(self) -> bool:
        return bool(self.current_revision == self.last_good_revision or len(self.repair_work_items) > 0)

    def get_state_snapshot(self) -> Dict[str, Any]:
        return {
            "current_revision": self.current_revision,
            "last_good_revision": self.last_good_revision,
            "active_optional_features": list(self.active_optional_features),
            "smoke_check_passed": self.smoke_check_passed,
            "critical_api_operational": self.critical_api_operational,
            "repair_items_count": len(self.repair_work_items),
            "repair_items": list(self.repair_work_items.values()),
        }

    def _check_idempotency(self, idempotency_key: str) -> Optional[Action]:
        if idempotency_key in self.executed_actions:
            return self.executed_actions[idempotency_key]
        return None

    def create_or_update_repair_item(
        self,
        award_id: str,
        actor_agent_id: str,
        item_data: Dict[str, Any],
        idempotency_key: str,
    ) -> Action:
        """WorkItemAdapter: Creates or updates a repair work item."""
        cached = self._check_idempotency(idempotency_key)
        if cached:
            return cached

        before_state = self.get_state_snapshot()
        item_id = item_data.get("item_id", f"item_{len(self.repair_work_items)+1}")
        
        # Mutation
        self.repair_work_items[item_id] = {
            "id": item_id,
            "title": item_data.get("title", "Hotfix deployment regression"),
            "severity": item_data.get("severity", "CRITICAL"),
            "proposed_fix": item_data.get("proposed_fix", "Patch schema migration mismatch"),
            "created_at": time.time(),
        }
        
        after_state = self.get_state_snapshot()
        receipt = {
            "receipt_id": f"rec_{hashlib.sha256(idempotency_key.encode()).hexdigest()[:12]}",
            "operation": "create_or_update_repair_item",
            "item_id": item_id,
            "status": "SUCCESS",
            "timestamp": time.time(),
            "idempotency_key": idempotency_key,
        }

        action = Action(
            award_id=award_id,
            actor_agent_id=actor_agent_id,
            tool="create_or_update_repair_item",
            args_hash=hashlib.sha256(json.dumps(item_data, sort_keys=True).encode()).hexdigest(),
            idempotency_key=idempotency_key,
            status=ActionStatus.COMPLETED,
            before=before_state,
            after=after_state,
            receipt=receipt,
        )
        self.executed_actions[idempotency_key] = action
        self.receipts[idempotency_key] = receipt
        return action

    def rollback_last_good(
        self,
        award_id: str,
        actor_agent_id: str,
        target_revision: str = "rev_v0.9.9",
        idempotency_key: str = "",
    ) -> Action:
        """DeploymentAdapter: Rolls back deployment revision to last known good."""
        cached = self._check_idempotency(idempotency_key)
        if cached:
            return cached

        before_state = self.get_state_snapshot()
        
        # Mutation
        self.current_revision = target_revision
        
        after_state = self.get_state_snapshot()
        receipt = {
            "receipt_id": f"rec_{hashlib.sha256(idempotency_key.encode()).hexdigest()[:12]}",
            "operation": "rollback_last_good",
            "rolled_back_to": target_revision,
            "status": "SUCCESS",
            "timestamp": time.time(),
            "idempotency_key": idempotency_key,
        }

        action = Action(
            award_id=award_id,
            actor_agent_id=actor_agent_id,
            tool="rollback_last_good",
            args_hash=hashlib.sha256(target_revision.encode()).hexdigest(),
            idempotency_key=idempotency_key,
            status=ActionStatus.COMPLETED,
            before=before_state,
            after=after_state,
            receipt=receipt,
        )
        self.executed_actions[idempotency_key] = action
        self.receipts[idempotency_key] = receipt
        return action

    def remove_optional_feature(
        self,
        award_id: str,
        actor_agent_id: str,
        feature_name: str = "advanced_analytics_v2",
        idempotency_key: str = "",
    ) -> Action:
        """ScopeAdapter: De-scopes optional feature flag to restore core stability."""
        cached = self._check_idempotency(idempotency_key)
        if cached:
            return cached

        before_state = self.get_state_snapshot()
        
        # Mutation
        if feature_name in self.active_optional_features:
            self.active_optional_features.remove(feature_name)

        after_state = self.get_state_snapshot()
        receipt = {
            "receipt_id": f"rec_{hashlib.sha256(idempotency_key.encode()).hexdigest()[:12]}",
            "operation": "remove_optional_feature",
            "removed_feature": feature_name,
            "active_features_remaining": list(self.active_optional_features),
            "status": "SUCCESS",
            "timestamp": time.time(),
            "idempotency_key": idempotency_key,
        }

        action = Action(
            award_id=award_id,
            actor_agent_id=actor_agent_id,
            tool="remove_optional_feature",
            args_hash=hashlib.sha256(feature_name.encode()).hexdigest(),
            idempotency_key=idempotency_key,
            status=ActionStatus.COMPLETED,
            before=before_state,
            after=after_state,
            receipt=receipt,
        )
        self.executed_actions[idempotency_key] = action
        self.receipts[idempotency_key] = receipt
        return action

    def run_smoke_check(
        self,
        award_id: str,
        actor_agent_id: str,
        idempotency_key: str,
    ) -> Action:
        """VerificationAdapter: Pure deterministic validation of release smoke predicates."""
        cached = self._check_idempotency(idempotency_key)
        if cached:
            return cached

        before_state = self.get_state_snapshot()
        
        # Pure deterministic check
        is_restored = (self.current_revision == self.last_good_revision)
        feature_isolated = ("advanced_analytics_v2" not in self.active_optional_features)
        
        passed = (is_restored and feature_isolated) or (len(self.repair_work_items) > 0 and not is_restored)
        self.smoke_check_passed = bool(passed)

        after_state = self.get_state_snapshot()
        receipt = {
            "receipt_id": f"rec_{hashlib.sha256(idempotency_key.encode()).hexdigest()[:12]}",
            "operation": "run_smoke_check",
            "smoke_passed": self.smoke_check_passed,
            "target_revision": self.current_revision,
            "status": "PASSED" if self.smoke_check_passed else "FAILED",
            "timestamp": time.time(),
            "idempotency_key": idempotency_key,
        }

        action = Action(
            award_id=award_id,
            actor_agent_id=actor_agent_id,
            tool="run_smoke_check",
            args_hash=hashlib.sha256(b"smoke_run").hexdigest(),
            idempotency_key=idempotency_key,
            status=ActionStatus.COMPLETED if self.smoke_check_passed else ActionStatus.FAILED,
            before=before_state,
            after=after_state,
            receipt=receipt,
        )
        self.executed_actions[idempotency_key] = action
        self.receipts[idempotency_key] = receipt
        return action

    def check_deterministic_predicates(self, mission: Mission) -> Dict[str, Any]:
        """
        Pure deterministic verification of release criteria.
        Gemini is NEVER allowed to declare success or waive required predicates.
        """
        results = {
            "smoke_check_passed": bool(self.smoke_check_passed),
            "critical_api_operational": self.critical_api_operational,
        }
        all_passed = all(results.get(pred, False) for pred in mission.required_predicates)
        return {
            "passed": all_passed,
            "predicate_results": results,
            "world_state": self.get_state_snapshot(),
        }
