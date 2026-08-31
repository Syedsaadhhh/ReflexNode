"""FastAPI application entry point and SSE server for Reflex Node."""
import asyncio
import json
import os
import sys
import time
from pathlib import Path
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional, List

# Support both documented launch styles from the repository root:
#   python -m app.main
#   python app/main.py
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi import FastAPI, Request, HTTPException, status
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.config import (
    SQLITE_DB_PATH,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GEMINI_FALLBACK_MODEL,
    STATE_BACKEND,
    EVENT_TRANSPORT,
    GOOGLE_CLOUD_PROJECT,
    FIRESTORE_DATABASE,
    BASE_DIR,
)
from app.metadata import (
    PRODUCT_NAME,
    ENGINE_NAME,
    DETECTOR_NAME,
    TRACK,
    VERSION,
    FRAMEWORK,
    CLOUD_SERVICE,
    LOCKED_PITCH,
)
from app.adapters.sqlite_store import SQLiteStore
from app.adapters.local_events import LocalEventTransport
from app.adapters.ops_sandbox import OpsSandbox
from app.adapters.github_issues import GitHubIssueAdapter
from app.agents.factory import AgentFactory
from app.execution.orchestrator import MissionOrchestrator
from app.detection.backrunner import BackRunnerBridge
from app.domain.models import Event
from app.edge.registry import ProfileRegistry
from app.edge.notifications import NotificationAdapter

# Composition Root: select persistence backend
if STATE_BACKEND == "firestore":
    from app.adapters.firestore_store import FirestoreStore
    store = FirestoreStore(project=GOOGLE_CLOUD_PROJECT, database=FIRESTORE_DATABASE)
else:
    store = SQLiteStore(SQLITE_DB_PATH)

transport = LocalEventTransport()
agent_factory = AgentFactory(
    google_api_key=GEMINI_API_KEY,
    model_name=GEMINI_MODEL,
    fallback_model_name=GEMINI_FALLBACK_MODEL,
)
sandbox = OpsSandbox()
github_adapter = GitHubIssueAdapter()
notification_adapter = NotificationAdapter()

orchestrator = MissionOrchestrator(
    store=store,
    transport=transport,
    agent_factory=agent_factory,
    sandbox=sandbox,
    github_adapter=github_adapter,
    use_gemini=bool(GEMINI_API_KEY),
)

backrunner = BackRunnerBridge(
    orchestrator=orchestrator,
    autonomy_level=3,
    cooldown_seconds=30.0,
    notification_adapter=notification_adapter,
)

# Edge registry
edge_registry = ProfileRegistry()

# Active demo background task reference
_demo_task: Optional[asyncio.Task] = None
_edge_task: Optional[asyncio.Task] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    existing = store.get_mission("mission_seeded_001")
    if not existing:
        orchestrator.seed_initial_mission("mission_seeded_001")
    yield


app = FastAPI(title=PRODUCT_NAME, version=VERSION, lifespan=lifespan)

