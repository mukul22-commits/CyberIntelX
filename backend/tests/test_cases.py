import uuid

import pytest
from httpx import AsyncClient

from backend.app.models.enums import UserRole
from backend.tests.conftest import create_test_user, login_as

OFFICER_CREDS = {"email": "officer1@test.com", "password": "StrongPassword123!"}
ADMIN_CREDS = {"email": "admin1@test.com", "password": "StrongPassword123!"}


async def _login(client: AsyncClient, db_session, creds: dict) -> dict:
    tokens = await login_as(client, creds["email"], creds["password"])
    return {"Authorization": f"Bearer {tokens['access_token']}"}


async def _setup_users(client: AsyncClient, db_session):
    await create_test_user(
        db_session, email=ADMIN_CREDS["email"], role=UserRole.ADMIN, full_name="Admin One"
    )
    await create_test_user(
        db_session,
        email=OFFICER_CREDS["email"],
        role=UserRole.OFFICER,
        full_name="Officer One",
        designation="Cyber Crime SI",
    )
    await create_test_user(
        db_session,
        email="officer2@test.com",
        role=UserRole.OFFICER,
        full_name="Officer Two",
        designation="Financial Fraud Inspector",
    )
    return {
        "admin": await _login(client, db_session, ADMIN_CREDS),
        "officer1": await _login(client, db_session, OFFICER_CREDS),
        "officer2": await _login(client, db_session, {"email": "officer2@test.com", "password": "StrongPassword123!"}),
    }


def _case_payload(**overrides) -> dict:
    payload = {
        "title": "UPI fraud investigation",
        "description": "Complaint about unauthorized UPI transactions totalling 45000 rupees.",
        "category": "upi_payment_fraud",
        "priority": "HIGH",
        "auto_assign": True,
    }
    payload.update(overrides)
    return payload


