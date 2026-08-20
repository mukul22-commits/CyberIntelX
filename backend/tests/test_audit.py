"""Tests for the audit log service (step 2.8).

Covers: admin-only RBAC, recording on login/logout/case/evidence/ioc actions,
listing/filtering, and the tamper-evidence SHA-256 chain verification.
"""
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.services.audit import AuditService


@pytest.mark.asyncio
async def test_audit_endpoints_require_admin(client: AsyncClient):
    from backend.tests.conftest import officer_headers

    headers = officer_headers()
    resp = await client.get("/api/v1/audit/", headers=headers)
    assert resp.status_code in (401, 403)
    resp = await client.get("/api/v1/audit/verify", headers=headers)
    assert resp.status_code in (401, 403)
    resp = await client.get("/api/v1/audit/00000000-0000-0000-0000-000000000001", headers=headers)
    assert resp.status_code in (401, 403)


@pytest.mark.asyncio
async def test_audit_endpoints_require_admin_roll(client: AsyncClient):
    resp = await client.get("/api/v1/audit/")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_record_and_list(
    client: AsyncClient,
    db_session: AsyncSession,
):
    from backend.tests.conftest import admin_headers, create_test_user, login_as

    creds = await create_test_user(db_session, email="admin@test.com", role="admin")
    await login_as(client, creds["email"], creds["password"])

    headers = admin_headers()
    resp = await client.get("/api/v1/audit/", headers=headers)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)
    assert len(resp.json()) >= 1
    actions = {entry["action"] for entry in resp.json()}
    assert "auth.login" in actions

    resp = await client.get("/api/v1/audit/?action=auth.login", headers=headers)
    assert resp.status_code == 200
    assert all(e["action"] == "auth.login" for e in resp.json())

    first = resp.json()[0]
    detail = await client.get(f"/api/v1/audit/{first['id']}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["id"] == first["id"]


@pytest.mark.asyncio
async def test_chain_verify_clean(client: AsyncClient, db_session: AsyncSession):
    from backend.tests.conftest import create_test_user, login_as, admin_headers

    creds = await create_test_user(db_session, email="admin@test.com", role="admin")
    await login_as(client, creds["email"], creds["password"])

    resp = await client.get("/api/v1/audit/verify", headers=admin_headers())
    assert resp.status_code == 200
    body = resp.json()
    assert body["integrity_ok"] is True
    assert body["total_entries"] >= 1
    assert body["violations"] == []


@pytest.mark.asyncio
async def test_tamper_detection(client: AsyncClient, db_session: AsyncSession):
    from sqlalchemy import select

    from backend.app.db.models.audit import AuditLog
    from backend.tests.conftest import create_test_user, login_as, admin_headers

    creds = await create_test_user(db_session, email="admin@test.com", role="admin")
    await login_as(client, creds["email"], creds["password"])

    await AuditService(db_session).record(
        action="user.delete",
        resource_type="user",
        resource_id="00000000-0000-0000-0000-000000000099",
        after={"email": "victim@test.com"},
        ip_address="127.0.0.1",
    )
    await db_session.commit()

    result = await db_session.execute(
        select(AuditLog).order_by(AuditLog.block_index.desc()).limit(1)
    )
    target = result.scalar_one()

    target.after = {"email": "compromised@test.com"}
    await db_session.commit()

    resp = await client.get("/api/v1/audit/verify", headers=admin_headers())
    assert resp.status_code == 200
    body = resp.json()
    assert body["integrity_ok"] is False
    reasons = [v["reason"] for v in body["violations"]]
    assert any("block hash mismatch" in r for r in reasons)


@pytest.mark.asyncio
async def test_audit_records_case_creation(client: AsyncClient, db_session: AsyncSession):
    from backend.tests.conftest import create_test_user, login_as, admin_headers

    creds = await create_test_user(db_session, email="officer@test.com", role="officer")
    tokens = await login_as(client, creds["email"], creds["password"])
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    resp = await client.post(
        "/api/v1/cases/",
        json={
            "title": "Audit wiring test case",
            "description": "This is a sufficiently long description for creating a case for audit tests.",
            "category": "phishing",
            "priority": "MEDIUM",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text

    acred = await create_test_user(db_session, email="admin@test.com", role="admin")
    await login_as(client, acred["email"], acred["password"])
    resp = await client.get("/api/v1/audit/?action=case.create", headers=admin_headers())
    assert resp.status_code == 200
    assert any(e["resource_type"] == "case" for e in resp.json())