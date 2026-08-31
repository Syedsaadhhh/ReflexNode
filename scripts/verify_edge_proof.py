"""Verification script for structured edge_proof_evidence.json in Reflex Node."""
import sys
import json
import re
import argparse
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agents.model_validator import is_gemini_35_or_newer

DEFAULT_PROOF_JSON = Path(__file__).resolve().parent.parent / "edge_proof_evidence.json"
DEFAULT_PROOF_MD = Path(__file__).resolve().parent.parent / "EDGE_DEMO_PROOF.md"


def verify_edge_proof_evidence(evidence: dict) -> tuple[bool, list[str]]:
    """
    Validates edge proof evidence against the Reflex Node edge release contract.
    """
    errors = []

    # 1. Product Hierarchy
    if evidence.get("product") != "Reflex Node":
        errors.append(f"Invalid product name: {evidence.get('product')}")
    if evidence.get("engine") != "Fallback Assembly":
        errors.append(f"Invalid engine name: {evidence.get('engine')}")
    if evidence.get("detector") != "Back-Runner Signal Bridge":
        errors.append(f"Invalid detector name: {evidence.get('detector')}")
    if evidence.get("profile_id") != "local-release":
        errors.append(f"Invalid profile_id: {evidence.get('profile_id')}")

    # 2. Browser Dependency Gate
    if evidence.get("browser_connected_during_detection") is not False:
        errors.append("Edge detection must execute with zero browser connection.")

    # 3. Real Process and Port Evidence
    init_pid = evidence.get("initial_pid", 0)
    final_pid = evidence.get("final_pid", 0)
    port = evidence.get("assigned_port", 0)

    if not init_pid or init_pid <= 0:
        errors.append(f"Invalid initial PID: {init_pid}")
    if not final_pid or final_pid <= 0:
        errors.append(f"Invalid final PID: {final_pid}")
    if init_pid == final_pid:
        errors.append(f"PID must change upon restart (initial {init_pid} == final {final_pid})")
    if not port or port <= 0:
        errors.append(f"Invalid loopback port: {port}")

    # 4. HTTP Health 503 -> 200 Transition
    init_health = evidence.get("initial_health_status")
    final_health = evidence.get("final_health_status")
    if init_health != 503:
        errors.append(f"Initial health status must be 503, got {init_health}")
    if final_health != 200:
        errors.append(f"Final health status must be 200, got {final_health}")

    # 5. Manifest Transition & Hashes
    init_rev = evidence.get("initial_revision")
    final_rev = evidence.get("final_revision")
    if init_rev != "rev_v1.0.0":
        errors.append(f"Initial revision must be 'rev_v1.0.0', got '{init_rev}'")
    if final_rev != "rev_v0.9.9":
        errors.append(f"Final revision must be 'rev_v0.9.9', got '{final_rev}'")

    hash_before = evidence.get("manifest_before_hash", "")
    hash_after = evidence.get("manifest_after_hash", "")
    if not hash_before or hash_before in ("none", "none_placeholder", "fake_hash"):
        errors.append(f"Invalid manifest before hash: {hash_before}")
    if not hash_after or hash_after in ("none", "none_placeholder", "fake_hash"):
        errors.append(f"Invalid manifest after hash: {hash_after}")
    if hash_before == hash_after:
        errors.append("Manifest hash before and after must differ after de-scoping")

    # 6. Coalitions & Re-auction
    first_c = evidence.get("first_coalition", [])
    expected_first = ["investigator", "repair", "release"]
    if sorted(first_c) != sorted(expected_first):
        errors.append(f"Invalid first coalition: {first_c} (expected {expected_first})")

    second_c = evidence.get("second_coalition", [])
    expected_second = ["investigator", "release", "scope"]
    if sorted(second_c) != sorted(expected_second):
        errors.append(f"Invalid second coalition: {second_c} (expected {expected_second})")

    # 7. Notifications
    notif_count = evidence.get("notifications_count", 0)
    if notif_count < 3:
        errors.append(f"Expected at least 3 notification dispatches, found {notif_count}")

    # 8. Status
    status = evidence.get("final_mission_status")
    if status != "GREEN":
        errors.append(f"Final mission status must be 'GREEN', got '{status}'")

    # 9. Gemini 3.5+ Validation
    mode = evidence.get("execution_mode")
    gemini_count = evidence.get("gemini_bids_count", 0)
    effective_models = evidence.get("effective_model_ids", [])

    if mode == "real_gemini":
        if gemini_count < 2:
            errors.append(f"Real Gemini mode requires >= 2 live Gemini bids, found {gemini_count}")
        if not effective_models:
            errors.append("Real Gemini mode requires non-empty effective_model_ids")
        for m in effective_models:
            if not is_gemini_35_or_newer(m):
                errors.append(f"Model '{m}' is rejected: below required Gemini 3.5+ generation")

    # 10. Firestore Confirmation
    backend = evidence.get("selected_persistence_backend")
    firestore_confirmed = evidence.get("firestore_write_read_confirmed", False)
    firestore_doc = evidence.get("firestore_proof_document_path", "")

    if backend == "firestore":
        if not firestore_confirmed:
            errors.append("Firestore backend was selected but write/read verification was not confirmed")
        if not firestore_doc:
            errors.append("Firestore backend was selected but proof document path is missing")

    # 11. Contradiction Checks
    if mode == "deterministic" and gemini_count > 0:
        errors.append("Contradiction: deterministic execution mode cannot claim live Gemini bids")
    if backend in ("sqlite", "memory") and firestore_confirmed:
        errors.append(f"Contradiction: {backend} backend cannot claim Firestore read-back confirmation")

    return (len(errors) == 0, errors)


