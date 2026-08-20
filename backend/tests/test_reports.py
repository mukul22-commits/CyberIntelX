"""Tests for Phase 03 report export endpoints."""
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.tests.conftest import create_test_complaint, create_test_user, login_as


async def _admin_headers(client: AsyncClient, db: AsyncSession) -> dict:
    creds = await create_test_user(db, email="admin@test.com", role="admin")
    tokens = await login_as(client, creds["email"], creds["password"])
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.mark.asyncio
async def test_reports_require_admin(client: AsyncClient, db_session: AsyncSession):
    creds = await create_test_user(db_session, email="officer@test.com", role="officer")
    tokens = await login_as(client, creds["email"], creds["password"])
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    resp = await client.post(
        "/api/v1/reports/",
        json={"report_type": "complaints_csv", "days": 30},
        headers=headers,
    )
    assert resp.status_code == 403
    resp = await client.get("/api/v1/reports/", headers=headers)
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_generate_and_download_complaints_csv(client: AsyncClient, db_session: AsyncSession):
    await create_test_complaint(client)
    await create_test_complaint(client, category="phishing")

    headers = await _admin_headers(client, db_session)
    resp = await client.post(
        "/api/v1/reports/",
        json={"report_type": "complaints_csv", "days": 30},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    report = resp.json()
    assert report["status"] == "DONE"
    assert report["row_count"] == 2
    assert report["format"] == "csv"

    resp = await client.get("/api/v1/reports/", headers=headers)
    assert resp.status_code == 200
    assert len(resp.json()) == 1

    resp = await client.get(f"/api/v1/reports/{report['id']}/download", headers=headers)
    assert resp.status_code == 200
    assert "text/csv" in resp.headers.get("content-type", "")
    assert "reference_number" in resp.text
    assert "phishing" in resp.text


@pytest.mark.asyncio
async def test_generate_iocs_csv(client: AsyncClient, db_session: AsyncSession):
    creds = await create_test_user(db_session, email="officer@test.com", role="officer")
    tokens = await login_as(client, creds["email"], creds["password"])
    officer_headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    resp = await client.post(
        "/api/v1/iocs/",
        json={"type": "ip", "value": "5.6.7.8", "confidence": 0.8, "severity": "MEDIUM", "source": "test"},
        headers=officer_headers,
    )
    assert resp.status_code == 201

    headers = await _admin_headers(client, db_session)
    resp = await client.post(
        "/api/v1/reports/",
        json={"report_type": "iocs_csv", "days": 30},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["row_count"] == 1
    report_id = resp.json()["id"]

    resp = await client.get(f"/api/v1/reports/{report_id}/download", headers=headers)
    assert resp.status_code == 200
    assert "5.6.7.8" in resp.text


@pytest.mark.asyncio
async def test_invalid_report_type_rejected(client: AsyncClient, db_session: AsyncSession):
    headers = await _admin_headers(client, db_session)
    resp = await client.post(
        "/api/v1/reports/",
        json={"report_type": "not_a_report", "days": 30},
        headers=headers,
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_download_missing_report_404(client: AsyncClient, db_session: AsyncSession):
    headers = await _admin_headers(client, db_session)
    resp = await client.get(
        "/api/v1/reports/00000000-0000-0000-0000-000000000001/download",
        headers=headers,
    )
    assert resp.status_code == 404
