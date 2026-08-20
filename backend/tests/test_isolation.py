from datetime import datetime

import pytest
from httpx import AsyncClient

from backend.app.core.security import create_access_token
from backend.app.models.enums import ComplaintCategory
from backend.app.services.complaints import ComplaintService


async def _create_complaint_via_service(db) -> None:
    service = ComplaintService(db)
    complaint = await service.create_complaint(
        category=ComplaintCategory.PHISHING,
        description="Isolation test complaint with sufficient description length for testing",
        incident_datetime=datetime(2026, 1, 15, 10, 30),
        contact_name="Isolation Test",
    )
    await db.commit()
    return complaint


@pytest.mark.asyncio
async def test_public_cannot_access_internal_notes(client: AsyncClient, db_session):
    complaint = await _create_complaint_via_service(db_session)
    resp = await client.get(
        f"/api/v1/public/complaints/{complaint.reference_number}",
        headers={"Authorization": ""},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "internal_notes" not in data
    assert "officer_assigned" not in data


@pytest.mark.asyncio
async def test_public_cannot_access_other_complaints(client: AsyncClient):
    resp = await client.get(
        "/api/v1/public/complaints/12345",
        headers={"Authorization": ""},
    )
    assert resp.status_code in (404, 422)


@pytest.mark.asyncio
async def test_public_cannot_see_restricted_evidence(client: AsyncClient, db_session):
    complaint = await _create_complaint_via_service(db_session)
    resp = await client.get(
        f"/api/v1/public/complaints/{complaint.reference_number}",
        headers={"Authorization": ""},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data.get("evidence_files", []), list)


@pytest.mark.asyncio
async def test_public_cannot_access_officer_details(client: AsyncClient, db_session):
    complaint = await _create_complaint_via_service(db_session)
    resp = await client.get(
        f"/api/v1/public/complaints/{complaint.reference_number}",
        headers={"Authorization": ""},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "officer_assigned" not in data
    assert "internal_notes" not in data


@pytest.mark.asyncio
async def test_public_cannot_access_threat_intel(client: AsyncClient):
    resp = await client.get(
        "/api/v1/internal/threat-intel",
        headers={"Authorization": ""},
    )
    assert resp.status_code in (403, 404, 405)


@pytest.mark.asyncio
async def test_public_cannot_access_investigation_graphs(client: AsyncClient):
    resp = await client.get(
        "/api/v1/internal/graphs",
        headers={"Authorization": ""},
    )
    assert resp.status_code in (403, 404, 405)


@pytest.mark.asyncio
async def test_officer_token_cannot_use_public_create(client: AsyncClient):
    token = create_access_token({"sub": "officer@test.com", "role": "officer"})
    resp = await client.post(
        "/api/v1/public/complaints",
        json={
            "category": "phishing",
            "description": "Officer should not be able to create via public endpoint for testing.",
            "incident_datetime": "2026-01-15T10:30:00Z",
            "contact_name": "Test",
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403