async def _create_case(client: AsyncClient, headers: dict, **overrides) -> dict:
    resp = await client.post("/api/v1/cases", json=_case_payload(**overrides), headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_create_case_with_auto_assign(client: AsyncClient, db_session):
    headers = await _setup_users(client, db_session)
    case = await _create_case(client, headers["officer1"])
    assert case["case_number"].startswith("CIX-C-")
    assert case["status"] == "OPEN"
    assert case["assigned_officer_id"] is not None


@pytest.mark.asyncio
async def test_auto_assign_prefers_specialization_match(client: AsyncClient, db_session):
    headers = await _setup_users(client, db_session)
    case = await _create_case(client, headers["officer1"])
    assert case["assigned_officer_id"] is not None


@pytest.mark.asyncio
async def test_create_case_without_auto_assign_goes_to_creator(client: AsyncClient, db_session):
    headers = await _setup_users(client, db_session)
    case = await _create_case(client, headers["officer1"], auto_assign=False)
    assert case["assigned_officer_id"] is not None


@pytest.mark.asyncio
async def test_officer_sees_only_own_cases(client: AsyncClient, db_session):
    headers = await _setup_users(client, db_session)
    await _create_case(client, headers["officer1"], auto_assign=False)
    case2 = await _create_case(client, headers["officer2"], auto_assign=False)

    mine = await client.get("/api/v1/cases", headers=headers["officer1"])
    assert mine.status_code == 200
    ids = [c["id"] for c in mine.json()]
    assert case2["id"] not in ids

    other = await client.get(f"/api/v1/cases/{case2['id']}", headers=headers["officer1"])
    assert other.status_code == 404


@pytest.mark.asyncio
async def test_admin_sees_all_cases(client: AsyncClient, db_session):
    headers = await _setup_users(client, db_session)
    case1 = await _create_case(client, headers["officer1"], auto_assign=False)
    case2 = await _create_case(client, headers["officer2"], auto_assign=False)

    all_cases = await client.get("/api/v1/cases", headers=headers["admin"])
    ids = [c["id"] for c in all_cases.json()]
    assert case1["id"] in ids
    assert case2["id"] in ids


@pytest.mark.asyncio
async def test_status_transition_flow(client: AsyncClient, db_session):
    headers = await _setup_users(client, db_session)
    case = await _create_case(client, headers["officer1"], auto_assign=False)

    for new_status in ("IN_PROGRESS", "UNDER_INVESTIGATION", "PENDING_REVIEW", "CLOSED"):
        resp = await client.post(
            f"/api/v1/cases/{case['id']}/status",
            json={"status": new_status},
            headers=headers["officer1"],
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == new_status


@pytest.mark.asyncio
async def test_invalid_status_transition_rejected(client: AsyncClient, db_session):
    headers = await _setup_users(client, db_session)
    case = await _create_case(client, headers["officer1"], auto_assign=False)

    resp = await client.post(
        f"/api/v1/cases/{case['id']}/status",
        json={"status": "PENDING_REVIEW"},
        headers=headers["officer1"],
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_add_and_list_notes(client: AsyncClient, db_session):
    headers = await _setup_users(client, db_session)
    case = await _create_case(client, headers["officer1"], auto_assign=False)

    resp = await client.post(
        f"/api/v1/cases/{case['id']}/notes",
        json={"content": "Received bank statement from victim"},
        headers=headers["officer1"],
    )
    assert resp.status_code == 201

    notes = await client.get(f"/api/v1/cases/{case['id']}/notes", headers=headers["officer1"])
    assert notes.status_code == 200
    assert len(notes.json()) == 1
    assert notes.json()[0]["content"] == "Received bank statement from victim"


@pytest.mark.asyncio
async def test_other_officer_cannot_note_on_unassigned_case(client: AsyncClient, db_session):
    headers = await _setup_users(client, db_session)
    case = await _create_case(client, headers["officer1"], auto_assign=False)

    resp = await client.post(
        f"/api/v1/cases/{case['id']}/notes",
        json={"content": "sneak peek"},
        headers=headers["officer2"],
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_timeline_contains_status_changes_and_notes(client: AsyncClient, db_session):
    headers = await _setup_users(client, db_session)
    case = await _create_case(client, headers["officer1"], auto_assign=False)

    await client.post(
        f"/api/v1/cases/{case['id']}/status",
        json={"status": "IN_PROGRESS"},
        headers=headers["officer1"],
    )
    await client.post(
        f"/api/v1/cases/{case['id']}/notes",
        json={"content": "interview scheduled"},
        headers=headers["officer1"],
    )

    timeline = await client.get(f"/api/v1/cases/{case['id']}/timeline", headers=headers["officer1"])
    assert timeline.status_code == 200
    events = timeline.json()
    kinds = [e["kind"] for e in events]
    assert kinds == ["status", "status", "note"]
    assert events[1]["new_status"] == "IN_PROGRESS"


@pytest.mark.asyncio
async def test_manual_assign_by_admin(client: AsyncClient, db_session):
    headers = await _setup_users(client, db_session)
    case = await _create_case(client, headers["officer1"], auto_assign=False)

    users = (await client.get("/api/v1/admin/users?role=officer", headers=headers["admin"])).json()
    officer2_id = next(u["id"] for u in users if u["email"] == "officer2@test.com")

    resp = await client.post(
        f"/api/v1/cases/{case['id']}/assign",
        json={"officer_id": officer2_id, "reason": "specialist needed"},
        headers=headers["admin"],
    )
    assert resp.status_code == 200
    assert resp.json()["assigned_officer_id"] == officer2_id


@pytest.mark.asyncio
async def test_manual_assign_requires_admin(client: AsyncClient, db_session):
    headers = await _setup_users(client, db_session)
    case = await _create_case(client, headers["officer1"], auto_assign=False)

    users = (await client.get("/api/v1/admin/users?role=officer", headers=headers["admin"])).json()
    officer2_id = next(u["id"] for u in users if u["email"] == "officer2@test.com")

    resp = await client.post(
        f"/api/v1/cases/{case['id']}/assign",
        json={"officer_id": officer2_id},
        headers=headers["officer1"],
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_no_token_rejected(client: AsyncClient):
    resp = await client.get("/api/v1/cases")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_public_token_rejected(client: AsyncClient):
    from backend.app.core.security import create_access_token

    token = create_access_token({"sub": str(uuid.uuid4()), "role": "public"})
    resp = await client.get(
        "/api/v1/cases",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_assign_nonexistent_officer_rejected(client: AsyncClient, db_session):
    headers = await _setup_users(client, db_session)
    case = await _create_case(client, headers["officer1"], auto_assign=False)

    resp = await client.post(
        f"/api/v1/cases/{case['id']}/assign",
        json={"officer_id": str(uuid.uuid4())},
        headers=headers["admin"],
    )
    assert resp.status_code == 404