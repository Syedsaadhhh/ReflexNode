# Reflex Node — Autonomous Release-Recovery System

> **Track:** Taskmaster  
> **Pitch:** When a deadline-critical release process fails, Reflex Node detects it in the background, asks independent Gemini capability agents to bid for the recovery work, uses OR-Tools to assemble the smallest authorized crew, and reforms that crew automatically if its first plan fails.

![Reflex Node Architecture](docs/reflex-node-architecture.png)

---

## 1. Product Hierarchy

Reflex Node is structured into three clear architectural layers:

1. **Reflex Node**: The complete event-driven autonomous release-recovery product that monitors deployment pipelines, enforces execution policies, and actively mitigates deployment regressions.
2. **Fallback Assembly**: The multi-agent coalition-recovery engine inside Reflex Node. It solicits bids from specialized capability agents and uses Google OR-Tools CP-SAT integer programming to compute the minimum-risk, smallest-viable recovery crew.
3. **Back-Runner Signal Bridge**: The quiet background detection feature that executes and observes authorized release child processes, normalizes exit failures, deduplicates alarms, and activates Fallback Assembly at Autonomy Level 3.

---

## 2. The 20-Second Problem & Outcome

- **The Problem:** Software release processes fail under tight deadlines. Traditional automated rollback is a blunt instrument that throws away all new work, while human incident responders scramble to triage logs, diagnose regressions, coordinate hotfixes, and negotiate feature de-scoping under intense time pressure.
- **The Outcome:** **Reflex Node** watches release telemetry via the **Back-Runner Signal Bridge**. When a real release job fails, four independent Gemini capability agents evaluate incident logs and submit typed bids. Google OR-Tools CP-SAT computes the minimum-risk, smallest-feasible coalition. When an agent in the active crew fails mid-recovery, the system invalidates stale state and automatically re-auctions the mission—assembling a new coalition (Investigator + Scope + Release) that de-scopes optional features, rolls back to the last-good revision, verifies deterministic smoke predicates, and restores the release to GREEN.

---

## 3. Why an Agent is Required

Traditional CI/CD pipelines and fixed recovery scripts are rigid: they cannot perform root-cause reasoning on unstructured incident telemetry, formulate creative recovery hypotheses, or balance complex trade-offs between direct repair vs. feature de-scoping under moving deadlines. 

However, LLMs alone cannot be trusted with autonomous execution permissions. Reflex Node implements a strict **Intelligence vs. Determinism Boundary**:
- **Gemini / Google GenAI SDK Owns:** Failure interpretation, explanation of threatened release commitments, domain-specific bid/decline rationale, and candidate actions within authorized capability boundaries.
- **Deterministic Code Owns:** Child-process signal capture, deduplication, schema validation, OR-Tools CP-SAT coalition optimization, world-version Compare-And-Swap (CAS), execution policy authorization, action idempotency, sandbox state mutation, and smoke test verification. Gemini is **never** permitted to grant itself permissions, waive required release predicates, or declare success.

---

## 4. Google Technologies Used

- **Primary Gemini Model:** `gemini-3.5-flash` via `google-genai` (v2.3.0) with Pydantic structured output.
- **Model Fallback Policy:** Strict Gemini 3.5+ generation validator (`is_gemini_35_or_newer`). Model fallback is disabled by default unless an explicitly configured, verified Gemini 3.5+ model is provided. Legacy and Gemini 3.0 preview models are rejected.
- **Google Agent Framework:** Google GenAI SDK (`google-genai`).
- **Cloud Infrastructure Service:** Google Cloud Firestore (Project `reflexnode-2787c` / `(default)` database) with Application Default Credentials (ADC) and atomic transactional CAS updates.
- **Constraint Solver:** Google OR-Tools CP-SAT (`ortools` v9.15.6755).

---

## 5. Real vs. Controlled vs. Blocked Subsystems

| Subsystem | Mode | Verification Evidence |
| :--- | :--- | :--- |
| **Back-Runner Signal Bridge** | **REAL** | Spawns real child process (`scripts/demo_release_job.py`) via `asyncio.create_subprocess_exec`, monitors PID, exit code, and bounded stderr. |
| **Deduplication Engine** | **REAL** | SHA-256 fingerprinting prevents duplicate alarms within a configurable cooldown window. |
| **Coalition Optimization** | **REAL** | Deterministic Google OR-Tools CP-SAT solving an exact integer programming formulation. |
| **Agent Bidders** | **REAL** | Four separate Gemini capability agent instances implemented with the Google GenAI SDK (with distinct session IDs, system instructions, and tool allowlists). |
| **Execution Policy & CAS** | **REAL** | Strict deterministic validator checks award status, actor membership, tool scopes, and atomic world-version compare-and-swap on every state transition. |
| **Crash Recovery & Idempotency** | **REAL** | Reconciler replays `Action.after` snapshots and restores operational sandbox state; duplicate executions return cached receipts with zero repeat mutation. |
| **Google Cloud Firestore** | **REAL** | Live cloud persistence and proof runs on Google Cloud project `reflexnode-2787c` verified with `scripts/verify_firestore_roundtrip.py`. |
| **Local Runtime** | **REAL** | Agent runtime executes locally via FastAPI and SSE stream unless separately deployed to a container or server. |
| **GitHub Integration** | **CONTROLLED** | Controlled simulation mode by default with stable mission markers and receipts; live writes are guarded and disabled unless `ENABLE_GITHUB_WRITE=true`. |
| **Cloud Run / PubSub** | **INTENTIONALLY BLOCKED** | Intentionally skipped due to zero-billing account policy. Local SSE transport and FastAPI process active. |

