"""Tests for step 2.9: slowapi rate limiting wired on key routes."""
import pytest
from httpx import AsyncClient

from backend.app.core.config import get_settings
from backend.app.core.rate_limit import limiter


@pytest.mark.asyncio
async def test_login_rate_limited(client: AsyncClient, monkeypatch):
    monkeypatch.setenv("AUTH_RATE_LIMIT", "2/minute")
    get_settings.cache_clear()
    limiter.reset()

    for _ in range(2):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@test.com", "password": "WrongPassword123!"},
        )
        assert resp.status_code == 401

    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@test.com", "password": "WrongPassword123!"},
    )
    assert resp.status_code == 429
    assert "rate limit" in resp.json().get("error", "").lower()


@pytest.mark.asyncio
async def test_health_not_rate_limited(client: AsyncClient):
    limiter.reset()
    for _ in range(50):
        resp = await client.get("/health")
        assert resp.status_code == 200


@pytest.mark.asyncio
async def test_generous_limits_allow_normal_usage(client: AsyncClient):
    get_settings.cache_clear()
    limiter.reset()
    for _ in range(3):
        resp = await client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@test.com", "password": "WrongPassword123!"},
        )
        assert resp.status_code == 401