# Build status

This file records what has actually been exercised. It is not a product roadmap.

## Current backend

- Product: Reflex Node
- Internal recovery engine: Fallback Assembly
- Detector: Back-Runner Signal Bridge
- Hackathon track: Taskmaster
- Gemini model used in the latest live proof: `gemini-3.6-flash`
- Agent framework: Google GenAI SDK
- Google Cloud service: Cloud Firestore, project `reflexnode-2787c`
- Local API: FastAPI with Server-Sent Events
- Deterministic planner: Google OR-Tools CP-SAT
- Local persistence option: SQLite
- Tests: 43 passing before this documentation and hardening pass

## Verified

| Part | Evidence |
| --- | --- |
| Release failure detection | A real child process exits with code `1`; PID, stderr, and correlation ID are recorded. |
| Four capability agents | Separate agent cards, sessions, prompts, tool scopes, and concurrent bid calls. |
| Gemini path | Live bids are accepted only from validated Gemini 3.5+ model IDs. The committed run used `gemini-3.6-flash`. |
| Coalition selection | OR-Tools chooses a capability-complete crew and reports the solver evidence. |
| Recovery from agent loss | Repair becomes unavailable, the first award becomes stale, and a second auction selects a different crew. |
| State integrity | Mission transitions use compare-and-swap checks; stale versions fail closed. |
| Action safety | Actor, award membership, tool scope, world version, and idempotency are checked before mutation. |
| Final verification | Back-Runner requires a passing smoke-check receipt from the active recovery award before resolving. |
| Firestore | Live write/read, checkpoint persistence, CAS, and a retained proof document were verified. |
| Restart behavior | The sandbox is reconstructed from stored action snapshots without repeating completed mutations. |
| Repository hygiene | `.env` and credential files are ignored; the scanner reports findings without deleting files. |

## Controlled or unavailable

| Part | Status |
| --- | --- |
| GitHub issue write | Simulated by default. Live mutation requires an explicit token and `ENABLE_GITHUB_WRITE=true`. |
| Cloud Run | Not used because Google Cloud billing could not be activated. |
| Pub/Sub | Not used. Local Server-Sent Events provide the demo transport. |
| Docker execution | Dockerfile is included, but the local demo was run with host Python because Docker was unavailable. |