# Safe explicit CORS origins (no wildcard with credentials)
cors_origins_env = os.environ.get("CORS_ALLOWED_ORIGINS", "")
allowed_origins = [orig.strip() for orig in cors_origins_env.split(",") if orig.strip()] or [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.get("/healthz")
async def health_check():
    """Reports truthful server health metadata without unrequested network discovery."""
    return {
        "status": "ok",
        "product": PRODUCT_NAME,
        "engine": ENGINE_NAME,
        "detector": DETECTOR_NAME,
        "track": TRACK,
        "version": VERSION,
        "framework": FRAMEWORK,
        "cloud_service": CLOUD_SERVICE,
        "state_backend": STATE_BACKEND,
        "google_cloud_project": GOOGLE_CLOUD_PROJECT,
        "firestore_database": FIRESTORE_DATABASE,
        "firestore_configured": bool(GOOGLE_CLOUD_PROJECT),
        "firestore_active": STATE_BACKEND == "firestore",
        "gemini_configured": bool(GEMINI_API_KEY),
        "gemini_model": GEMINI_MODEL,
        "gemini_fallback_model": GEMINI_FALLBACK_MODEL,
        "event_transport": EVENT_TRANSPORT,
        "backrunner_status": backrunner.status.value,
        "autonomy_level": backrunner.autonomy_level,
    }


# =========================================================================
# Production Frontend Static Serving (Assembly Bay SPA)
# =========================================================================

FRONTEND_DIST = BASE_DIR / "frontend" / "dist"
if (FRONTEND_DIST / "assets").exists():
    from fastapi.staticfiles import StaticFiles
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")


@app.get("/", response_class=HTMLResponse)
async def serve_ui():
    if (FRONTEND_DIST / "index.html").exists():
        return HTMLResponse(content=(FRONTEND_DIST / "index.html").read_text(encoding="utf-8"))
    ui_path = BASE_DIR / "app" / "ui" / "index.html"
    if ui_path.exists():
        return HTMLResponse(content=ui_path.read_text(encoding="utf-8"))
    return HTMLResponse(f"<h1>{PRODUCT_NAME} UI not found</h1>", status_code=404)



# =========================================================================
# Edge Runtime APIs (Assembly Bay Control Surface)
# =========================================================================

@app.get("/api/edge/status")
async def get_edge_status():
    """Returns Edge Runtime daemon status, registered profiles, and last mission."""
    lock_file = BASE_DIR / "reflexd.lock"
    daemon_running = False
    daemon_pid = None
    if lock_file.exists():
        try:
            daemon_pid = int(lock_file.read_text().strip())
            daemon_running = True
        except Exception:
            pass

    profiles = edge_registry.list_profiles()
    enabled_profiles = [p.id for p in profiles if p.enabled]
    last_mission_id = orchestrator.active_mission_id or "mission_seeded_001"
    last_mission = store.get_mission(last_mission_id)

    return {
        "daemon_active": daemon_running,
        "daemon_pid": daemon_pid,
        "api_url": "http://127.0.0.1:8000",
        "registered_profiles_count": len(profiles),
        "enabled_profiles": enabled_profiles,
        "last_mission_id": last_mission_id,
        "last_mission_status": last_mission.status.value if last_mission else "UNKNOWN",
        "backrunner_status": backrunner.status.value,
    }


def verify_loopback_or_authorized(request: Request):
    """Restricts mutating operations to loopback clients unless an explicit control token is provided."""
    client_host = request.client.host if request.client else ""
    if client_host in ("127.0.0.1", "::1", "localhost", "testclient") or not client_host:
        return
    expected_token = os.environ.get("REFLEX_CONTROL_TOKEN")
    auth_header = request.headers.get("X-Control-Token")
    if not expected_token or auth_header != expected_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: mutating endpoints require loopback access or a valid X-Control-Token header.",
        )


@app.get("/api/edge/profiles")
async def get_edge_profiles():
    """Lists registered job profiles."""
    return [p.model_dump() for p in edge_registry.list_profiles()]


@app.post("/api/edge/profiles/{profile_id}/run")
async def run_edge_profile(profile_id: str, request: Request):
    """Executes the prevalidated job profile release workflow."""
    verify_loopback_or_authorized(request)
    global _edge_task

    profile = edge_registry.get_profile(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail=f"Profile '{profile_id}' not found.")
    if not profile.enabled:
        raise HTTPException(status_code=400, detail=f"Profile '{profile_id}' is disabled.")

    if _edge_task and not _edge_task.done():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A release recovery mission is already running.",
        )

    mission_id = f"mission_edge_{int(time.time()*1000)}"
    orchestrator.seed_initial_mission(mission_id)
    backrunner.deduplicator.clear()
    backrunner.resume()

    _edge_task = asyncio.create_task(
        backrunner.run_edge_release(
            profile_id=profile_id,
            mission_id=mission_id,
            pace_delay=0.4,
        )
    )

    return {
        "status": "EDGE_RELEASE_STARTED",
        "profile_id": profile_id,
        "mission_id": mission_id,
        "message": f"Edge release workflow launched for profile '{profile_id}'.",
    }


@app.post("/api/edge/reference/rearm")
async def rearm_reference_run(request: Request):
    """Re-arms the controlled reference run by seeding a clean mission and resetting state."""
    verify_loopback_or_authorized(request)
    global _edge_task
    if _edge_task and not _edge_task.done():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot re-arm while a release recovery mission is running.",
        )
    mission_id = f"mission_edge_{int(time.time()*1000)}"
    mission = orchestrator.seed_initial_mission(mission_id)
    backrunner.deduplicator.clear()
    backrunner.resume()
    return {
        "status": "ARMED",
        "mission_id": mission_id,
        "mission": mission.model_dump(),
        "product": PRODUCT_NAME,
        "engine": ENGINE_NAME,
        "detector": DETECTOR_NAME,
        "message": "Controlled reference workload armed. Ready for launch.",
    }


@app.post("/api/edge/profiles/{profile_id}/pause")
async def pause_edge_profile(profile_id: str, request: Request):
    verify_loopback_or_authorized(request)
    if edge_registry.disable_profile(profile_id):
        return {"status": "PAUSED", "profile_id": profile_id}
    raise HTTPException(status_code=404, detail=f"Profile '{profile_id}' not found.")


@app.post("/api/edge/profiles/{profile_id}/resume")
async def resume_edge_profile(profile_id: str, request: Request):
    verify_loopback_or_authorized(request)
    if edge_registry.enable_profile(profile_id):
        return {"status": "ENABLED", "profile_id": profile_id}
    raise HTTPException(status_code=404, detail=f"Profile '{profile_id}' not found.")


