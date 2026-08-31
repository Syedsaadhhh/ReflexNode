# Reflex Node: demo proof

## Structured Evidence
```json
{
  "product": "Reflex Node",
  "engine": "Fallback Assembly",
  "detector": "Back-Runner Signal Bridge",
  "execution_mode": "deterministic",
  "selected_persistence_backend": "sqlite",
  "mission_id": "mission_seeded_001",
  "trace_id": "trc_86873164",
  "correlation_id": "corr_d65b1e21",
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
  "gemini_bids_count": 0,
  "deterministic_bids_count": 8,
  "fallback_bids_count": 0,
  "effective_model_ids": [
    "deterministic_baseline"
  ],
  "firestore_proof_document_path": "",
  "firestore_write_read_confirmed": false,
  "process_exit_code": 1,
  "timestamp": 1788199021.4833236
}
```

## Latest Golden Run Summary
- **Product**: `Reflex Node`
- **Recovery Engine**: `Fallback Assembly`
- **Signal Bridge**: `Back-Runner Signal Bridge`
- **Trace ID**: `trc_86873164`
- **Correlation ID**: `corr_d65b1e21`
- **Mission ID**: `mission_seeded_001`
- **First Coalition IDs**: `['investigator', 'repair', 'release']`
- **Second Coalition IDs (Re-Award)**: `['investigator', 'release', 'scope']`
- **Child Process Exit**: `PID 236 (Exit Code: 1)`
- **Detection Fingerprint**: `51e8ac300e1c`
- **Autonomy Policy**: `Level 3 (Pre-Authorized Low-Risk Autonomous Recovery)`
- **Persistence Proof**: `SQLITE (mission_seeded_001 / world_version=9 / actions=5)`
- **Model / Provider**: `deterministic-baseline`
- **Bid Counts**: `Gemini=0, Deterministic=8, Fallback=0`
- **Total Runtime**: `12.65s`
- **Final Status**: `GREEN`
- **Deterministic Predicates**: `smoke_check_passed=True, critical_api_operational=True`

---

## What this run actually used
- **Deterministic Solver & Core Loop**: **PASSED** (OR-Tools CP-SAT + SQLite / Firestore + Ops Sandbox)
- **Signal Bridge Child Process**: **PASSED** (`scripts/demo_release_job.py` executed via `asyncio.create_subprocess_exec`)
- **Live Gemini API (3.5+)**: **BLOCKED / NOT_TESTED_IN_THIS_RUN**
- **Google Cloud Firestore**: **BLOCKED / NOT_TESTED_IN_THIS_RUN**
- **Live GitHub Write**: **BLOCKED (CONTROLLED)** (Controlled simulation mode active; live write disabled)
- **Local Container / Docker**: **BLOCKED** (Docker engine not installed on host machine)
- **Google Cloud Run / PubSub**: **BLOCKED (INTENTIONAL)** (Intentionally skipped: Zero billing account policy)
