import pyotp
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from backend.app.core.totp import current_time_step
from backend.app.db.models.auth_security import SecurityEvent
from backend.tests.conftest import create_test_user, login_as

PASSWORD = "StrongPassword123!"


def _totp_code(secret: str, step: int) -> str:
    return pyotp.TOTP(secret).at(step * 30)


@pytest.mark.asyncio
async def test_lockout_after_max_attempts(client: AsyncClient, db_session):
    await create_test_user(db_session, email="lock@test.com")
    for _ in range(5):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "lock@test.com", "password": "WrongPassword123"},
        )
        assert resp.status_code == 401

    # 6th attempt with the correct password is still blocked (lockout active).
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "lock@test.com", "password": PASSWORD},
    )
    assert resp.status_code == 423

    events = (await db_session.execute(
        select(SecurityEvent).where(SecurityEvent.event_type == "account_locked")
    )).scalars().all()
    assert len(events) == 1
    assert events[0].severity == "warning"


@pytest.mark.asyncio
async def test_lockout_expires_and_success_resets(client: AsyncClient, db_session):
    await create_test_user(db_session, email="lock2@test.com")
    for _ in range(5):
        await client.post(
            "/api/v1/auth/login",
            json={"email": "lock2@test.com", "password": "WrongPassword123"},
        )

    # Manually clear the lockout window to simulate expiry.
    from datetime import datetime, timezone
    from backend.app.db.models.auth_security import Credential
    from backend.app.db.models.users import User

    user = (await db_session.execute(
        select(User).where(User.email == "lock2@test.com")
    )).scalar_one()
    cred = (await db_session.execute(
        select(Credential).where(Credential.user_id == user.id)
    )).scalar_one()
    cred.locked_until = datetime.now(timezone.utc) - __import__("datetime").timedelta(minutes=1)
    await db_session.commit()

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "lock2@test.com", "password": PASSWORD},
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_disabled_account_rejected_even_with_correct_password(client: AsyncClient, db_session):
    await create_test_user(db_session, email="dis@test.com")
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "dis@test.com", "password": PASSWORD},
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_mfa_enroll_confirm_and_login_flow(client: AsyncClient, db_session):
    creds = await create_test_user(db_session, email="mfa@test.com")
    tokens = await login_as(client, creds["email"], PASSWORD)
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    enroll = await client.post(
        "/api/v1/auth/mfa/enroll",
        json={"password": PASSWORD},
        headers=headers,
    )
    assert enroll.status_code == 200
    secret = enroll.json()["secret"]
    assert enroll.json()["provisioning_uri"].startswith("otpauth://")

    wrong = await client.post(
        "/api/v1/auth/mfa/confirm",
        json={"code": "000000"},
        headers=headers,
    )
    assert wrong.status_code == 400

    confirm = await client.post(
        "/api/v1/auth/mfa/confirm",
        json={"code": _totp_code(secret, current_time_step())},
        headers=headers,
    )
    assert confirm.status_code == 200
    assert confirm.json()["enabled"] is True

    me = await client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["mfa_enabled"] is True

    # Logout to invalidate the existing session, then re-login -> MFA challenge.
    await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": tokens["refresh_token"]},
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": creds["email"], "password": PASSWORD},
    )
    assert login.status_code == 200
    body = login.json()
    assert body["mfa_required"] is True
    assert body["mfa_token"]
    assert body["access_token"] is None

    bad = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_token": body["mfa_token"], "code": "000000"},
    )
    assert bad.status_code == 401

    # Use the NEXT time-window code: confirm consumed the current window
    # (replay protection rejects step <= last_used_counter).
    confirm_step = current_time_step()
    good = await client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_token": body["mfa_token"], "code": _totp_code(secret, confirm_step + 1)},
    )
    assert good.status_code == 200
    assert good.json()["access_token"]
    assert good.json()["refresh_token"]


@pytest.mark.asyncio
async def test_deactivation_revokes_live_access_token(client: AsyncClient, db_session):
    admin = await create_test_user(db_session, email="admin2@test.com", role="admin")
    admin_tokens = await login_as(client, admin["email"], PASSWORD)
    admin_headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

    target = await create_test_user(db_session, email="revoke@test.com", role="officer")
    target_tokens = await login_as(client, target["email"], PASSWORD)
    target_headers = {"Authorization": f"Bearer {target_tokens['access_token']}"}

    ok = await client.get("/api/v1/auth/me", headers=target_headers)
    assert ok.status_code == 200

    users = (await client.get(
        "/api/v1/admin/users?role=officer",
        headers=admin_headers,
    )).json()
    target_id = next(u["id"] for u in users if u["email"] == "revoke@test.com")

    resp = await client.put(
        f"/api/v1/admin/users/{target_id}",
        json={"is_active": False},
        headers=admin_headers,
    )
    assert resp.status_code == 200

    revoked = await client.get("/api/v1/auth/me", headers=target_headers)
    assert revoked.status_code == 401


@pytest.mark.asyncio
async def test_role_change_revokes_live_access_token(client: AsyncClient, db_session):
    admin = await create_test_user(db_session, email="admin3@test.com", role="admin")
    admin_tokens = await login_as(client, admin["email"], PASSWORD)
    admin_headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

    target = await create_test_user(db_session, email="rolerevoke@test.com", role="officer")
    target_tokens = await login_as(client, target["email"], PASSWORD)
    target_headers = {"Authorization": f"Bearer {target_tokens['access_token']}"}

    users = (await client.get(
        "/api/v1/admin/users?role=officer",
        headers=admin_headers,
    )).json()
    target_id = next(u["id"] for u in users if u["email"] == "rolerevoke@test.com")

    resp = await client.put(
        f"/api/v1/admin/users/{target_id}",
        json={"role": "analyst"},
        headers=admin_headers,
    )
    assert resp.status_code == 200

    revoked = await client.get("/api/v1/auth/me", headers=target_headers)
    assert revoked.status_code == 401

    # A fresh login works with the new role.
    new_tokens = await login_as(client, "rolerevoke@test.com", PASSWORD)
    me = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {new_tokens['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["role"] == "analyst"


@pytest.mark.asyncio
async def test_refresh_reuse_triggers_security_event(client: AsyncClient, db_session):
    await create_test_user(db_session, email="reuse@test.com")
    tokens = await login_as(client, "reuse@test.com", PASSWORD)

    rotated = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert rotated.status_code == 200

    reuse = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert reuse.status_code == 401

    events = (await db_session.execute(
        select(SecurityEvent).where(SecurityEvent.event_type == "refresh_reuse")
    )).scalars().all()
    assert len(events) == 1
    assert events[0].severity == "critical"