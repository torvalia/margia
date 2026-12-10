"""Smoke tests for Margia v2 backend (no DB required)."""
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app


@pytest.mark.asyncio
async def test_health():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert "today" in data


@pytest.mark.asyncio
async def test_policy():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/api/policy")
    assert r.status_code == 200
    data = r.json()
    assert "version" in data
    assert data["version"].startswith("POL-FIN-004")
    assert "rules" in data


@pytest.mark.asyncio
async def test_policy_simulate():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post("/api/policy/simulate", json={"margin_floor_pct": 20.0})
    assert r.status_code == 200
    data = r.json()
    assert data["simulation"] is True


@pytest.mark.asyncio
async def test_alerts_no_db():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/api/alerts")
    assert r.status_code == 200
    data = r.json()
    assert "alerts" in data or "error" in data


@pytest.mark.asyncio
async def test_meta_no_db():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/api/meta/tables")
        assert r.status_code == 200
        r2 = await client.get("/api/meta/freshness")
        assert r2.status_code == 200
        data2 = r2.json()
        assert "today" in data2


@pytest.mark.asyncio
async def test_drafts_create_and_list():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # POST /api/drafts — generic create endpoint
        r = await client.post("/api/drafts", json={
            "type": "aviso_alza_costo",
            "title": "Aviso alza — Producto X",
            "body": "Texto del borrador de prueba.",
            "created_by": "Analista",
            "role": "Analista",
        })
        assert r.status_code == 200
        data = r.json()
        assert "id" in data
        draft_id = data["id"]

        # GET /api/drafts — list
        r2 = await client.get("/api/drafts")
        assert r2.status_code == 200
        assert "drafts" in r2.json()
        assert len(r2.json()["drafts"]) >= 1

        # POST /api/drafts/{id}/action
        r3 = await client.post(f"/api/drafts/{draft_id}/action", json={
            "action": "mark_review",
            "actor": "Test Usuario",
            "role": "Analista",
            "comment": "Revisión de prueba",
        })
        assert r3.status_code == 200
        assert r3.json()["status"] == "en_revision"

        # GET /api/drafts/audit/log
        r4 = await client.get("/api/drafts/audit/log")
        assert r4.status_code == 200
        assert "log" in r4.json()


@pytest.mark.asyncio
async def test_simulator_scenarios():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.get("/api/simulator/scenarios")
        assert r.status_code == 200
        assert "scenarios" in r.json()
