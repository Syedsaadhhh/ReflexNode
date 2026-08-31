"""Verification script for structured DEMO_PROOF evidence in Reflex Node."""
import sys
import json
import re
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.agents.model_validator import is_gemini_35_or_newer

PROOF_JSON_FILE = Path(__file__).resolve().parent.parent / "proof_evidence.json"
PROOF_MD_FILE = Path(__file__).resolve().parent.parent / "DEMO_PROOF.md"


def verify_proof_evidence(evidence: dict) -> tuple[bool, list[str]]:
    """
    Validates a structured evidence dictionary against the Reflex Node proof contract.
    Returns (success_bool, list_of_error_messages).
    """
    errors = []

    # 1. Product Hierarchy
    if evidence.get("product") != "Reflex Node":
        errors.append(f"Invalid product name: {evidence.get('product')} (expected 'Reflex Node')")
    if evidence.get("engine") != "Fallback Assembly":
        errors.append(f"Invalid engine name: {evidence.get('engine')} (expected 'Fallback Assembly')")
    if evidence.get("detector") != "Back-Runner Signal Bridge":
        errors.append(f"Invalid detector name: {evidence.get('detector')} (expected 'Back-Runner Signal Bridge')")

    # 2. Trace and Mission Identifiers
    trace_id = evidence.get("trace_id", "")
    if not trace_id or not trace_id.startswith("trc_"):
        errors.append(f"Invalid or missing trace_id: {trace_id}")
    mission_id = evidence.get("mission_id", "")
    if not mission_id or not mission_id.startswith("mission_"):
        errors.append(f"Invalid or missing mission_id: {mission_id}")

    # 3. Coalitions
    first_c = evidence.get("first_coalition", [])
    expected_first = ["investigator", "repair", "release"]
    if sorted(first_c) != sorted(expected_first):
        errors.append(f"Invalid first coalition: {first_c} (expected {expected_first})")

    second_c = evidence.get("second_coalition", [])
    expected_second = ["investigator", "release", "scope"]
    if sorted(second_c) != sorted(expected_second):
        errors.append(f"Invalid second coalition: {second_c} (expected {expected_second})")

    # 4. Status and Predicates
    status = evidence.get("final_mission_status")
    if status != "GREEN":
        errors.append(f"Final mission status must be 'GREEN', got '{status}'")

    preds = evidence.get("actual_predicate_results", {})
    if not preds.get("smoke_check_passed"):
        errors.append("Deterministic predicate 'smoke_check_passed' is False or missing")
    if not preds.get("critical_api_operational"):
        errors.append("Deterministic predicate 'critical_api_operational' is False or missing")

    # 5. Execution Mode & Strict Gemini 3.5+ Gates
    mode = evidence.get("execution_mode")
    gemini_count = evidence.get("gemini_bids_count", 0)
    effective_models = evidence.get("effective_model_ids", [])

    if mode == "real_gemini":
        if gemini_count < 2:
            errors.append(f"Real Gemini mode requires >= 2 live Gemini bids, found {gemini_count}")
        
        # Enforce Gemini 3.5+ models on all effective models
        if not effective_models:
            errors.append("Real Gemini mode requires non-empty effective_model_ids")
        for m in effective_models:
            if not is_gemini_35_or_newer(m):
                errors.append(f"Model '{m}' is rejected: below required Gemini 3.5+ generation")

    # 6. Persistence Backend & Firestore Gates
    backend = evidence.get("selected_persistence_backend")
    firestore_confirmed = evidence.get("firestore_write_read_confirmed", False)
    firestore_doc = evidence.get("firestore_proof_document_path", "")

    if backend == "firestore":
        if not firestore_confirmed:
            errors.append("Firestore backend was selected but write/read verification was not confirmed")
        if not firestore_doc:
            errors.append("Firestore backend was selected but proof document path is missing")

    # 7. Contradiction Checks
    if mode == "deterministic" and gemini_count > 0:
        errors.append("Contradiction: deterministic execution mode cannot claim live Gemini bids")

    if backend in ("sqlite", "memory") and firestore_confirmed:
        errors.append(f"Contradiction: {backend} backend cannot claim Firestore read-back confirmation")

    return (len(errors) == 0, errors)


def verify_proof() -> bool:
    print("========================================")
    print("  REFLEX NODE — PROOF VERIFICATION")
    print("========================================")

    evidence = None
    if PROOF_JSON_FILE.exists():
        try:
            with open(PROOF_JSON_FILE, "r", encoding="utf-8") as f:
                evidence = json.load(f)
        except Exception as e:
            print(f"[FAIL] Could not parse proof_evidence.json: {e}")
            return False

    if not evidence and PROOF_MD_FILE.exists():
        # Fallback: extract json from markdown code block
        try:
            content = PROOF_MD_FILE.read_text(encoding="utf-8")
            match = re.search(r"```json\s*(\{.*?\})\s*```", content, re.DOTALL)
            if match:
                evidence = json.loads(match.group(1))
        except Exception as e:
            print(f"[FAIL] Could not extract json block from DEMO_PROOF.md: {e}")
            return False

    if not evidence:
        print("[FAIL] Neither proof_evidence.json nor DEMO_PROOF.md contains valid structured evidence.")
        return False

    success, errors = verify_proof_evidence(evidence)

    print(f"Product             : {evidence.get('product')}")
    print(f"Recovery Engine     : {evidence.get('engine')}")
    print(f"Signal Detector     : {evidence.get('detector')}")
    print(f"Execution Mode      : {evidence.get('execution_mode')}")
    print(f"Persistence Backend : {evidence.get('selected_persistence_backend')}")
    print(f"Mission ID          : {evidence.get('mission_id')}")
    print(f"Trace ID            : {evidence.get('trace_id')}")
    print(f"Final Status        : {evidence.get('final_mission_status')}")
    print(f"Predicates Passed   : {evidence.get('actual_predicate_results')}")
    print(f"Effective Model IDs : {evidence.get('effective_model_ids')}")
    print(f"Gemini Bids Count   : {evidence.get('gemini_bids_count')}")
    print("----------------------------------------")

    if success:
        print("[SUCCESS] DEMO_PROOF evidence is valid, truthful, and verified.")
        return True
    else:
        print(f"[FAIL] Evidence verification failed with {len(errors)} error(s):")
        for err in errors:
            print(f"  - {err}")
        return False


if __name__ == "__main__":
    is_valid = verify_proof()
    sys.exit(0 if is_valid else 1)
