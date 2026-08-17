import pytest
from httpx import AsyncClient

from backend.tests.conftest import create_test_complaint


@pytest.mark.asyncio
async def test_create_complaint_success(client: AsyncClient):
    result = await create_test_complaint(client)
    assert result["reference_number"].startswith("CIX-")
    assert result["status"] == "SUBMITTED"
    assert result["status_label"] == "Submitted"
    assert result["category"] == "phishing"


@pytest.mark.asyncio
async def test_reference_number_uniqueness(client: AsyncClient):
    r1 = await create_test_complaint(client)
    r2 = await create_test_complaint(client)
    assert r1["reference_number"] != r2["reference_number"]
    assert r1["reference_number"].startswith("CIX-")
    assert r2["reference_number"].startswith("CIX-")


@pytest.mark.asyncio
async def test_track_complaint(client: AsyncClient):
    created = await create_test_complaint(client)
    resp = await client.get(
        f"/api/v1/public/complaints/{created['reference_number']}",
        headers={"Authorization": ""},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["reference_number"] == created["reference_number"]
    assert data["status"] == "SUBMITTED"


@pytest.mark.asyncio
async def test_track_nonexistent_returns_404(client: AsyncClient):
    resp = await client.get(
        "/api/v1/public/complaints/CIX-2026-999999",
        headers={"Authorization": ""},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_update_notification_preferences(client: AsyncClient):
    created = await create_test_complaint(client)
    resp = await client.put(
        f"/api/v1/public/complaints/{created['reference_number']}/notification-preferences",
        json={"email": True, "in_app": False},
        headers={"Authorization": ""},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["notification_email"] is True
    assert data["notification_in_app"] is False


@pytest.mark.asyncio
async def test_get_updates_empty(client: AsyncClient):
    created = await create_test_complaint(client)
    resp = await client.get(
        f"/api/v1/public/complaints/{created['reference_number']}/updates",
        headers={"Authorization": ""},
    )
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_description_too_short_rejected(client: AsyncClient):
    resp = await client.post(
        "/api/v1/public/complaints",
        json={
            "category": "phishing",
            "description": "too short",
            "incident_datetime": "2026-01-15T10:30:00Z",
            "contact_name": "Test",
        },
        headers={"Authorization": ""},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_invalid_category_rejected(client: AsyncClient):
    resp = await client.post(
        "/api/v1/public/complaints",
        json={
            "category": "nonexistent_category",
            "description": "This complaint has a valid description length for testing purposes.",
            "incident_datetime": "2026-01-15T10:30:00Z",
            "contact_name": "Test User",
        },
        headers={"Authorization": ""},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_auth_token_on_public_endpoint_rejected(client: AsyncClient):
    from backend.app.core.security import create_access_token
    token = create_access_token({"sub": "user@test.com", "role": "public"})
    resp = await client.post(
        "/api/v1/public/complaints",
        json={
            "category": "phishing",
            "description": "This complaint has enough characters for the min length validation.",
            "incident_datetime": "2026-01-15T10:30:00Z",
            "contact_name": "Test User",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403
