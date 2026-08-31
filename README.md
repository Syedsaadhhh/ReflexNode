# Reflex Node

> **Autonomous release-recovery agent with deterministic multi-agent coalition reassembly.**  
> *Track:* **Taskmaster** | *Operating Surface:* **Assembly Bay** | *Internal Recovery Engine:* **Fallback Assembly** | *Detector:* **Back-Runner Signal Bridge**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg)](https://fastapi.tiangolo.com)
[![React 18](https://img.shields.io/badge/React-18.3+-61dafb.svg)](https://react.dev/)
[![Google GenAI SDK](https://img.shields.io/badge/Google_GenAI-Gemini_3.6_Flash-8E75B2.svg)](https://ai.google.dev/)
[![Google OR-Tools](https://img.shields.io/badge/OR--Tools-CP--SAT_Solver-EA4335.svg)](https://developers.google.com/optimization)
[![Google Cloud Firestore](https://img.shields.io/badge/Google_Cloud-Firestore_Verified-4285F4.svg)](https://cloud.google.com/firestore)
[![Tests](https://img.shields.io/badge/tests-54_passed-brightgreen.svg)](tests/)

---

## 1. Executive Summary

Most deployment recovery tools start with a human: someone notices a broken release, investigates logs, decides on a rollback, and manually clicks retry.

**Reflex Node** starts from a different premise: **What happens when nobody is there?**

> *"As a solo builder, a failed release makes me the investigator, operator, and reviewer at the same time. I built Reflex Node as the bounded recovery teammate I do not otherwise have."*
> — **Syed Muhammad Saad**, Creator of Reflex Node

Reflex Node is an autonomous software release reliability agent running locally as a foreground daemon (`reflexd`) or interactive operator panel (**Assembly Bay**). It owns configured releases from initial launch through continuous HTTP health verification. When a background release degrades, Reflex Node detects the failure without requiring an open browser, solicits capability bids from independent Gemini agents, computes the optimal minimal recovery crew via Google OR-Tools CP-SAT integer programming, and autonomously decommits and reassembles a replacement crew if its first recovery plan fails.

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                                    REFLEX NODE                                         │
│                                                                                        │
│   Windows Target Workload (Controlled Reference: examples/release_target/service.py)   │
│     ├── Dynamically Assigned Loopback Port (127.0.0.1:<port>)                          │
│     └── Candidate Release returns HTTP 503 (OPTIONAL_COMPONENT_CONFIG_MISSING)         │
│                                      │                                                 │
│                                      ▼                                                 │
│   Back-Runner Signal Bridge (app/detection/backrunner.py)                              │
│     ├── Headless background detection (Zero browser dependency)                        │
│     ├── Native Windows OS Toast Notification dispatched                                │
│     └── Pre-Authorized Autonomy Policy Level 3 engages                                 │
│                                      │                                                 │
│                                      ▼                                                 │
│   Fallback Assembly Engine (Multi-Agent Bidding & Solver)                              │
│     ├── 4 Gemini Capability Agents: Investigator, Repair, Scope, Release               │
│     ├── Google OR-Tools CP-SAT Solver commits Award 1: [investigator, repair, release] │
│     ├── Invalidation Event: Repair agent becomes unavailable                           │
│     ├── Automatic De-commitment & Re-Auction -> Award 2: [investigator, release, scope]│
│     └── Scope Agent de-scopes optional feature & updates release_manifest.json         │
│                                      │                                                 │
│                                      ▼                                                 │
│   Deterministic Safe Action Kernel (app/edge/safe_actions.py)                          │
│     ├── Atomic manifest replace (.tmp_* -> release_manifest.json with SHA-256 update)  │
│     ├── Owned child process restart (PID A -> PID B on assigned loopback port)         │
│     └── Real HTTP probe verifies HTTP 200 (HEALTHY, rev_v0.9.9)                        │
│                                      │                                                 │
│                                      ▼                                                 │
│   State Machine & Telemetry (SQLite WAL + Google Cloud Firestore)                      │
│     ├── World Version transitions monotonically (1 -> 9 = GREEN)                       │
│     ├── Physical RecoveryReceipt sealed locally & read back from Firestore             │
│     └── Assembly Bay React 18 SPA visualizes live truth over Server-Sent Events (SSE)  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 2. The Complete 12-Stage Edge Release Workflow

Reflex Node executes a verified end-to-end autonomous vertical slice:

1. **Job Launch**: Reflex Node launches a real FastAPI reference service (`examples/release_target/service.py`) on a dynamically allocated loopback port (`127.0.0.1:<assigned_port>`) and issues a `ProcessOwnershipToken`.
2. **Failure Observation**: Candidate release manifest specifies `rev_v1.0.0` with unconfigured `advanced_analytics_v2`. The service probe returns **HTTP 503** (`OPTIONAL_COMPONENT_CONFIG_MISSING`).
3. **Background Signal Detection**: Back-Runner Signal Bridge normalizes the signal into a `Detection` and checks deduplication without requiring any browser windows open.
4. **OS Notification**: A native Windows toast notification is dispatched via PowerShell:
   `"Release health check failed | reflex-reference-service - rev_v1.0.0 | HTTP 503"`.
5. **Autonomy Policy Level 3**: The system pre-authorizes autonomous recovery and transitions the mission state to `THREATENED` (World Version 2).
6. **Gemini Capability Bidding**: The mission is translated into required capabilities (`diagnose_failure`, `map_threatened_commitments`, `create_repair_work_item`, `rollback_last_good`, `run_smoke_check`). Four independent Gemini capability agents submit structured bids via the **Google GenAI SDK** using `gemini-3.6-flash`.
7. **OR-Tools CP-SAT Assembly (Award 1)**: The integer programming solver selects the smallest viable coalition covering all required capabilities with minimal cumulative risk: **`[investigator, repair, release]`** (Award 1).
8. **State Fracture & Invalidation**: During execution, an injected condition makes the Repair agent unavailable. Reflex Node detects the decommitment, invalidates Award 1, and emits a Windows notification: `"Recovery plan changed | Repair became unavailable"`.
9. **Autonomous Re-Auction (Award 2)**: Without human intervention, remaining eligible capabilities re-bid. OR-Tools recomputes the optimal coalition against the new world state, selecting **`[investigator, release, scope]`** (Award 2).
10. **Atomic Manifest Recovery**: Scope Agent removes `advanced_analytics_v2` and restores baseline revision `rev_v0.9.9`. `SafeEdgeActionExecutor` writes the new manifest to a temporary file before atomically replacing `release_manifest.json` on disk and recording the new SHA-256 digest.
11. **Owned Process Restart**: Reflex Node terminates the owned child process (`PID A`) and starts a new process (`PID B`) bound to the assigned loopback port.
12. **Physical Health Verification & GREEN**: Reflex Node queries `http://127.0.0.1:<port>/health`. The probe returns **HTTP 200** (`status="healthy"`, `revision="rev_v0.9.9"`). Mission state advances via atomic Compare-And-Swap (CAS) to **`GREEN`** (World Version 9), and a cryptographic `RecoveryReceipt` is sealed.

---

## 3. Architecture Diagram

![Reflex Node Architecture](docs/reflex-node-architecture.png)

---

## 4. Product Hierarchy

The Reflex Node product hierarchy is strictly locked:

| Level | Component | Role & Scope |
| :--- | :--- | :--- |
| **1. Public Product** | **Reflex Node** | The complete event-driven autonomous release-recovery product. |
| **2. Visual Surface** | **Assembly Bay** | The real-time React 18 / TypeScript / Tailwind CSS operator panel. |
| **3. Recovery Engine** | **Fallback Assembly** | Multi-agent capability bidding, OR-Tools CP-SAT coalition optimization, and decommitment handling. |
| **4. Signal Detector** | **Back-Runner Signal Bridge** | Quiet background process detection, HTTP health probing, deduplication, and OS notification dispatch. |

---

## 5. Subsystems & Verification Ledger

| Subsystem | Implementation | Verification Status |
| :--- | :--- | :--- |
| **Edge Subprocess Runner** | `app/edge/process_runner.py` | **VERIFIED LIVE** (Real FastAPI subprocess, PID lifecycle) |
| **Dynamic Port Allocator** | `app/edge/process_runner.py` | **VERIFIED LIVE** (`127.0.0.1:0` dynamic allocation) |
| **HTTP Health Checker** | `app/edge/health.py` | **VERIFIED LIVE** (Strict loopback validation, HTTP 503 $\rightarrow$ 200) |
| **Atomic File Recovery** | `app/edge/safe_actions.py` | **VERIFIED LIVE** (SHA-256 before/after digest verification) |
| **Windows OS Notifications** | `app/edge/notifications.py` | **VERIFIED LIVE** (PowerShell base64 toast dispatch & dedupe) |
| **OR-Tools Coalition Solver** | `app/broker/solver.py` | **VERIFIED LIVE** (Optimal CP-SAT IP solution in $<50\text{ms}$) |
| **Gemini Capability Agents** | `app/agents/` | **VERIFIED LIVE** (`gemini-3.6-flash` via Google GenAI SDK) |
| **SQLite Authoritative State** | `app/adapters/sqlite_store.py`| **VERIFIED LIVE** (WAL mode with atomic CAS & retries) |
| **Google Cloud Firestore** | `app/adapters/firestore_store.py`| **VERIFIED LIVE** (Project: `reflexnode-2787c` write & read-back) |
| **Assembly Bay SPA** | `frontend/` | **VERIFIED LIVE** (React 18 + TS + Vite + Tailwind + SSE) |
| **Adversarial Test Suite** | `tests/test_edge_runtime.py` | **VERIFIED LIVE** (54 passing pytest tests) |
| **Secret Redaction Scanner** | `scripts/secret_scan.py` | **VERIFIED LIVE** (0 leaked keys or credentials) |

---

## 6. Repository Layout

```text
ReflexNode/
├── app/
│   ├── adapters/               # SQLite WAL & Google Cloud Firestore persistence stores
│   ├── agents/                 # Gemini capability agents (Investigator, Repair, Scope, Release)
│   ├── broker/                 # Auction house & OR-Tools CP-SAT coalition solver
│   ├── detection/              # Back-Runner Signal Bridge & deployment failure detector
│   ├── domain/                 # Core domain models (Mission, WorkPackage, Award, Event)
│   ├── edge/                   # Edge Runtime (Daemon, CLI, Health, Process Runner, Safe Actions)
│   │   ├── approvals.py        # Approval policies and tracking
│   │   ├── cli.py              # reflex CLI interface
│   │   ├── config.py           # reflex.yaml parser & security validator
│   │   ├── daemon.py           # reflexd foreground daemon with single-instance lock
│   │   ├── health.py           # Async loopback HTTP health check client
│   │   ├── models.py           # Typed Pydantic edge models
│   │   ├── notifications.py    # Windows toast notification dispatcher
│   │   ├── process_runner.py   # Subprocess runner & dynamic port allocator
│   │   ├── redaction.py        # Centralized secret redaction boundary
│   │   ├── registry.py         # Workspace profile registry
│   │   └── safe_actions.py     # Atomic manifest recovery & restart executor
│   ├── execution/              # Mission orchestrator & state reconciliation engine
│   └── main.py                 # FastAPI backend, SSE telemetry stream, and SPA static server
├── frontend/                   # Assembly Bay React 18 Single-Page Application
│   ├── src/
│   │   ├── components/         # TopBar, AutonomyRail, MissionStage, AssemblyField, Telemetry
│   │   ├── context/            # Central MissionContext & live event reducer
│   │   ├── hooks/              # Resilient useSSE streaming hook
│   │   ├── types/              # TypeScript domain types
│   │   ├── App.tsx             # Assembly Bay layout root
│   │   └── main.tsx            # React 18 mount entrypoint
│   ├── dist/                   # Production-compiled static assets served by FastAPI
│   └── vite.config.ts          # Vite bundler configuration
├── examples/
│   └── release_target/         # Reference candidate release target (FastAPI microservice)
├── scripts/                    # Verification, runner, and forensic inspection scripts
├── tests/                      # 54 comprehensive adversarial unit and integration tests
├── reflex.yaml                 # Job profiles & health check declarations
├── requirements.txt            # Locked Python runtime dependencies
└── pyproject.toml              # Modern package & build metadata
```

---

## 7. Quick Start & Verification

### Prerequisites
- Python 3.11+
- Node.js 18+ and npm
- Windows 10/11 (for native toast notifications) or Linux/macOS

### 1. Install Dependencies
```bash
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
```

### 2. Run Test Suite
```bash
pytest -q
```

### 3. Run Secret Redaction Scanner
```bash
python scripts/secret_scan.py
```

### 4. Execute Deterministic Edge Release Run
```bash
python scripts/run_edge_release.py --deterministic
python scripts/verify_edge_proof.py --proof-file edge_proof_deterministic.json
```

### 5. Launch Assembly Bay Operator Surface
```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)** in your browser. Click **LAUNCH REGISTERED RELEASE** to trigger autonomous recovery. Click **RE-ARM REFERENCE RUN** to re-arm the clean reference state.

---

## 8. License & Attribution

- **Product**: Reflex Node
- **Track**: Taskmaster
- **Author & License Holder**: Syed Muhammad Saad
- **License**: MIT License (c) 2026 Syed Muhammad Saad