# =========================================================================
# Missions & Telemetry APIs
# =========================================================================

@app.get("/api/missions/current")
async def get_current_mission():
    mission_id = orchestrator.active_mission_id or "mission_seeded_001"
    mission = store.get_mission(mission_id)
    if not mission:
        mission = orchestrator.seed_initial_mission(mission_id)
    
    cards = agent_factory.get_all_cards()
    return {
        "mission": mission.model_dump(),
        "agents": {aid: {"available": card.available, "capabilities": card.capabilities} for aid, card in cards.items()},
        "sandbox_state": sandbox.get_state_snapshot(),
        "backrunner_status": backrunner.status.value,
        "product": PRODUCT_NAME,
        "engine": ENGINE_NAME,
        "detector": DETECTOR_NAME,
    }


@app.get("/api/missions/{mission_id}")
async def get_mission_by_id(mission_id: str):
    mission = store.get_mission(mission_id)
    if not mission:
        raise HTTPException(status_code=404, detail=f"Mission '{mission_id}' not found.")
    return mission.model_dump()


@app.get("/api/missions/current/events")
async def get_current_events():
    mission_id = orchestrator.active_mission_id or "mission_seeded_001"
    events = store.get_events(mission_id, limit=200)
    return [e.model_dump() for e in events]


@app.get("/api/missions/{mission_id}/events")
async def get_events_by_mission_id(mission_id: str):
    events = store.get_events(mission_id, limit=200)
    return [e.model_dump() for e in events]


@app.get("/api/missions/current/stream")
async def sse_stream(request: Request):
    """Server-Sent Events stream for reactive UI telemetry."""
    async def event_generator() -> AsyncGenerator[str, None]:
        mission_id = orchestrator.active_mission_id or "mission_seeded_001"
        recent = store.get_events(mission_id, limit=20)
        for ev in recent:
            yield f"data: {ev.model_dump_json()}\n\n"

        q: asyncio.Queue[Event] = asyncio.Queue()

        def queue_listener(event: Event):
            q.put_nowait(event)

        transport.subscribe(queue_listener)
        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(q.get(), timeout=1.0)
                    yield f"data: {event.model_dump_json()}\n\n"
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            transport.unsubscribe(queue_listener)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        }
    )


# =========================================================================
# Legacy Rehearsal Profile APIs (Secondary / Regression Profile)
# =========================================================================

@app.post("/api/demo/start-release-rehearsal")
async def start_release_rehearsal():
    """Spawns real child process release command and triggers Back-Runner detection."""
    global _demo_task
    mission_id = "mission_seeded_001"
    
    if _demo_task and not _demo_task.done():
        _demo_task.cancel()

    mission = orchestrator.seed_initial_mission(mission_id)
    backrunner.deduplicator.clear()
    backrunner.resume()

    _demo_task = asyncio.create_task(
        backrunner.run_release_rehearsal(
            mission_id=mission_id,
            mode="fail",
            pace_delay=1.5,
        )
    )

    return {
        "status": "REHEARSAL_STARTED",
        "mission_id": mission_id,
        "mission": mission.model_dump(),
        "product": PRODUCT_NAME,
        "engine": ENGINE_NAME,
        "detector": DETECTOR_NAME,
        "message": f"Release rehearsal child process spawned. {DETECTOR_NAME} signal bridge active.",
    }


@app.post("/api/demo/reset-and-arm")
async def reset_and_arm_demo():
    return await start_release_rehearsal()


@app.post("/api/backrunner/pause")
async def pause_backrunner():
    backrunner.pause()
    return {"status": "PAUSED"}


@app.post("/api/backrunner/resume")
async def resume_backrunner():
    backrunner.resume()
    return {"status": "MONITORING"}


@app.post("/api/backrunner/dismiss")
async def dismiss_backrunner():
    backrunner.dismiss_active_detection()
    return {"status": "DISMISSED"}


@app.post("/api/demo/restart-worker")
async def restart_worker():
    mission_id = orchestrator.active_mission_id or "mission_seeded_001"
    reconciled = orchestrator.reconciler.reconcile_mission(mission_id)
    
    restart_evt = Event(
        type="WORKER_RESTARTED",
        mission_id=mission_id,
        payload=reconciled,
        trace_id=orchestrator.trace_id,
    )
    await orchestrator.emit_event(restart_evt)
    
    return {
        "status": "RESTARTED",
        "message": f"Worker process state reconciled from {STATE_BACKEND.upper()} persistent store",
        "completed_actions_count": reconciled.get("completed_actions_count", 0),
        "reconciled": reconciled,
    }


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    host = os.environ.get("HOST", "127.0.0.1")
    uvicorn.run(app, host=host, port=port, log_level="info")

