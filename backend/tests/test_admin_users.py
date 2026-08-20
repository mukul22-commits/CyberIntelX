import pytest
from httpx import AsyncClient

from backend.app.models.enums import UserRole
from backend.tests.conftest import create_test_user, login_as


async def _admin_login(client: AsyncClient, db_session) -> dict:
    creds = await create_test_user(
        db_session,
        email="admin@test.com",
        role=UserRole.ADMIN,
        full_name="Test Admin",
    )
    tokens = await login_as(client, creds["email"], creds["password"])
    return tokens


def _admin_headers(tokens: dict) -> dict:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.mark.asyncio
async def test_admin_creates_user(client: AsyncClient, db_session):
    tokens = await _admin_login(client, db_session)
    resp = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "new.officer@test.com",
            "full_name": "New Officer",
            "password": "OfficerPass123!",
            "role": "officer",
            "designation": "Cyber Crime SI",
            "phone": "+91-9876500000",
        },
        headers=_admin_headers(tokens),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "new.officer@test.com"
    assert data["role"] == "officer"
    assert data["designation"] == "Cyber Crime SI"
    assert data["is_active"] is True


@pytest.mark.asyncio
async def test_admin_list_users(client: AsyncClient, db_session):
    tokens = await _admin_login(client, db_session)
    await create_test_user(db_session, email="officer2@test.com")
    resp = await client.get(
        "/api/v1/admin/users",
        headers=_admin_headers(tokens),
    )
    assert resp.status_code == 200
    emails = [u["email"] for u in resp.json()]
    assert "admin@test.com" in emails
    assert "officer2@test.com" in emails


@pytest.mark.asyncio
async def test_list_users_filter_by_role(client: AsyncClient, db_session):
    tokens = await _admin_login(client, db_session)
    await create_test_user(db_session, email="analyst@test.com", role=UserRole.ANALYST)
    resp = await client.get(
        "/api/v1/admin/users?role=analyst",
        headers=_admin_headers(tokens),
    )
    assert resp.status_code == 200
    users = resp.json()
    assert all(u["role"] == "analyst" for u in users)
    assert len(users) == 1


@pytest.mark.asyncio
async def test_officer_cannot_access_admin_endpoints(client: AsyncClient, db_session):
    tokens = await _admin_login(client, db_session)
    await create_test_user(db_session, email="officer@test.com", role=UserRole.OFFICER)
    officer_tokens = await login_as(client, "officer@test.com", "StrongPassword123!")
    resp = await client.get(
        "/api/v1/admin/users",
        headers=_admin_headers(officer_tokens),
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_no_token_rejected(client: AsyncClient):
    resp = await client.get("/api/v1/admin/users")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_duplicate_email_rejected(client: AsyncClient, db_session):
    tokens = await _admin_login(client, db_session)
    resp = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "admin@test.com",
            "full_name": "Duplicate",
            "password": "DuplicatePass123",
            "role": "officer",
        },
        headers=_admin_headers(tokens),
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_short_password_rejected(client: AsyncClient, db_session):
    tokens = await _admin_login(client, db_session)
    resp = await client.post(
        "/api/v1/admin/users",
        json={
            "email": "weak@test.com",
            "full_name": "Weak",
            "password": "short",
            "role": "officer",
        },
        headers=_admin_headers(tokens),
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_admin_updates_user_role(client: AsyncClient, db_session):
    tokens = await _admin_login(client, db_session)
    await create_test_user(db_session, email="target@test.com", role=UserRole.OFFICER)
    users = (await client.get(
        "/api/v1/admin/users?role=officer",
        headers=_admin_headers(tokens),
    )).json()
    target_id = next(u["id"] for u in users if u["email"] == "target@test.com")

    resp = await client.put(
        f"/api/v1/admin/users/{target_id}",
        json={"role": "analyst", "designation": "Intel Analyst"},
        headers=_admin_headers(tokens),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["role"] == "analyst"
    assert data["designation"] == "Intel Analyst"


@pytest.mark.asyncio
async def test_admin_deactivates_user(client: AsyncClient, db_session):
    tokens = await _admin_login(client, db_session)
    await create_test_user(db_session, email="target2@test.com", role=UserRole.OFFICER)
    users = (await client.get(
        "/api/v1/admin/users?role=officer",
        headers=_admin_headers(tokens),
    )).json()
    target_id = next(u["id"] for u in users if u["email"] == "target2@test.com")

    resp = await client.put(
        f"/api/v1/admin/users/{target_id}",
        json={"is_active": False},
        headers=_admin_headers(tokens),
    )
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "target2@test.com", "password": "StrongPassword123!"},
    )
    assert login.status_code == 401


@pytest.mark.asyncio
async def test_admin_cannot_deactivate_self(client: AsyncClient, db_session):
    tokens = await _admin_login(client, db_session)
    me = (await client.get(
        "/api/v1/auth/me",
        headers=_admin_headers(tokens),
    )).json()
    resp = await client.put(
        f"/api/v1/admin/users/{me['id']}",
        json={"is_active": False},
        headers=_admin_headers(tokens),
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_admin_cannot_change_own_role(client: AsyncClient, db_session):
    tokens = await _admin_login(client, db_session)
    me = (await client.get(
        "/api/v1/auth/me",
        headers=_admin_headers(tokens),
    )).json()
    resp = await client.put(
        f"/api/v1/admin/users/{me['id']}",
        json={"role": "officer"},
        headers=_admin_headers(tokens),
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_admin_reset_password(client: AsyncClient, db_session):
    tokens = await _admin_login(client, db_session)
    await create_test_user(db_session, email="reset@test.com", role=UserRole.OFFICER)
    users = (await client.get(
        "/api/v1/admin/users?role=officer",
        headers=_admin_headers(tokens),
    )).json()
    target_id = next(u["id"] for u in users if u["email"] == "reset@test.com")

    resp = await client.post(
        f"/api/v1/admin/users/{target_id}/reset-password",
        json={"new_password": "BrandNewPass123!"},
        headers=_admin_headers(tokens),
    )
    assert resp.status_code == 204

    old_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "reset@test.com", "password": "StrongPassword123!"},
    )
    assert old_login.status_code == 401

    new_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "reset@test.com", "password": "BrandNewPass123!"},
    )
    assert new_login.status_code == 200


@pytest.mark.asyncio
async def test_reset_password_revokes_existing_sessions(client: AsyncClient, db_session):
    tokens = await _admin_login(client, db_session)
    await create_test_user(db_session, email="sess@test.com", role=UserRole.OFFICER)
    officer_tokens = await login_as(client, "sess@test.com", "StrongPassword123!")
    users = (await client.get(
        "/api/v1/admin/users?role=officer",
        headers=_admin_headers(tokens),
    )).json()
    target_id = next(u["id"] for u in users if u["email"] == "sess@test.com")

    resp = await client.post(
        f"/api/v1/admin/users/{target_id}/reset-password",
        json={"new_password": "NewSessionPass123"},
        headers=_admin_headers(tokens),
    )
    assert resp.status_code == 204

    refresh_after = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": officer_tokens["refresh_token"]},
    )
    assert refresh_after.status_code == 401