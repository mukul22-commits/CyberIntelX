import pytest
from httpx import AsyncClient

from backend.app.models.enums import UserRole
from backend.tests.conftest import create_test_user, login_as


OFFICER_EMAIL = "campaign.officer@test.com"
OFFICER_PASSWORD = "StrongPassword123!"
MISSING_ID = "00000000-0000-0000-0000-000000000000"


async def _setup(client: AsyncClient, db_session) -> dict:
    await create_test_user(
        db_session,
        email=OFFICER_EMAIL,
        role=UserRole.OFFICER,
        full_name="Campaign Test Officer",
    )
    tokens = await login_as(client, OFFICER_EMAIL, OFFICER_PASSWORD)
    return {"Authorization": f"Bearer {tokens['access_token']}"}


async def _create_campaign(
    client: AsyncClient,
    headers: dict,
    **overrides,
) -> dict:
    payload = {
        "name": "Campaign Alpha",
        "description": "Test campaign description",
        "severity": "MEDIUM",
        "status": "OPEN",
        "source": "CISA",
    }
    payload.update(overrides)

    response = await client.post(
        "/api/v1/campaigns/",
        json=payload,
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.asyncio
async def test_campaign_endpoints_require_authentication(client: AsyncClient):
    response = await client.get("/api/v1/campaigns/")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_get_and_statistics_campaign(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    created = await _create_campaign(client, headers)

    assert created["name"] == "Campaign Alpha"
    assert created["severity"] == "MEDIUM"
    assert created["status"] == "OPEN"
    assert created["related_ioc_count"] == 0
    assert created["related_cve_count"] == 0
    assert created["related_alert_count"] == 0

    campaign_id = created["id"]

    fetched = await client.get(
        f"/api/v1/campaigns/{campaign_id}",
        headers=headers,
    )
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["id"] == campaign_id

    statistics = await client.get(
        f"/api/v1/campaigns/{campaign_id}/statistics",
        headers=headers,
    )
    assert statistics.status_code == 200, statistics.text

    stats = statistics.json()
    assert stats["campaign_id"] == campaign_id
    assert stats["campaign_name"] == "Campaign Alpha"
    assert stats["ioc_count"] == 0
    assert stats["cve_count"] == 0
    assert stats["alert_count"] == 0
    assert stats["case_count"] is None


@pytest.mark.asyncio
async def test_campaign_list_filters(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)

    await _create_campaign(
        client,
        headers,
        name="CISA Campaign",
        source="CISA",
    )
    await _create_campaign(
        client,
        headers,
        name="Internal Campaign",
        source="Internal",
    )

    response = await client.get(
        "/api/v1/campaigns/?source=CISA&status=OPEN&severity=MEDIUM",
        headers=headers,
    )
    assert response.status_code == 200, response.text

    campaigns = response.json()
    assert len(campaigns) == 1
    assert campaigns[0]["name"] == "CISA Campaign"


@pytest.mark.asyncio
async def test_update_campaign_name_and_description(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    created = await _create_campaign(client, headers)

    response = await client.post(
        f"/api/v1/campaigns/{created['id']}/status",
        json={
            "name": "Campaign Alpha Updated",
            "description": "Updated campaign description",
        },
        headers=headers,
    )

    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["name"] == "Campaign Alpha Updated"
    assert updated["description"] == "Updated campaign description"


@pytest.mark.asyncio
async def test_missing_campaign_returns_404_for_get_statistics_and_update(
    client: AsyncClient,
    db_session,
):
    headers = await _setup(client, db_session)

    get_response = await client.get(
        f"/api/v1/campaigns/{MISSING_ID}",
        headers=headers,
    )
    assert get_response.status_code == 404

    stats_response = await client.get(
        f"/api/v1/campaigns/{MISSING_ID}/statistics",
        headers=headers,
    )
    assert stats_response.status_code == 404

    update_response = await client.post(
        f"/api/v1/campaigns/{MISSING_ID}/status",
        json={"name": "Does Not Exist"},
        headers=headers,
    )
    assert update_response.status_code == 404