def verify_edge_proof(proof_path: Path = None) -> bool:
    print("========================================")
    print("  REFLEX NODE — EDGE PROOF VERIFICATION")
    print("========================================")

    evidence = None
    target_json = proof_path or DEFAULT_PROOF_JSON
    target_md = DEFAULT_PROOF_MD

    if target_json.exists():
        try:
            with open(target_json, "r", encoding="utf-8") as f:
                evidence = json.load(f)
        except Exception as e:
            print(f"[FAIL] Could not parse {target_json.name}: {e}")
            return False

    if not evidence and target_md.exists():
        try:
            content = target_md.read_text(encoding="utf-8")
            match = re.search(r"```json\s*(\{.*?\})\s*```", content, re.DOTALL)
            if match:
                evidence = json.loads(match.group(1))
        except Exception as e:
            print(f"[FAIL] Could not extract json block from {target_md.name}: {e}")
            return False

    if not evidence:
        print(f"[FAIL] Target proof file {target_json.name} does not exist or contains invalid evidence.")
        return False

    success, errors = verify_edge_proof_evidence(evidence)

    print(f"Target Proof File   : {target_json.name}")
    print(f"Product             : {evidence.get('product')}")
    print(f"Recovery Engine     : {evidence.get('engine')}")
    print(f"Signal Detector     : {evidence.get('detector')}")
    print(f"Profile ID          : {evidence.get('profile_id')}")
    print(f"Browser Attached    : {evidence.get('browser_connected_during_detection')}")
    print(f"Assigned Port       : {evidence.get('assigned_port')}")
    print(f"Process PID Flow    : {evidence.get('initial_pid')} -> {evidence.get('final_pid')}")
    print(f"Health Transition   : HTTP {evidence.get('initial_health_status')} -> HTTP {evidence.get('final_health_status')}")
    print(f"Revision Transition : {evidence.get('initial_revision')} -> {evidence.get('final_revision')}")
    print(f"Manifest Hash Flow  : {str(evidence.get('manifest_before_hash'))[:10]}... -> {str(evidence.get('manifest_after_hash'))[:10]}...")
    print(f"Execution Mode      : {evidence.get('execution_mode')}")
    print(f"Persistence Backend : {evidence.get('selected_persistence_backend')}")
    print(f"Mission ID          : {evidence.get('mission_id')}")
    print(f"Trace ID            : {evidence.get('trace_id')}")
    print(f"Final Status        : {evidence.get('final_mission_status')}")
    print(f"Notifications Sent  : {evidence.get('notifications_count')}")
    print("----------------------------------------")

    if success:
        print(f"[SUCCESS] {target_json.name} evidence is valid, truthful, and verified.")
        return True
    else:
        print(f"[FAIL] Proof verification failed with {len(errors)} error(s):")
        for err in errors:
            print(f"  - {err}")
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify Reflex Node Edge Release Proof")
    parser.add_argument("--proof-file", type=str, default=None, help="Path to proof JSON file")
    args = parser.parse_args()

    proof_path = Path(args.proof_file) if args.proof_file else None
    is_valid = verify_edge_proof(proof_path)
    sys.exit(0 if is_valid else 1)
