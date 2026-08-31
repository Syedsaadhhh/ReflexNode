"""Integration tests for FastAPI REST and SSE endpoints."""
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.metadata import PRODUCT_NAME, ENGINE_NAME, DETECTOR_NAME


@pytest.mark.asyncio
async def test_health_check_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/healthz")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["product"] == PRODUCT_NAME
        assert data["engine"] == ENGINE_NAME
        assert data["detector"] == DETECTOR_NAME
        assert "state_backend" in data
        assert "firestore_configured" in data
        assert "firestore_active" in data
        assert "gemini_configured" in data


@pytest.mark.asyncio
async def test_ui_index_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/")
        assert resp.status_code == 200
        assert "REFLEX NODE" in resp.text
        assert "FALLBACK ASSEMBLY" in resp.text
        assert "BACK-RUNNER SIGNAL BRIDGE" in resp.text
        assert "LAUNCH REGISTERED RELEASE" in resp.text


@pytest.mark.asyncio
async def test_current_mission_and_events_endpoints():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/missions/current")
        assert resp.status_code == 200
        data = resp.json()
        assert "mission" in data
        assert "agents" in data
        assert data["product"] == PRODUCT_NAME

        evt_resp = await client.get("/api/missions/current/events")
        assert evt_resp.status_code == 200
        assert isinstance(evt_resp.json(), list)


@pytest.mark.asyncio
async def test_start_release_rehearsal_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post("/api/demo/start-release-rehearsal")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "REHEARSAL_STARTED"
        assert data["mission_id"] == "mission_seeded_001"
        assert data["product"] == PRODUCT_NAME


@pytest.mark.asyncio
async def test_backrunner_control_endpoints():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        p_resp = await client.post("/api/backrunner/pause")
        assert p_resp.status_code == 200
        assert p_resp.json()["status"] == "PAUSED"

        r_resp = await client.post("/api/backrunner/resume")
        assert r_resp.status_code == 200
        assert r_resp.json()["status"] == "MONITORING"

        d_resp = await client.post("/api/backrunner/dismiss")
        assert d_resp.status_code == 200
        assert d_resp.json()["status"] == "DISMISSED"


@pytest.mark.asyncio
async def test_restart_worker_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post("/api/demo/restart-worker")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "RESTARTED"
