# Reflex Node — Public Product Architecture & Front Door Contract

This document defines the three-surface product architecture for Reflex Node.

---

## 1. Three-Surface Product Architecture

```text
┌─────────────────────────────────────────────────────────────┐
│ 1. Public Hosted Front Door (Firebase Hosting - Spark/Static)│
│    - Explains product, architecture, and threat model       │
│    - Displays verified run summaries and evidence digests   │
│    - Provides GitHub clone and local installation guide     │
│    - Zero computer access / Zero secret-bearing API access   │
└─────────────────────────────────────────────────────────────┘
                               ▲
                               │ Outbound Proof Sync (Read-Only)
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ 2. Local Edge Runtime (reflex / reflexd)                     │
│    - Autonomous daemon owning registered software releases  │
│    - Observes real child processes on dynamic loopback ports│
│    - Dispatches Windows / console notifications             │
│    - Runs Fallback Assembly & OR-Tools CP-SAT solver        │
│    - Enforces deterministic safety kernel & workspace limits│
│    - Local SQLite authoritative state & outbound Firestore  │
└─────────────────────────────────────────────────────────────┘
                               ▲
                               │ Loopback Localhost (127.0.0.1)
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ 3. Local Assembly Bay (http://127.0.0.1:8000)                │
│    - Local operator inspection and control panel            │
│    - Real-time SSE telemetry & mission state machine stream │
│    - Shows bid roster, coalition IP solver evidence, receipts│
│    - Independent: Closing browser never stops Edge Runtime  │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Surface 1: Public Hosted Front Door
- **Platform:** Static Firebase Hosting (or equivalent zero-billing host).
- **Purpose:** Public landing page for judges, developers, and operators to understand the product, view verifiable proof runs, inspect the architecture, and get setup instructions.
- **Security Boundaries:**
  - Strictly read-only and informative.
  - Never attempts to connect to or control a remote visitor's machine.
  - Contains zero API keys, private tokens, or writable Firestore access credentials.
  - Downloadable artifacts are distributed via GitHub Releases or repository instructions.

---

## 3. Surface 2: Local Edge Runtime
- **Entry Points:** `reflex` (CLI) and `reflexd` (foreground daemon).
- **Purpose:** The actual autonomous software release reliability agent running on the developer or build machine.
- **Responsibilities:**
  - Owns registered workspaces and profiles (defined in `reflex.yaml`).
  - Launches real child services via `asyncio.create_subprocess_exec` on dynamically assigned loopback ports.
  - Detects runtime failures (HTTP 503, nonzero exit, crashes) in the background with zero browser windows open.
  - Dispatches native Windows notifications.
  - Assembles and re-assembles multi-agent recovery crews via Fallback Assembly.
  - Applies allowlisted manifest modifications, restarts owned child processes, and verifies physical HTTP 200 health receipts.
  - Holds single-instance daemon lock (`reflexd.lock`).
  - Operates purely in non-root user space without requiring Administrator privileges.

---

## 4. Surface 3: Local Assembly Bay
- **URL:** `http://127.0.0.1:8000` (loopback only).
- **Purpose:** Interactive developer control and observability panel for inspecting live or historic recovery missions.
- **Key Properties:**
  - Real-time reactive updates over Server-Sent Events (SSE).
  - Mission inspection: status timeline, agent bid rationales, OR-Tools coalition decisions, action receipt hashes, and health transitions (HTTP 503 -> 200).
  - Independent lifecycle: Opening or closing the browser has zero effect on the running Edge daemon or active recovery missions.
