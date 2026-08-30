# Security Policy — Reflex Node

## 1. Credential Safety & Zero-Secret Policy

Reflex Node enforces strict confidentiality boundaries:
- **No Hardcoded Secrets**: All API keys, tokens, and credentials are read from environment variables or Application Default Credentials (ADC).
- **Google ADC Authentication**: Google Cloud Firestore authenticates exclusively via Google Application Default Credentials (`gcloud auth application-default login`). No service-account JSON keys are required in the codebase.
- **Log & Telemetry Redaction**: The [`app/config.py`](app/config.py) module includes automated pattern redaction (`redact_secrets`) for Google API keys, GitHub personal access tokens, and Authorization headers in structured telemetry.
- **Git Ignore Safeguards**: Local `.env` files, `.db` SQLite databases, service-account keys, and cache directories are permanently excluded in `.gitignore`.

---

## 2. Intelligence vs. Deterministic Execution Boundaries

To prevent unauthorized prompt-injection or privilege escalation:
1. **No Direct Execution by LLM**: Capability agents evaluate failure signals and submit typed, structured proposals (bids) only. They have zero direct execution privileges over the environment.
2. **Deterministic Constraint Optimization**: Bids are validated and assembled into minimal viable recovery crews using Google OR-Tools CP-SAT integer programming.
3. **Execution Policy Enforcement**: Every state mutation must be pre-authorized by [`ExecutionPolicy`](app/execution/policy.py), which verifies active award validity, coalition membership, tool scope allowlists, and atomic Compare-And-Swap (CAS) world versions.
4. **Idempotent Ops Sandbox**: All mutations execute with unique idempotency keys and generate immutable audit receipts.

---

## 3. Reporting a Vulnerability

If you discover a security vulnerability or credential leak within this repository, please disclose it responsibly:
- **Maintainer**: Syed Muhammad Saad
- **Email**: `syesaad159@gmail.com`
- Please do not open public GitHub issues for security vulnerabilities.
