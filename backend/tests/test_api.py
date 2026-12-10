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


@pytest.mark.asyncio
async def test_drafts_create_and_list():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        r = await client.post("/api/drafts/aviso-alza-costo", json={
            "tipo": "aviso_alza_costo",
            "referencia_id": "1",
            "notas": "Prueba de aviso",
        })
        assert r.status_code == 200
        data = r.json()
        # Without DB the endpoint returns error; with DB it returns the draft
        assert "id" in data or "error" in data

        r2 = await client.get("/api/drafts")
        assert r2.status_code == 200
        assert "drafts" in r2.json()
