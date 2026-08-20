"""Tests for Phase 03 analytics KPI endpoints."""
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.db.models.cases import Case
from backend.app.db.models.complaints import Complaint
from backend.app.db.models.iocs import IOC
from backend.app.db.models.users import User
from backend.app.models.enums import CaseStatus, ComplaintStatus, IOCSeverity, IOCType, UserRole
from backend.tests.conftest import create_test_complaint, create_test_user, login_as


async def _admin_headers(client: AsyncClient, db: AsyncSession) -> dict:
    creds = await create_test_user(db, email="admin@test.com", role="admin")
    tokens = await login_as(client, creds["email"], creds["password"])
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.mark.asyncio
async def test_analytics_require_admin(client: AsyncClient, db_session: AsyncSession):
    creds = await create_test_user(db_session, email="officer@test.com", role="officer")
    tokens = await login_as(client, creds["email"], creds["password"])
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    for path in ["/api/v1/analytics/complaints", "/api/v1/analytics/cases", "/api/v1/analytics/iocs", "/api/v1/analytics/officers"]:
        resp = await client.get(path, headers=headers)
        assert resp.status_code == 403


@pytest.mark.asyncio
async def test_complaints_kpis(client: AsyncClient, db_session: AsyncSession):
    await create_test_complaint(client)
    await create_test_complaint(client, category="ransomware")

    headers = await _admin_headers(client, db_session)
    resp = await client.get("/api/v1/analytics/complaints", headers=headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"] == 2
    assert body["status_funnel"]["SUBMITTED"] == 2
    assert body["by_category"]["phishing"] == 1
    assert body["by_category"]["ransomware"] == 1
    assert len(body["daily_trend"]) == 30
    assert sum(body["daily_trend"].values()) >= 2


@pytest.mark.asyncio
async def test_cases_kpis_mttr(client: AsyncClient, db_session: AsyncSession):
    creds = await create_test_user(db_session, email="officer@test.com", role="officer")
    tokens = await login_as(client, creds["email"], creds["password"])
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    comp = await create_test_complaint(client)

    resp = await client.post(
        "/api/v1/cases/",
        json={
            "title": "Analytics case one",
            "description": "Sufficiently long description for the analytics case one.",
            "category": "phishing",
            "priority": "HIGH",
            "source_complaint_id": comp["id"],
            "auto_assign": True,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    case_id = resp.json()["id"]

    resp = await client.post(
        f"/api/v1/cases/{case_id}/status",
        json={"status": "CLOSED", "note": "closed for analytics"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text

    admin_headers = await _admin_headers(client, db_session)
    resp = await client.get("/api/v1/analytics/cases", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"] == 1
    assert body["closed"] == 1
    assert body["mttr_days"] is not None and body["mttr_days"] >= 0
    assert body["by_category"]["phishing"] == 1
    assert body["by_priority"]["HIGH"] == 1


@pytest.mark.asyncio
async def test_ioc_kpis(client: AsyncClient, db_session: AsyncSession):
    creds = await create_test_user(db_session, email="officer@test.com", role="officer")
    tokens = await login_as(client, creds["email"], creds["password"])
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    for value, ioc_type in [("1.2.3.4", "ip"), ("evil.example.com", "domain")]:
        resp = await client.post(
            "/api/v1/iocs/",
            json={"type": ioc_type, "value": value, "confidence": 0.9, "severity": "HIGH", "source": "test"},
            headers=headers,
        )
        assert resp.status_code == 201, resp.text

    admin_headers = await _admin_headers(client, db_session)
    resp = await client.get("/api/v1/analytics/iocs", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total"] == 2
    assert body["by_type"]["ip"] == 1
    assert body["by_type"]["domain"] == 1
    assert body["by_severity"]["HIGH"] == 2
    assert body["new_in_window"] == 2


@pytest.mark.asyncio
async def test_officer_kpis(client: AsyncClient, db_session: AsyncSession):
    creds = await create_test_user(db_session, email="officer@test.com", role="officer")
    tokens = await login_as(client, creds["email"], creds["password"])
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    resp = await client.post(
        "/api/v1/cases/",
        json={
            "title": "Officer KPI case",
            "description": "Sufficiently long description for the officer KPI case.",
            "category": "phishing",
            "priority": "MEDIUM",
            "auto_assign": True,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    case_id = resp.json()["id"]
    await client.post(
        f"/api/v1/cases/{case_id}/status",
        json={"status": "CLOSED", "note": "done"},
        headers=headers,
    )

    admin_headers = await _admin_headers(client, db_session)
    resp = await client.get("/api/v1/analytics/officers", headers=admin_headers)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert len(body["officers"]) >= 1
    officer = body["officers"][0]
    assert officer["full_name"] == "Test Officer"
    assert officer["resolved"] == 1
    assert officer["total_assigned"] == 1
    assert officer["sla_hit_rate"] == 1.0