---

## 6. As-Built Architecture

```mermaid
flowchart TD
    subgraph SignalBridge ["Back-Runner Signal Bridge"]
        Proc["Child Process<br/>(demo_release_job.py)"]
        Adapter["ReleaseProcessAdapter<br/>(asyncio.subprocess)"]
        Detector["DeploymentFailureDetector"]
        Dedupe["SignalDeduplicator<br/>(Fingerprint & Cooldown)"]
        Policy["Autonomy Policy<br/>(Level 3 Pre-Authorized)"]
    end

    subgraph UI ["Judge Presentation UI (FastAPI + SSE Stream)"]
        UI_Strip[Mission Strip & CAS Counter]
        UI_BR[Back-Runner Contextual Card]
        UI_Roster[4 Agent Roster Cards]
        UI_Solver[OR-Tools CP-SAT Evidence Panel]
        UI_Receipts[Idempotent Receipts Ledger]
        UI_Timeline[Reactive Event Timeline]
    end

    subgraph Runtime ["Reflex Node Core Runtime (Local Async)"]
        Orch[Mission Orchestrator]
        StateMach[State Machine Validator]
        ExecPolicy[Deterministic Execution Policy]
        Reconciler[Startup & Crash Reconciler]
    end

    subgraph Agents ["Four Gemini Capability Agents (Google GenAI SDK)"]
        Agent_Inv["Investigator Agent<br/>(diagnose_failure, map_commitments)"]
        Agent_Rep["Repair Agent<br/>(create_repair_work_item, hotfix)"]
        Agent_Rel["Release Agent<br/>(rollback_last_good, run_smoke_check)"]
        Agent_Sco["Scope Agent<br/>(remove_optional_scope, manifest)"]
    end

    subgraph Broker ["Fallback Assembly Broker & Solver"]
        Auction[Auction House]
        CPSAT["Google OR-Tools CP-SAT<br/>(CoalitionSelector)"]
    end

    subgraph Persistence ["Dual Persistence Options"]
        Store_FS["Google Cloud Firestore<br/>(Live Cloud Infrastructure: reflexnode-2787c)"]
        Store_SQL["SQLite with CAS<br/>(Local / Offline Mode)"]
    end

    UI -->|Start Release Rehearsal| Adapter
    Proc -->|Exit Code & Telemetry| Adapter
    Adapter --> Detector
    Detector --> Dedupe
    Dedupe --> Policy
    Policy -->|Trigger Recovery| Orch

    Orch --> StateMach
    Orch --> Auction
    Auction -->|Concurrent Request| Agents
    Agents -->|Typed Bids (source: gemini, model: gemini-3.5-flash)| Auction
    Auction --> CPSAT
    CPSAT -->|Award + Evidence| Orch
    Orch --> ExecPolicy
    ExecPolicy -->|CAS Atomic Mutations| Persistence
    Orch -->|SSE Stream| UI
```

---

## 7. Repository Structure

```text
ReflexNode/
├── app/
│   ├── adapters/          # Persistence (Firestore, SQLite) and Sandbox
│   ├── agents/            # Four Gemini Capability Agents, Cards, and 3.5+ Validator
│   ├── broker/            # Auction House & OR-Tools CP-SAT Solver
│   ├── detection/         # Back-Runner Signal Bridge & Subprocess Adapter
│   ├── domain/            # Domain models (Mission, Bid, Award, Action)
│   ├── execution/         # Orchestrator, Execution Policy, Reconciler
│   ├── ui/                # Reactive Single-Page Judge UI
│   ├── config.py          # Secret-safe configuration & redaction
│   ├── metadata.py        # Canonical product metadata
│   └── main.py            # FastAPI entry point & SSE server
├── docs/
│   └── reflex-node-architecture.png  # High-resolution architecture diagram
├── scripts/
│   ├── demo_release_job.py            # Real child process release command
│   ├── preflight.py                   # Preflight environment check
│   ├── verify_live_gemini.py          # Live Gemini 3.5+ bidding verification
│   ├── verify_firestore_roundtrip.py  # Live Firestore read/write/CAS proof
│   ├── run_golden_demo.py             # Headless golden demo runner
│   ├── verify_demo_proof.py           # Structured proof automated verification
│   └── secret_scan.py                 # Read-only secret scanner with safe metadata reporting
├── tests/                             # 43 comprehensive unit & regression tests
├── .env.example                       # Blank configuration template
├── .gitignore                         # Secret and cache ignore rules
├── LICENSE                            # MIT License (Syed Muhammad Saad)
├── SECURITY.md                        # Zero-secret and vulnerability policy
├── THIRD_PARTY_NOTICES.md             # Open source dependency notices
├── BUILD_STATUS.md                    # Build status ledger
├── DEMO_PROOF.md                      # Golden demo execution proof
├── FINAL_BACKEND_LOCK.md              # Final gate audit ledger
└── README.md                          # Main documentation
```

