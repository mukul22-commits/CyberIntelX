import pytest
from httpx import AsyncClient

from backend.tests.conftest import create_test_user, db_session, login_as


@pytest.mark.asyncio
async def test_login_success_returns_token_pair(client: AsyncClient, db_session):
    creds = await create_test_user(db_session)
    tokens = await login_as(client, creds["email"], creds["password"])

    assert tokens["token_type"] == "bearer"
    assert tokens["access_token"]
    assert tokens["refresh_token"]
    assert tokens["expires_in"] > 0


@pytest.mark.asyncio
async def test_login_wrong_password_rejected(client: AsyncClient, db_session):
    creds = await create_test_user(db_session)
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": creds["email"], "password": "WrongPassword123"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_login_unknown_user_rejected(client: AsyncClient, db_session):
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@test.com", "password": "WhateverPass123"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_returns_current_user(client: AsyncClient, db_session):
    creds = await create_test_user(
        db_session, email="analyst@test.com", role="analyst", full_name="Jane Analyst"
    )
    tokens = await login_as(client, creds["email"], creds["password"])

    resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == "analyst@test.com"
    assert data["role"] == "analyst"
    assert data["full_name"] == "Jane Analyst"
    assert data["is_active"] is True


@pytest.mark.asyncio
async def test_me_without_token_rejected(client: AsyncClient):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_with_invalid_token_rejected(client: AsyncClient):
    resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not.a.valid.token"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_refresh_rotates_token(client: AsyncClient, db_session):
    creds = await create_test_user(db_session)
    tokens = await login_as(client, creds["email"], creds["password"])

    resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert resp.status_code == 200
    new_tokens = resp.json()
    assert new_tokens["refresh_token"] != tokens["refresh_token"]
    assert new_tokens["access_token"]

    old_again = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert old_again.status_code == 401


@pytest.mark.asyncio
async def test_logout_revokes_refresh_token(client: AsyncClient, db_session):
    creds = await create_test_user(db_session)
    tokens = await login_as(client, creds["email"], creds["password"])

    resp = await client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert resp.status_code == 204

    refresh_after = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert refresh_after.status_code == 401


@pytest.mark.asyncio
async def test_short_password_rejected_at_user_creation(db_session):
    from backend.app.services.auth import AuthError

    from backend.tests.conftest import create_test_user

    with pytest.raises(AuthError):
        await create_test_user(db_session, email="weak@test.com", password="short")


@pytest.mark.asyncio
async def test_duplicate_email_rejected(db_session):
    from backend.app.services.auth import AuthError

    from backend.tests.conftest import create_test_user

    await create_test_user(db_session, email="dup@test.com")
    with pytest.raises(AuthError):
        await create_test_user(db_session, email="dup@test.com")