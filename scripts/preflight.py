"""Preflight check script for Reflex Node environment readiness."""
import os
import sys
import shutil
import subprocess
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GEMINI_FALLBACK_MODEL,
    GOOGLE_CLOUD_PROJECT,
    FIRESTORE_DATABASE,
    GITHUB_TOKEN,
    GITHUB_REPOSITORY,
    ENABLE_GITHUB_WRITE,
    STATE_BACKEND,
)
from app.metadata import (
    PRODUCT_NAME,
    ENGINE_NAME,
    DETECTOR_NAME,
    TRACK,
    VERSION,
    FRAMEWORK,
    CLOUD_SERVICE,
)


def run_preflight() -> bool:
    print("=======================================================")
    print(f"  {PRODUCT_NAME.upper()} — PREFLIGHT ENVIRONMENT CHECK ")
    print("=======================================================")
    print(f"Product Track       : {TRACK}")
    print(f"Product Version     : {VERSION}")
    print(f"Recovery Engine     : {ENGINE_NAME}")
    print(f"Signal Detector     : {DETECTOR_NAME}")
    print(f"Agent Framework     : {FRAMEWORK}")
    print(f"Cloud Infrastructure: {CLOUD_SERVICE}")
    print("-------------------------------------------------------")

    # 1. Python & Core Dependencies
    python_ok = sys.version_info >= (3, 10)
    print(f"[OK] Python Runtime           : {sys.version.split()[0]} (>= 3.10 required)")

    ortools_ok = False
    try:
        from ortools.sat.python import cp_model
        ortools_ok = True
        print(f"[OK] Google OR-Tools CP-SAT   : Available")
    except Exception as e:
        print(f"[FAIL] Google OR-Tools CP-SAT : Missing ({e})")

    genai_ok = False
    try:
        from google import genai
        genai_ok = True
        print(f"[OK] Google GenAI SDK         : Available")
    except Exception as e:
        print(f"[FAIL] Google GenAI SDK       : Missing ({e})")

    # 2. Gemini API Credentials
    gemini_key_present = bool(GEMINI_API_KEY)
    print(f"[{'OK' if gemini_key_present else 'BLOCKED'}] Gemini Key Present     : {'Yes' if gemini_key_present else 'No (Deterministic baseline active)'}")
    print(f"[INFO] Requested Primary Model: {GEMINI_MODEL}")
    print(f"[INFO] No-Billing Fallback    : {GEMINI_FALLBACK_MODEL}")

    # 3. Google ADC and Firestore
    adc_available = False
    try:
        import google.auth
        creds, proj = google.auth.default()
        adc_available = bool(creds)
    except Exception:
        adc_available = False
    print(f"[{'OK' if adc_available else 'BLOCKED'}] Google ADC Available    : {'Yes' if adc_available else 'No (gcloud auth application-default login required)'}")
    print(f"[INFO] Google Cloud Project   : {GOOGLE_CLOUD_PROJECT}")
    print(f"[INFO] Firestore Database     : {FIRESTORE_DATABASE}")

    firestore_reachable = False
    if adc_available:
        try:
            from google.cloud import firestore
            client = firestore.Client(project=GOOGLE_CLOUD_PROJECT, database=FIRESTORE_DATABASE)
            # Lightweight reachability test
            collections = list(client.collections())
            firestore_reachable = True
            print(f"[OK] Firestore Reachable      : Yes")
        except Exception as e:
            print(f"[FAIL] Firestore Reachable    : No ({type(e).__name__})")
    else:
        print(f"[BLOCKED] Firestore Reachable : Blocked (Missing ADC)")

    # 4. Git Remote
    git_remote_configured = False
    try:
        res = subprocess.run(["git", "remote", "-v"], capture_output=True, text=True)
        if "origin" in res.stdout:
            git_remote_configured = True
    except Exception:
        pass
    print(f"[{'OK' if git_remote_configured else 'BLOCKED'}] Git Remote Configured  : {'Yes (origin present)' if git_remote_configured else 'No / Pending init'}")

    # 5. GitHub Boundary
    github_live_enabled = ENABLE_GITHUB_WRITE and bool(GITHUB_TOKEN) and bool(GITHUB_REPOSITORY)
    print(f"[{'OK' if github_live_enabled else 'BLOCKED'}] GitHub Issue Boundary  : {'Live write enabled' if github_live_enabled else 'Controlled sandbox simulation (Safe)'}")

    # 6. Docker
    docker_available = shutil.which("docker") is not None
    print(f"[{'OK' if docker_available else 'BLOCKED'}] Docker CLI Available   : {'Yes' if docker_available else 'No (Local Python run active)'}")

    # 7. Cloud Run Policy
    print(f"[INTENTIONAL] Cloud Run / PubSub: Intentionally skipped (Zero billing account policy)")
    print("=======================================================\n")

    return python_ok and ortools_ok and genai_ok


if __name__ == "__main__":
    success = run_preflight()
    sys.exit(0 if success else 1)