---

## 8. Quickstart & Local Setup

### 1. Requirements & Installation
- Supported Python: **Python >= 3.10** (Tested on Python 3.10–3.14)

```bash
# Clone repository
git clone https://github.com/Syedsaadhhh/ReflexNode.git
cd ReflexNode

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Configuration
Copy `.env.example` to `.env` and configure your credentials:
```dotenv
GEMINI_API_KEY=your_gemini_api_key_here
GOOGLE_CLOUD_PROJECT=reflexnode-2787c
FIRESTORE_DATABASE=(default)
STATE_BACKEND=sqlite
EVENT_TRANSPORT=local
```

### 3. Run Preflight Check
```bash
python scripts/preflight.py
```

### 4. Run Full Test Suite (43 Tests)
```bash
pytest -q
```

### 5. Verify Live Gemini Bidding (Google GenAI SDK)
```bash
python scripts/verify_live_gemini.py
```

### 6. Verify Google Cloud Firestore Persistence
```bash
# Authenticate via Google Application Default Credentials
gcloud auth application-default login

# Run live Firestore verification
python scripts/verify_firestore_roundtrip.py
```

### 7. Run Headless Golden Demo
```bash
# Deterministic local run
python scripts/run_golden_demo.py --deterministic

# Live Gemini (3.5+) + Firestore run
python scripts/run_golden_demo.py --real-gemini --backend=firestore
```

### 8. Verify Proof Artifacts
```bash
python scripts/verify_demo_proof.py
```

### 9. Launch Interactive Judge UI
```bash
python app/main.py
```
Open **`http://localhost:8000`** in your browser and click **`START RELEASE REHEARSAL`**.

---

## 9. Claim → File → Test → Evidence Map

| Claim | Source File | Test File | Verification Evidence |
| :--- | :--- | :--- | :--- |
| **Real child process failure detection** | `app/detection/release_process.py` | `tests/test_backrunner_detection.py` | `test_nonzero_exit_produces_normalized_detection` PASSED |
| **Smoke check receipt enforcement** | `app/detection/backrunner.py` | `tests/test_truth_enforcement.py` | `test_backrunner_rejects_green_without_smoke_check_receipt` PASSED |
| **Gemini 3.5+ generation validator** | `app/agents/model_validator.py` | `tests/test_truth_enforcement.py` | `test_gemini_model_generation_validation` PASSED |
| **Gemini 3.0 preview rejection** | `scripts/verify_demo_proof.py` | `tests/test_truth_enforcement.py` | `test_proof_verification_rejects_gemini_30_only_models` PASSED |
| **Read-only secret scanner** | `scripts/secret_scan.py` | `tests/test_truth_enforcement.py` | `test_secret_scanner_is_strictly_read_only` PASSED |
| **Graceful infeasible re-auction** | `app/execution/orchestrator.py` | `tests/test_truth_enforcement.py` | `test_infeasible_reauction_returns_structured_failure_without_exception` PASSED |
| **Runtime CAS on all transitions** | `app/execution/orchestrator.py` | `tests/test_truth_enforcement.py` | `test_recovery_executes_real_cas_operations` (8 sequential CAS calls verified) |
| **Exact sandbox restart reconstruction** | `app/execution/reconciler.py` | `tests/test_truth_enforcement.py` | `test_reconciler_reconstructs_exact_sandbox_snapshot_without_reexecution` PASSED |
| **Four separate GenAI SDK agents** | `app/agents/factory.py` | `tests/test_factory_agents.py` | `test_four_separate_agents_with_distinct_identity` PASSED |
| **Live Firestore Roundtrip & CAS** | `app/adapters/firestore_store.py` | `scripts/verify_firestore_roundtrip.py` | `verify_firestore` PASSED |
| **Structured proof anti-contradiction** | `scripts/verify_demo_proof.py` | `tests/test_truth_enforcement.py` | `test_proof_verification_rejects_contradictions` PASSED |

---

## 10. License

This project is licensed under the MIT License — see the [`LICENSE`](LICENSE) file for details.  
Copyright (c) 2026 Syed Muhammad Saad.
