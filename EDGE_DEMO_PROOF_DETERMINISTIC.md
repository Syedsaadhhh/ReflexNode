# EDGE DEMO PROOF — Reflex Node

## Structured Evidence
```json
{
  "product": "Reflex Node",
  "engine": "Fallback Assembly",
  "detector": "Back-Runner Signal Bridge",
  "profile_id": "local-release",
  "execution_mode": "deterministic",
  "selected_persistence_backend": "sqlite",
  "mission_id": "mission_edge_1788213942268",
  "trace_id": "trc_68f81ee4",
  "correlation_id": "corr_edge_400f25ac",
  "browser_connected_during_detection": false,
  "initial_health_status": 503,
  "final_health_status": 200,
  "initial_revision": "rev_v1.0.0",
  "final_revision": "rev_v0.9.9",
  "manifest_before_hash": "4cb1f08cc7be0a55a37c9c62e8772922c8a7a8122875f0d52390650d16a73df1",
  "manifest_after_hash": "489aedc644cc4e8f8f75a8493a12ac410984962a68b1812a30a6750759cdf7a0",
  "initial_pid": 11088,
  "final_pid": 8284,
  "assigned_port": 8091,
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
  "notifications_count": 3,
  "completed_actions_count": 5,
  "gemini_bids_count": 0,
  "deterministic_bids_count": 8,
  "fallback_bids_count": 0,
  "effective_model_ids": [
    "deterministic_baseline"
  ],
  "firestore_proof_document_path": "",
  "firestore_write_read_confirmed": false,
  "timestamp": 1788213963.870857
}
```

## Edge Release Execution Summary
- **Product**: `Reflex Node`
- **Recovery Engine**: `Fallback Assembly`
- **Signal Detector**: `Back-Runner Signal Bridge`
- **Profile ID**: `local-release`
- **Browser Connected During Detection**: `False (Headless Background Detection)`
- **Dynamic Port**: `8091`
- **PID Lifecycle**: `11088 -> 8284`
- **HTTP Health Transition**: `HTTP 503 -> HTTP 200`
- **Release Revision Transition**: `rev_v1.0.0 -> rev_v0.9.9`
- **Manifest SHA-256 Before**: `4cb1f08cc7be0a55a37c9c62e8772922c8a7a8122875f0d52390650d16a73df1`
- **Manifest SHA-256 After**: `489aedc644cc4e8f8f75a8493a12ac410984962a68b1812a30a6750759cdf7a0`
- **Notifications Dispatched**: `3`
- **First Coalition**: `['investigator', 'repair', 'release']`
- **Second Coalition (Re-Auction)**: `['investigator', 'release', 'scope']`
- **Model / Provider**: `deterministic-baseline`
- **Final Mission Status**: `GREEN`
- **Runtime Duration**: `20.80s`

---

## Subsystem Ledger
- **Child Process & Health Check**: **PASSED** (Real FastAPI subprocess on dynamic loopback port)
- **HTTP 503 -> 200 Transition**: **PASSED**
- **Manifest Rollback Action**: **PASSED** (Allowlisted atomic file restore)
- **Owned Process Restart**: **PASSED** (PID transition verified)
- **Deterministic Solver**: **PASSED** (OR-Tools CP-SAT)
- **Live Gemini (3.5+)**: **BLOCKED / NOT_TESTED_IN_THIS_RUN**
- **Google Cloud Firestore**: **BLOCKED / NOT_TESTED_IN_THIS_RUN**
