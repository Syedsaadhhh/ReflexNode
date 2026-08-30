# DEMO PROOF — Reflex Node

## Latest Golden Run Evidence
- **Product**: `Reflex Node`
- **Recovery Engine**: `Fallback Assembly`
- **Signal Bridge**: `Back-Runner Signal Bridge`
- **Trace ID**: `trc_90a6da33`
- **Correlation ID**: `corr_720dcdef`
- **Mission ID**: `mission_seeded_001`
- **First Coalition IDs**: `['investigator', 'repair', 'release']`
- **Second Coalition IDs (Re-Award)**: `['investigator', 'release', 'scope']`
- **Child Process Exit**: `PID 9200 (Exit Code: 1)`
- **Detection Fingerprint**: `51e8ac300e1c`
- **Autonomy Policy**: `Level 3 (Pre-Authorized Low-Risk Autonomous Recovery)`
- **Persistence Proof**: `FIRESTORE (mission_seeded_001 / world_version=9 / actions=5)`
- **Model / Provider**: `gemini-3.5-flash (Google GenAI SDK)`
- **Bid Counts**: `Gemini=7, Deterministic=25, Fallback=0`
- **Total Runtime**: `77.08s`
- **Final Status**: `GREEN`
- **Deterministic Predicates**: `smoke_check_passed=True, critical_api_operational=True`

---

## Integration Proof Ledger
- **Deterministic Solver & Core Loop**: **PASSED** (OR-Tools CP-SAT + SQLite / Firestore + Ops Sandbox)
- **Signal Bridge Child Process**: **PASSED** (`scripts/demo_release_job.py` executed via `asyncio.create_subprocess_exec`)
- **Live Gemini API**: **PASSED**
- **Google Cloud Firestore**: **PASSED**
- **Live GitHub Write**: **BLOCKED** (Controlled simulation mode active; GITHUB_TOKEN not enabled for write)
- **Local Container / Docker**: **BLOCKED** (Docker engine not installed on host machine)
- **Google Cloud Run / PubSub**: **BLOCKED** (Intentionally skipped: Zero billing account policy)
