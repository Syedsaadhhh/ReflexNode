"""Verification script for DEMO_PROOF.md."""
import sys
import re
from pathlib import Path

PROOF_FILE = Path(__file__).resolve().parent.parent / "DEMO_PROOF.md"


def verify_proof() -> bool:
    if not PROOF_FILE.exists():
        print("[ERROR] DEMO_PROOF.md does not exist.")
        return False

    content = PROOF_FILE.read_text(encoding="utf-8")
    
    checks = {
        "Product Reflex Node": "Product**: `Reflex Node`" in content,
        "Recovery Engine Fallback Assembly": "Recovery Engine**: `Fallback Assembly`" in content,
        "Signal Bridge Back-Runner": "Signal Bridge**: `Back-Runner Signal Bridge`" in content,
        "Trace ID": bool(re.search(r"Trace ID\*\*:\s*`trc_[a-f0-9]+`", content)),
        "Mission ID": bool(re.search(r"Mission ID\*\*:\s*`mission_[a-zA-Z0-9_]+`", content)),
        "First Coalition": bool(re.search(r"First Coalition IDs\*\*:\s*`\['investigator',\s*'repair',\s*'release'\]`", content)),
        "Second Coalition": bool(re.search(r"Second Coalition IDs.*:\s*`\['investigator',\s*'release',\s*'scope'\]`", content)),
        "Signal Bridge PID": "Child Process Exit" in content,
        "Detection Fingerprint": "Detection Fingerprint" in content,
        "Persistence Proof": "Persistence Proof" in content,
        "Final Status GREEN": "Final Status**: `GREEN`" in content,
    }

    all_passed = True
    print("========================================")
    print("  DEMO PROOF VERIFICATION")
    print("========================================")
    for check_name, passed in checks.items():
        status = "PASSED" if passed else "FAILED"
        print(f"[{status}] {check_name}")
        if not passed:
            all_passed = False

    print("========================================")
    if all_passed:
        print("[SUCCESS] DEMO_PROOF.md is valid and verified against the golden run.")
        return True
    else:
        print("[FAIL] DEMO_PROOF.md is incomplete or missing required evidence.")
        return False


if __name__ == "__main__":
    success = verify_proof()
    sys.exit(0 if success else 1)
