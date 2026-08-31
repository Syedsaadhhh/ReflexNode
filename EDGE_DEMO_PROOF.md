# EDGE DEMO PROOF — Reflex Node

## Structured Evidence
```json
{
  "product": "Reflex Node",
  "engine": "Fallback Assembly",
  "detector": "Back-Runner Signal Bridge",
  "profile_id": "local-release",
  "execution_mode": "real_gemini",
  "selected_persistence_backend": "firestore",
  "mission_id": "mission_edge_1788199184536",
  "trace_id": "trc_58845d0a",
  "correlation_id": "corr_edge_0fbaead8",
  "browser_connected_during_detection": false,
  "initial_health_status": 503,
  "final_health_status": 200,
  "initial_revision": "rev_v1.0.0",
  "final_revision": "rev_v0.9.9",
  "manifest_before_hash": "4cb1f08cc7be0a55a37c9c62e8772922c8a7a8122875f0d52390650d16a73df1",
  "manifest_after_hash": "489aedc644cc4e8f8f75a8493a12ac410984962a68b1812a30a6750759cdf7a0",
  "initial_pid": 2428,
  "final_pid": 6948,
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
  "gemini_bids_count": 7,
  "deterministic_bids_count": 1,
  "fallback_bids_count": 0,
  "effective_model_ids": [
    "gemini-3.6-flash"
  ],
  "firestore_proof_document_path": "reflex_node_proof_runs/trc_58845d0a",
  "firestore_write_read_confirmed": true,
  "timestamp": 1788199325.4746077
}
```

## Edge Release Execution Summary
- **Product**: `Reflex Node`
- **Recovery Engine**: `Fallback Assembly`
- **Signal Detector**: `Back-Runner Signal Bridge`
- **Profile ID**: `local-release`
- **Browser Connected During Detection**: `False (Headless Background Detection)`
- **Dynamic Port**: `8091`
- **PID Lifecycle**: `2428 -> 6948`
- **HTTP Health Transition**: `HTTP 503 -> HTTP 200`
- **Release Revision Transition**: `rev_v1.0.0 -> rev_v0.9.9`
- **Manifest SHA-256 Before**: `4cb1f08cc7be0a55a37c9c62e8772922c8a7a8122875f0d52390650d16a73df1`
- **Manifest SHA-256 After**: `489aedc644cc4e8f8f75a8493a12ac410984962a68b1812a30a6750759cdf7a0`
- **Notifications Dispatched**: `3`
- **First Coalition**: `['investigator', 'repair', 'release']`
- **Second Coalition (Re-Auction)**: `['investigator', 'release', 'scope']`
- **Model / Provider**: `gemini-3.6-flash (Google GenAI SDK)`
- **Final Mission Status**: `GREEN`
- **Runtime Duration**: `97.28s`

---

## Subsystem Ledger
- **Child Process & Health Check**: **PASSED** (Real FastAPI subprocess on dynamic loopback port)
- **HTTP 503 -> 200 Transition**: **PASSED**
- **Manifest Rollback Action**: **PASSED** (Allowlisted atomic file restore)
- **Owned Process Restart**: **PASSED** (PID transition verified)
- **Deterministic Solver**: **PASSED** (OR-Tools CP-SAT)
- **Live Gemini (3.5+)**: **PASSED**
- **Google Cloud Firestore**: **PASSED**
