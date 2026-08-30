# DEMO PROOF — Reflex Node

## Structured Evidence
```json
{
  "product": "Reflex Node",
  "engine": "Fallback Assembly",
  "detector": "Back-Runner Signal Bridge",
  "execution_mode": "real_gemini",
  "selected_persistence_backend": "firestore",
  "mission_id": "mission_seeded_001",
  "trace_id": "trc_85ce47e5",
  "correlation_id": "corr_fbb6b004",
  "final_mission_status": "GREEN",
  "final_world_version": 9,
  "first_coalition": [
    "investigator",
    "repair",
    "release"
  ],
  "second_coalition": [
    "investigator",
    "release",
    "scope"
  ],
  "actual_predicate_results": {
    "smoke_check_passed": true,
    "critical_api_operational": true
  },
  "completed_actions_count": 5,
  "gemini_bids_count": 7,
  "deterministic_bids_count": 1,
  "fallback_bids_count": 0,
  "effective_model_ids": [
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
    "gemini-3-flash-preview",
    "gemini-3-flash-preview"
  ],
  "firestore_proof_document_path": "reflex_node_proof_runs/trc_85ce47e5",
  "firestore_write_read_confirmed": true,
  "process_exit_code": 1,
  "timestamp": 1788115444.137209
}
```

## Latest Golden Run Summary
- **Product**: `Reflex Node`
- **Recovery Engine**: `Fallback Assembly`
- **Signal Bridge**: `Back-Runner Signal Bridge`
- **Trace ID**: `trc_85ce47e5`
- **Correlation ID**: `corr_fbb6b004`
- **Mission ID**: `mission_seeded_001`
- **First Coalition IDs**: `['investigator', 'repair', 'release']`
- **Second Coalition IDs (Re-Award)**: `['investigator', 'release', 'scope']`
- **Child Process Exit**: `PID 8220 (Exit Code: 1)`
- **Detection Fingerprint**: `51e8ac300e1c`
- **Autonomy Policy**: `Level 3 (Pre-Authorized Low-Risk Autonomous Recovery)`
- **Persistence Proof**: `FIRESTORE (mission_seeded_001 / world_version=9 / actions=5)`
- **Model / Provider**: `gemini-3.5-flash (Google GenAI SDK)`
- **Bid Counts**: `Gemini=7, Deterministic=1, Fallback=0`
- **Total Runtime**: `64.03s`
- **Final Status**: `GREEN`
- **Deterministic Predicates**: `smoke_check_passed=True, critical_api_operational=True`

---

## Truth-Derived Subsystem Ledger
- **Deterministic Solver & Core Loop**: **PASSED** (OR-Tools CP-SAT + SQLite / Firestore + Ops Sandbox)
- **Signal Bridge Child Process**: **PASSED** (`scripts/demo_release_job.py` executed via `asyncio.create_subprocess_exec`)
- **Live Gemini API**: **PASSED**
- **Google Cloud Firestore**: **PASSED**
- **Live GitHub Write**: **BLOCKED (CONTROLLED)** (Controlled simulation mode active; live write disabled)
- **Local Container / Docker**: **BLOCKED** (Docker engine not installed on host machine)
- **Google Cloud Run / PubSub**: **BLOCKED (INTENTIONAL)** (Intentionally skipped: Zero billing account policy)
