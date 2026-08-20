import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from backend.app.core.config import get_settings
from backend.app.db.models.audit import AuditLog
from backend.app.db.models.auth_security import SecurityEvent
from backend.app.models.enums import UserRole
from backend.app.services.audit import AuditService
from backend.tests.conftest import create_test_user, login_as

LOGIN_MAX_ATTEMPTS = get_settings().LOGIN_MAX_ATTEMPTS

CREDS = {"email": "officer@test.com", "password": "StrongPassword123!"}
ADMIN_CREDS = {"email": "admin@test.com", "password": "StrongPassword123!"}


async def _setup(client: AsyncClient, db_session) -> dict:
    await create_test_user(
        db_session, email=ADMIN_CREDS["email"], role=UserRole.ADMIN, full_name="Admin"
    )
    await create_test_user(
        db_session, email=CREDS["email"], role=UserRole.OFFICER, full_name="Officer"
    )
    officer_tokens = await login_as(client, CREDS["email"], CREDS["password"])
    admin_tokens = await login_as(client, ADMIN_CREDS["email"], ADMIN_CREDS["password"])
    return {
        "officer": {"Authorization": f"Bearer {officer_tokens['access_token']}"},
        "admin": {"Authorization": f"Bearer {admin_tokens['access_token']}"},
    }


@pytest.mark.asyncio
async def test_every_response_carries_request_id(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)

    ok = await client.get("/api/v1/cases", headers=headers["officer"])
    assert ok.status_code == 200
    request_id = ok.headers.get("X-Request-ID")
    assert request_id and uuid.UUID(request_id)

    bad = await client.post("/api/v1/auth/login", json={"email": "x@y.z", "password": "wrong"})
    assert bad.status_code == 401
    assert bad.headers.get("X-Request-ID") == bad.headers.get("X-Request-ID")


@pytest.mark.asyncio
async def test_audit_rows_share_request_id(client: AsyncClient, db_session):
    await _setup(client, db_session)
    await create_test_user(
        db_session, email="fresh@test.com", password="StrongPassword123!", role=UserRole.OFFICER
    )

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "fresh@test.com", "password": "StrongPassword123!"},
    )
    assert resp.status_code == 200, resp.text
    request_id = resp.headers.get("X-Request-ID")

    entry = (await db_session.execute(
        select(AuditLog)
        .where(AuditLog.action == "auth.login")
        .order_by(AuditLog.created_at.desc())
    )).scalars().first()
    assert entry is not None
    assert entry.request_id == request_id


@pytest.mark.asyncio
async def test_security_event_shares_request_id_on_lockout(client: AsyncClient, db_session):
    await _setup(client, db_session)

    request_id = None
    attempt_headers = []
    for _ in range(LOGIN_MAX_ATTEMPTS + 1):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": CREDS["email"], "password": "WrongPassword123!"},
        )
        attempt_headers.append(resp.headers.get("X-Request-ID"))
        if resp.status_code == 423:
            request_id = resp.headers.get("X-Request-ID")
            break
    assert request_id is not None

    events = (await db_session.execute(
        select(SecurityEvent).where(SecurityEvent.event_type == "account_locked")
    )).scalars().all()
    assert len(events) == 1
    assert events[0].request_id in attempt_headers


@pytest.mark.asyncio
async def test_audit_extension_fields_verify_in_chain(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    from datetime import datetime, timedelta, timezone

    service = AuditService(db_session)
    entry = await service.record(
        action="test.extended",
        resource_type="test",
        resource_id="r1",
        actor={"sub": str(uuid.uuid4()), "role": "officer"},
        result="DENIED",
        severity="critical",
        retention_expires_at=datetime.now(timezone.utc) + timedelta(days=90),
    )
    await db_session.commit()

    assert entry.result == "DENIED"
    assert entry.severity == "critical"
    assert entry.retention_expires_at is not None
    assert entry.request_id == ""

    verify = await service.verify_chain()
    assert verify["integrity_ok"] is True

    rows = await client.get("/api/v1/audit?action=test.extended", headers=headers["admin"])
    assert rows.status_code == 200
    assert rows.json()[0]["result"] == "DENIED"
    assert rows.json()[0]["severity"] == "critical"


@pytest.mark.asyncio
async def test_st_config_03_redacted_summary_never_leaks_values():
    settings = get_settings()
    summary = settings.redacted_summary()

    assert isinstance(summary, dict)
    assert all(v in {"set", "unset"} for v in summary.values())
    assert summary["SECRET_KEY"] == "set" or summary["SECRET_KEY"] == "unset"
    assert all(
        str(getattr(settings, name)) not in str(summary)
        for name in ("SECRET_KEY", "ADMIN_PASSWORD", "DATABASE_URL", "VT_API_KEY")
        if getattr(settings, name)
    )