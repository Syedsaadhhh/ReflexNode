# Reflex Node

Reflex Node is an autonomous recovery system for failed software releases.

When a release process exits with an error, Reflex Node turns the failure into a recovery mission. Four Gemini agents bid only on work they are allowed to perform. A deterministic OR-Tools solver chooses the smallest valid crew. If a selected agent becomes unavailable, the current award is invalidated and the work is auctioned again against the new state.

The demo ends only after the selected crew changes operational state, runs a smoke check, stores its receipts, and restores the mission to `GREEN`.

- **Hackathon track:** Taskmaster
- **Built by:** Syed Muhammad Saad
- **Started:** August 28, 2026

![Reflex Node architecture](docs/reflex-node-architecture.png)

## Why I built it

A failed release usually leaves a team choosing between two bad options: wait for the right people to coordinate manually, or run a fixed rollback script that cannot adjust when the situation changes.

I wanted to test a third option. Reflex Node gives the uncertain parts of the incident to Gemini, but keeps permissions, coalition selection, state transitions, and success checks in deterministic code. The agents can explain and bid. They cannot grant themselves access or declare the incident solved.

## Product names

The names describe different parts of the same product:

- **Reflex Node** is the complete application.
- **Fallback Assembly** is its agent auction and recovery engine.
- **Back-Runner Signal Bridge** watches the release process and opens a recovery mission when a real child process fails.

## What happens in the demo

1. Back-Runner starts a release job as a real child process.
2. The process exits with code `1` and writes structured failure evidence.
3. Four separate Gemini capability agents submit typed bids concurrently.
4. OR-Tools CP-SAT selects Investigator, Repair, and Release as the first valid crew.
5. The Repair agent becomes unavailable during recovery.
6. Compare-and-swap state checks mark the first award stale.
7. The work is auctioned again. Investigator, Scope, and Release become the new crew.
8. The crew removes the optional failing feature, rolls back to the last-good revision, and runs a smoke check.
9. Reflex Node emits `DETECTION_RESOLVED` only when the stored smoke-check receipt and deterministic predicates both pass.

This is a controlled release sandbox. The child process, agent calls, solver, state machine, Firestore writes, receipts, failure, and re-auction are real. GitHub issue mutation is simulated by default so a demo cannot modify an external repository by accident.

## Google stack

| Requirement | Implementation |
| --- | --- |
| Gemini 3.5 or newer | `gemini-3.6-flash` through the Gemini API |
| Google agent framework | Google GenAI SDK (`google-genai`) |
| Google Cloud infrastructure | Cloud Firestore in project `reflexnode-2787c` |
| Deterministic planning | Google OR-Tools CP-SAT |

The live proof committed in [`proof_evidence.json`](proof_evidence.json) records seven Gemini bids from `gemini-3.6-flash`, a completed Firestore write/read round trip, both recovery coalitions, and the final mission state.

## Safety boundary

Gemini handles:

- interpreting release evidence;
- deciding whether an agent can contribute;
- returning typed bid rationale;
- proposing capabilities inside that agent's allowlist.

Deterministic code handles:

- subprocess detection and alarm deduplication;
- Pydantic schema validation;
- coalition optimization;
- award and tool authorization;
- compare-and-swap state changes;
- idempotent action execution;
- smoke-check verification;
- the final `GREEN`, `FAILED`, or `DEGRADED` result.

Each action is checked against the active award, selected actor, tool allowlist, and expected world version before state is changed.

## Run locally

### 1. Clone and create an environment

```bash
git clone https://github.com/Syedsaadhhh/ReflexNode.git
cd ReflexNode
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

macOS or Linux:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

The application runs in deterministic SQLite mode without cloud credentials. Add credentials only when you want to reproduce the live Gemini and Firestore path.

### 2. Run the tests

```bash
python -m pytest -q
```

### 3. Run the repeatable headless demo

```bash
python scripts/run_golden_demo.py --deterministic --backend=memory --step-delay=0
python scripts/verify_demo_proof.py
```

### 4. Open the operator interface

```bash
python -m app.main
```

Open [http://localhost:8000](http://localhost:8000) and select **Start Release Rehearsal**.

`python app/main.py` is also supported from the repository root.

## Reproduce the Google Cloud path

Keep secrets in `.env`. The file is ignored by Git and should never be committed.

```dotenv
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.6-flash
GEMINI_FALLBACK_MODEL=
GOOGLE_CLOUD_PROJECT=reflexnode-2787c
FIRESTORE_DATABASE=(default)
STATE_BACKEND=firestore
EVENT_TRANSPORT=local
```

Authenticate Firestore with Application Default Credentials:

```bash
gcloud auth application-default login
gcloud auth application-default set-quota-project reflexnode-2787c
```

Then run:

```bash
python scripts/verify_live_gemini.py
python scripts/verify_firestore_roundtrip.py
python scripts/run_golden_demo.py --real-gemini --backend=firestore
python scripts/verify_demo_proof.py
```

The web server still runs locally because Cloud Run was not available without an active billing account. Firestore is the required Google Cloud infrastructure service used by this build. The demo video should show the matching Firestore proof document in Google Cloud Console.

## Real, controlled, and unavailable integrations

| Part | Current mode | Notes |
| --- | --- | --- |
| Child-process monitoring | Real | Uses `asyncio.create_subprocess_exec` and records PID, exit code, and bounded stderr. |
| Gemini agents | Real when a key is configured | Each bid records its source and exact model ID. Deterministic mode is available for repeatable local tests. |
| OR-Tools coalition solver | Real | Solves an exact capability-coverage problem for each auction. |
| Firestore | Real | Live persistence, transactional CAS, and proof-document read-back are implemented and verified. |
| SQLite | Real local fallback | Keeps local setup reproducible without cloud access. |
| GitHub issue write | Controlled simulation | Disabled by default behind `ENABLE_GITHUB_WRITE=false`. |
| Cloud Run and Pub/Sub | Not used | Billing could not be enabled, so neither service is claimed. |

## Repository map

```text
app/
  adapters/       Firestore, SQLite, event transport, GitHub boundary, sandbox
  agents/         Four capability agents, cards, and model validation
  broker/         Auction coordinator and OR-Tools coalition solver
  detection/      Back-Runner subprocess detection and deduplication
  domain/         Mission, bid, award, action, and checkpoint models
  execution/      State machine orchestration, policy, and restart reconciliation
  ui/             Current FastAPI/SSE operator interface
scripts/          Demo, cloud checks, proof verification, and secret scan
tests/            Unit, integration, failure, restart, and truth-enforcement tests
docs/             Architecture image
```

## Verification commands

```bash
python -m compileall app scripts tests
python -m pytest -q
python scripts/secret_scan.py
python scripts/run_golden_demo.py --deterministic --backend=memory --step-delay=0
python scripts/verify_demo_proof.py
```

The latest verified backend suite contains 43 tests. The proof verifier rejects contradictory claims, including deterministic runs that claim live Gemini bids and local persistence runs that claim Firestore confirmation.

## License

MIT License. Copyright (c) 2026 Syed Muhammad Saad. See [`LICENSE`](LICENSE).
