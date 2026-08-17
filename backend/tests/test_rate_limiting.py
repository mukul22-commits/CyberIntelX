import pytest
from httpx import AsyncClient

from backend.tests.conftest import create_test_complaint


@pytest.mark.asyncio
async def test_multiple_complaints_allowed_within_limit(client: AsyncClient):
    for i in range(3):
        result = await create_test_complaint(
            client,
            description=f"Rate limit test complaint number {i} with enough characters for validation.",
        )
        assert result["reference_number"].startswith("CIX-")


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient):
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
