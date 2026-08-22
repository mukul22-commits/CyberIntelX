"""Tests for the internal complaints API (G1/G2/G4/G6) and threat monitoring API (G3)."""
import pytest
from httpx import AsyncClient

from backend.tests.conftest import (
    admin_headers,
    create_test_complaint,
    officer_headers,
    public_headers,
)


# ---------------------------------------------------------------------------
# G1: List complaints
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_complaints_empty(client: AsyncClient):
    resp = await client.get("/api/v1/complaints/", headers=officer_headers())
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_list_complaints_returns_created(client: AsyncClient):
    created = await create_test_complaint(client)
    resp = await client.get("/api/v1/complaints/", headers=officer_headers())
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) >= 1
    assert items[0]["reference_number"] == created["reference_number"]


@pytest.mark.asyncio
async def test_list_complaints_filter_status(client: AsyncClient):
    await create_test_complaint(client)
    resp = await client.get(
        "/api/v1/complaints/",
        params={"status": "CLOSED"},
        headers=officer_headers(),
    )
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_list_complaints_search_q(client: AsyncClient):
    created = await create_test_complaint(client)
    resp = await client.get(
        "/api/v1/complaints/",
        params={"q": "Test Citizen"},
        headers=officer_headers(),
    )
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


@pytest.mark.asyncio
async def test_list_complaints_unauthorized(client: AsyncClient):
    resp = await client.get("/api/v1/complaints/")
    assert resp.status_code in (401, 403)


# ---------------------------------------------------------------------------
# G1: Get single complaint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_complaint(client: AsyncClient):
    created = await create_test_complaint(client)
    resp = await client.get(
        f"/api/v1/complaints/{created['id']}",
        headers=officer_headers(),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["reference_number"] == created["reference_number"]
    assert data["description"]


@pytest.mark.asyncio
async def test_get_complaint_not_found(client: AsyncClient):
    import uuid
    fake_id = str(uuid.uuid4())
    resp = await client.get(
        f"/api/v1/complaints/{fake_id}",
        headers=officer_headers(),
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# G2: Update status
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_update_complaint_status(client: AsyncClient):
    created = await create_test_complaint(client)
    resp = await client.put(
        f"/api/v1/complaints/{created['id']}/status",
        json={"status": "UNDER_REVIEW", "note": "Starting review"},
        headers=officer_headers(),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "UNDER_REVIEW"


@pytest.mark.asyncio
async def test_update_complaint_status_invalid_transition(client: AsyncClient):
    created = await create_test_complaint(client)
    await client.put(
        f"/api/v1/complaints/{created['id']}/status",
        json={"status": "CLOSED"},
        headers=officer_headers(),
    )
    resp = await client.put(
        f"/api/v1/complaints/{created['id']}/status",
        json={"status": "UNDER_REVIEW"},
        headers=officer_headers(),
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_update_complaint_status_not_found(client: AsyncClient):
    import uuid
    fake_id = str(uuid.uuid4())
    resp = await client.put(
        f"/api/v1/complaints/{fake_id}/status",
        json={"status": "UNDER_REVIEW"},
        headers=officer_headers(),
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# G2: Assign officer
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_assign_complaint_by_name(client: AsyncClient):
    created = await create_test_complaint(client)
    resp = await client.put(
        f"/api/v1/complaints/{created['id']}/assign",
        json={"officer_name": "Officer Smith"},
        headers=officer_headers(),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["officer_assigned"] == "Officer Smith"


@pytest.mark.asyncio
async def test_assign_complaint_no_name(client: AsyncClient):
    created = await create_test_complaint(client)
    resp = await client.put(
        f"/api/v1/complaints/{created['id']}/assign",
        json={},
        headers=officer_headers(),
    )
    assert resp.status_code == 400


# ---------------------------------------------------------------------------
# G2: Update notes
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_update_complaint_notes(client: AsyncClient):
    created = await create_test_complaint(client)
    resp = await client.put(
        f"/api/v1/complaints/{created['id']}/notes",
        json={"internal_notes": "Investigation notes here"},
        headers=officer_headers(),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["internal_notes"] == "Investigation notes here"


# ---------------------------------------------------------------------------
# G4: Complaint timeline
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_complaint_timeline(client: AsyncClient):
    created = await create_test_complaint(client)
    await client.put(
        f"/api/v1/complaints/{created['id']}/status",
        json={"status": "UNDER_REVIEW"},
        headers=officer_headers(),
    )
    resp = await client.get(
        f"/api/v1/complaints/{created['id']}/timeline",
        headers=officer_headers(),
    )
    assert resp.status_code == 200
    events = resp.json()
    assert len(events) >= 2
    actions = [e["kind"] for e in events]
    assert "CREATED" in actions
    assert "STATUS_CHANGED" in actions


@pytest.mark.asyncio
async def test_complaint_timeline_not_found(client: AsyncClient):
    import uuid
    fake_id = str(uuid.uuid4())
    resp = await client.get(
        f"/api/v1/complaints/{fake_id}/timeline",
        headers=officer_headers(),
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# G6: Summary
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_complaint_summary(client: AsyncClient):
    await create_test_complaint(client)
    await create_test_complaint(client)
    resp = await client.get(
        "/api/v1/complaints/summary",
        headers=officer_headers(),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 2
    assert "by_status" in data


# ---------------------------------------------------------------------------
# Add complaint update
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_add_complaint_update(client: AsyncClient):
    created = await create_test_complaint(client)
    resp = await client.post(
        f"/api/v1/complaints/{created['id']}/updates",
        json={"message": "Officer has been assigned", "visible_to_public": True},
        headers=officer_headers(),
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["message"] == "Officer has been assigned"


# ---------------------------------------------------------------------------
# G3: Threat monitoring feed
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_threat_feed_empty(client: AsyncClient):
    resp = await client.get(
        "/api/v1/threat-monitoring/feed",
        headers=officer_headers(),
    )
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_threat_feed_summary_empty(client: AsyncClient):
    resp = await client.get(
        "/api/v1/threat-monitoring/feed/summary",
        headers=officer_headers(),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0
    assert data["by_source"] == {}


# ---------------------------------------------------------------------------
# G7: Complaint evidence
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_complaint_evidence_empty(client: AsyncClient):
    created = await create_test_complaint(client)
    resp = await client.get(
        f"/api/v1/complaints/{created['id']}/evidence",
        headers=officer_headers(),
    )
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_list_complaint_evidence_not_found(client: AsyncClient):
    import uuid
    fake_id = str(uuid.uuid4())
    resp = await client.get(
        f"/api/v1/complaints/{fake_id}/evidence",
        headers=officer_headers(),
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_download_complaint_evidence_not_found(client: AsyncClient):
    import uuid
    fake_id = str(uuid.uuid4())
    resp = await client.get(
        f"/api/v1/complaints/{fake_id}/evidence/0/download",
        headers=officer_headers(),
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_download_complaint_evidence_index_out_of_range(client: AsyncClient):
    created = await create_test_complaint(client)
    resp = await client.get(
        f"/api/v1/complaints/{created['id']}/evidence/99/download",
        headers=officer_headers(),
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_threat_feed_unauthorized(client: AsyncClient):
    resp = await client.get("/api/v1/threat-monitoring/feed")
    assert resp.status_code in (401, 403)


# ---------------------------------------------------------------------------
# Auth required for all internal endpoints
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_internal_complaints_require_auth(client: AsyncClient):
    resp = await client.get("/api/v1/complaints/")
    assert resp.status_code in (401, 403)
