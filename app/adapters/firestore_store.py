"""Google Cloud Firestore persistence repository implementation for Reflex Node."""
import json
import time
from typing import Optional, List, Dict, Any
from app.config import GOOGLE_CLOUD_PROJECT, FIRESTORE_DATABASE
from app.domain.models import Mission, Event, Action, Checkpoint
from app.adapters.sqlite_store import (
    MissionRepository,
    EventRepository,
    ActionRepository,
    CheckpointRepository,
)

try:
    from google.cloud import firestore
    from google.cloud.firestore_v1.base_query import FieldFilter
    FIRESTORE_AVAILABLE = True
except Exception:
    FIRESTORE_AVAILABLE = False


class FirestoreStore(MissionRepository, EventRepository, ActionRepository, CheckpointRepository):
    """Google Cloud Firestore implementation of domain repositories for Reflex Node."""

    def __init__(self, project: str = GOOGLE_CLOUD_PROJECT, database: str = FIRESTORE_DATABASE):
        self.project = project
        self.database = database
        self._client = None
        if not FIRESTORE_AVAILABLE:
            raise RuntimeError("google-cloud-firestore package is not installed.")
        if not self.project:
            raise RuntimeError("GOOGLE_CLOUD_PROJECT environment variable is not configured.")
        
        try:
            self._client = firestore.Client(project=self.project, database=self.database)
        except Exception as e:
            raise RuntimeError(f"Failed to initialize Firestore client for project '{self.project}': {e}")

    def is_operational(self) -> bool:
        return self._client is not None

    # Collection names
    MISSIONS_COLLECTION = "reflex_node_missions"
    EVENTS_COLLECTION = "reflex_node_events"
    ACTIONS_COLLECTION = "reflex_node_actions"
    CHECKPOINTS_COLLECTION = "reflex_node_checkpoints"
    PROOF_RUNS_COLLECTION = "reflex_node_proof_runs"

    def save_mission(self, mission: Mission) -> None:
        doc_ref = self._client.collection(self.MISSIONS_COLLECTION).document(mission.id)
        doc_ref.set(mission.model_dump())

    def get_mission(self, mission_id: str) -> Optional[Mission]:
        doc_ref = self._client.collection(self.MISSIONS_COLLECTION).document(mission_id)
        snapshot = doc_ref.get()
        if snapshot.exists:
            return Mission.model_validate(snapshot.to_dict())
        return None

    def compare_and_swap(self, mission: Mission, expected_version: int) -> bool:
        """
        Executes atomic CAS transaction on mission document in Firestore.
        Guarantees that state updates only succeed if world_version matches expected_version.
        """
        doc_ref = self._client.collection(self.MISSIONS_COLLECTION).document(mission.id)
        
        @firestore.transactional
        def update_in_transaction(transaction, doc_ref):
            snapshot = doc_ref.get(transaction=transaction)
            if snapshot.exists:
                current_ver = snapshot.get("world_version")
                if current_ver != expected_version:
                    return False
            transaction.set(doc_ref, mission.model_dump())
            return True

        transaction = self._client.transaction()
        return update_in_transaction(transaction, doc_ref)

    def append_event(self, event: Event) -> None:
        doc_ref = self._client.collection(self.EVENTS_COLLECTION).document(event.id)
        doc_ref.set(event.model_dump())

    def get_events(self, mission_id: str, limit: int = 200) -> List[Event]:
        # Query single field with FieldFilter to avoid needing manual composite indexes
        query = (
            self._client.collection(self.EVENTS_COLLECTION)
            .where(filter=FieldFilter("mission_id", "==", mission_id))
            .limit(limit)
        )
        events = [Event.model_validate(d.to_dict()) for d in query.stream()]
        events.sort(key=lambda e: e.created_at)
        return events

    def save_action(self, action: Action) -> None:
        doc_ref = self._client.collection(self.ACTIONS_COLLECTION).document(action.idempotency_key)
        doc_ref.set(action.model_dump())

    def get_action_by_idempotency_key(self, idempotency_key: str) -> Optional[Action]:
        doc_ref = self._client.collection(self.ACTIONS_COLLECTION).document(idempotency_key)
        snapshot = doc_ref.get()
        if snapshot.exists:
            return Action.model_validate(snapshot.to_dict())
        return None

    def get_actions_for_award(self, award_id: str) -> List[Action]:
        query = self._client.collection(self.ACTIONS_COLLECTION).where(filter=FieldFilter("award_id", "==", award_id))
        return [Action.model_validate(d.to_dict()) for d in query.stream()]

    def save_checkpoint(self, checkpoint: Checkpoint) -> None:
        doc_ref = self._client.collection(self.CHECKPOINTS_COLLECTION).document(checkpoint.mission_id)
        doc_ref.set(checkpoint.model_dump())

    def get_checkpoint(self, mission_id: str) -> Optional[Checkpoint]:
        doc_ref = self._client.collection(self.CHECKPOINTS_COLLECTION).document(mission_id)
        snapshot = doc_ref.get()
        if snapshot.exists:
            return Checkpoint.model_validate(snapshot.to_dict())
        return None

    def record_proof_run(self, proof_data: Dict[str, Any]) -> str:
        trace_id = proof_data.get("trace_id", f"reflex-proof-{int(time.time()*1000)}")
        doc_ref = self._client.collection(self.PROOF_RUNS_COLLECTION).document(trace_id)
        doc_ref.set(proof_data)
        return doc_ref.path

    def get_proof_run(self, trace_id: str) -> Optional[Dict[str, Any]]:
        doc_ref = self._client.collection(self.PROOF_RUNS_COLLECTION).document(trace_id)
        snap = doc_ref.get()
        if snap.exists:
            return snap.to_dict()
        return None
