"""Verification script for Google Cloud Firestore roundtrip persistence."""
import sys
import os
import time
import uuid
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import (
    GOOGLE_CLOUD_PROJECT,
    FIRESTORE_DATABASE,
    KEEP_FIRESTORE_PROOF,
)
from app.metadata import (
    PRODUCT_NAME,
    ENGINE_NAME,
    CLOUD_SERVICE,
)
from app.domain.models import Mission, Event, Checkpoint, MissionStatus
from app.adapters.firestore_store import FirestoreStore


def verify_firestore() -> bool:
    print("=======================================================")
    print(f"  {PRODUCT_NAME.upper()} — FIRESTORE ROUNDTRIP PROOF ")
    print("=======================================================")
    print(f"Cloud Infrastructure : {CLOUD_SERVICE}")
    print(f"Google Cloud Project : {GOOGLE_CLOUD_PROJECT}")
    print(f"Firestore Database   : {FIRESTORE_DATABASE}\n")

    try:
        store = FirestoreStore(project=GOOGLE_CLOUD_PROJECT, database=FIRESTORE_DATABASE)
    except Exception as e:
        print(f"[BLOCKED] Could not connect to Firestore: {e}")
        return False

    unique_suffix = uuid.uuid4().hex[:8]
    trace_id = f"reflex-proof-{unique_suffix}"
    mission_id = f"mission_proof_{unique_suffix}"

    print(f"[1/4] Writing test mission and event to Firestore (Trace: {trace_id})...")
    test_mission = Mission(
        id=mission_id,
        deadline=time.time() + 1800.0,
        status=MissionStatus.THREATENED,
        world_version=2,
        required_predicates=["smoke_check_passed", "critical_api_operational"],
        optional_features=["advanced_analytics_v2"],
        current_revision="rev_v1.0.0_broken",
        last_good_revision="rev_v0.9.9",
    )
    store.save_mission(test_mission)

    test_event = Event(
        type="PROOFRUN_VERIFICATION",
        mission_id=mission_id,
        payload={"test": True, "trace_id": trace_id, "project": GOOGLE_CLOUD_PROJECT},
        trace_id=trace_id,
    )
    store.append_event(test_event)

    test_checkpoint = Checkpoint(
        mission_id=mission_id,
        last_event_id=test_event.id,
        completed_idempotency_keys=["idemp_proof_test_01"],
    )
    store.save_checkpoint(test_checkpoint)

    # Record proof run document
    proof_doc_path = store.record_proof_run({
        "trace_id": trace_id,
        "mission_id": mission_id,
        "product": PRODUCT_NAME,
        "engine": ENGINE_NAME,
        "project": GOOGLE_CLOUD_PROJECT,
        "database": FIRESTORE_DATABASE,
        "status": "VERIFIED_ROUNDTRIP",
        "timestamp": time.time(),
    })
    print(f"  Proof document created: {proof_doc_path}")

    print("[2/4] Reading back mission, events, and checkpoint from Firestore...")
    loaded_mission = store.get_mission(mission_id)
    loaded_events = store.get_events(mission_id)
    loaded_checkpoint = store.get_checkpoint(mission_id)
    loaded_proof = store.get_proof_run(trace_id)

    print("[3/4] Validating document data integrity...")
    assert loaded_mission is not None, "Failed to read mission back from Firestore."
    assert loaded_mission.id == mission_id
    assert loaded_mission.world_version == 2
    assert loaded_mission.status == MissionStatus.THREATENED

    assert len(loaded_events) >= 1, "Failed to read events back from Firestore."
    assert loaded_events[0].trace_id == trace_id

    assert loaded_checkpoint is not None, "Failed to read checkpoint back from Firestore."
    assert "idemp_proof_test_01" in loaded_checkpoint.completed_idempotency_keys

    assert loaded_proof is not None, "Failed to read proof run document."
    assert loaded_proof["project"] == GOOGLE_CLOUD_PROJECT
    assert loaded_proof["trace_id"] == trace_id

    print("[4/4] Testing atomic Compare-And-Swap (CAS) on Firestore document...")
    # Valid CAS: version 2 -> 3
    updated_mission = test_mission.model_copy()
    updated_mission.world_version = 3
    updated_mission.status = MissionStatus.EXECUTING
    cas_success = store.compare_and_swap(updated_mission, expected_version=2)
    assert cas_success is True, "Expected valid CAS to succeed on Firestore."

    # Invalid CAS: expected version 2 (now at 3) -> should fail
    cas_fail = store.compare_and_swap(updated_mission, expected_version=2)
    assert cas_fail is False, "Expected stale CAS to fail on Firestore."
    print("  Atomic CAS transaction verification PASSED.")

    # Cleanup transient test docs if KEEP_FIRESTORE_PROOF is false
    if not KEEP_FIRESTORE_PROOF:
        print("  Cleaning up transient test documents...")
        store._client.collection(store.MISSIONS_COLLECTION).document(mission_id).delete()
        store._client.collection(store.EVENTS_COLLECTION).document(test_event.id).delete()
        store._client.collection(store.CHECKPOINTS_COLLECTION).document(mission_id).delete()
        store._client.collection(store.PROOF_RUNS_COLLECTION).document(trace_id).delete()
    else:
        print(f"  Proof run record preserved under {proof_doc_path} (KEEP_FIRESTORE_PROOF=True)")

    print("\n-------------------------------------------------------")
    print(f"Firestore Roundtrip Status : PASSED")
    print(f"Active Proof Trace ID      : {trace_id}")
    print(f"Firestore Project          : {GOOGLE_CLOUD_PROJECT}")
    print(f"Firestore Database         : {FIRESTORE_DATABASE}")
    print("=======================================================\n")
    return True


if __name__ == "__main__":
    success = verify_firestore()
    sys.exit(0 if success else 1)
