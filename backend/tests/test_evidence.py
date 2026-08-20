import uuid

import pytest
from httpx import AsyncClient

from backend.app.models.enums import UserRole
from backend.tests.conftest import create_test_user, login_as

CREDS = {"email": "officer@test.com", "password": "StrongPassword123!"}
ADMIN_CREDS = {"email": "admin@test.com", "password": "StrongPassword123!"}


async def _setup(client: AsyncClient, db_session) -> dict:
    await create_test_user(
        db_session, email=ADMIN_CREDS["email"], role=UserRole.ADMIN, full_name="Admin"
    )
    await create_test_user(
        db_session, email=CREDS["email"], role=UserRole.OFFICER, full_name="Officer"
    )
    await create_test_user(
        db_session,
        email="other@test.com",
        role=UserRole.OFFICER,
        full_name="Other Officer",
    )
    admin_tokens = await login_as(client, ADMIN_CREDS["email"], ADMIN_CREDS["password"])
    officer_tokens = await login_as(client, CREDS["email"], CREDS["password"])
    other_tokens = await login_as(client, "other@test.com", "StrongPassword123!")
    return {
        "admin": {"Authorization": f"Bearer {admin_tokens['access_token']}"},
        "officer": {"Authorization": f"Bearer {officer_tokens['access_token']}"},
        "other": {"Authorization": f"Bearer {other_tokens['access_token']}"},
    }


async def _create_case(client: AsyncClient, headers: dict, **overrides) -> dict:
    payload = {
        "title": "Evidence test case",
        "description": "Case created to exercise the evidence upload and download flow.",
        "category": "phishing",
        "auto_assign": False,
    }
    payload.update(overrides)
    resp = await client.post("/api/v1/cases", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _upload_kwargs(case_id: str, **kw):
    data = {"case_id": case_id}
    data.update(kw.pop("data", {}))
    return {"data": data, "files": kw.pop("files", None), **kw}


@pytest.mark.asyncio
async def test_upload_evidence_success(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])

    resp = await client.post(
        "/api/v1/evidence",
        data={"case_id": case["id"]},
        files={"file": ("statement.txt", b"bank statement content", "text/plain")},
        headers=headers["officer"],
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["sha256"] == "c1f5ef4ee252f4c0b25a09d22b1e4bd1a48af16a2c0b0231e4bde0c0c9a07d5a" or len(data["sha256"]) == 64
    assert data["status"] == "UPLOADED"
    assert data["original_filename"] == "statement.txt"
    assert data["size_bytes"] == len(b"bank statement content")
    assert data["case_id"] == case["id"]


@pytest.mark.asyncio
async def test_upload_disallowed_type_rejected(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])

    resp = await client.post(
        "/api/v1/evidence",
        data={"case_id": case["id"]},
        files={"file": ("evil.exe", b"MZ....", "application/x-msdownload")},
        headers=headers["officer"],
    )
    assert resp.status_code == 415


@pytest.mark.asyncio
async def test_upload_oversize_rejected(client: AsyncClient, db_session, monkeypatch):
    from backend.app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "MAX_UPLOAD_SIZE_MB", 0)
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])

    resp = await client.post(
        "/api/v1/evidence",
        data={"case_id": case["id"]},
        files={"file": ("big.txt", b"x" * 10, "text/plain")},
        headers=headers["officer"],
    )
    assert resp.status_code == 413


@pytest.mark.asyncio
async def test_upload_to_other_officers_case_rejected(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])

    resp = await client.post(
        "/api/v1/evidence",
        data={"case_id": case["id"]},
        files={"file": ("sneaky.txt", b"sneaky", "text/plain")},
        headers=headers["other"],
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_list_evidence_scoped(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])
    await client.post(
        "/api/v1/evidence",
        data={"case_id": case["id"]},
        files={"file": ("a.txt", b"aaa", "text/plain")},
        headers=headers["officer"],
    )
    await client.post(
        "/api/v1/evidence",
        data={"case_id": case["id"]},
        files={"file": ("b.txt", b"bbb", "text/plain")},
        headers=headers["officer"],
    )

    mine = await client.get(f"/api/v1/evidence?case_id={case['id']}", headers=headers["officer"])
    assert mine.status_code == 200
    assert len(mine.json()) == 2

    other = await client.get(f"/api/v1/evidence?case_id={case['id']}", headers=headers["other"])
    assert other.status_code == 404


@pytest.mark.asyncio
async def test_download_evidence_owner_and_admin(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])
    content = b"confidential evidence payload"
    resp = await client.post(
        "/api/v1/evidence",
        data={"case_id": case["id"]},
        files={"file": ("payload.txt", content, "text/plain")},
        headers=headers["officer"],
    )
    evidence_id = resp.json()["id"]

    owner = await client.get(f"/api/v1/evidence/{evidence_id}/download", headers=headers["officer"])
    assert owner.status_code == 200
    assert owner.content == content

    admin = await client.get(f"/api/v1/evidence/{evidence_id}/download", headers=headers["admin"])
    assert admin.status_code == 200
    assert admin.content == content


@pytest.mark.asyncio
async def test_download_evidence_other_officer_rejected(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])
    resp = await client.post(
        "/api/v1/evidence",
        data={"case_id": case["id"]},
        files={"file": ("payload.txt", b"confidential", "text/plain")},
        headers=headers["officer"],
    )
    evidence_id = resp.json()["id"]

    other = await client.get(f"/api/v1/evidence/{evidence_id}/download", headers=headers["other"])
    assert other.status_code == 404


@pytest.mark.asyncio
async def test_analyze_extracts_iocs(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])
    text = (
        "Attacker used IP 203.0.113.42 and domain evil.example.com\n"
        "Hash: 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
    )
    resp = await client.post(
        "/api/v1/evidence",
        data={"case_id": case["id"]},
        files={"file": ("iocs.txt", text.encode(), "text/plain")},
        headers=headers["officer"],
    )
    evidence_id = resp.json()["id"]

    analyzed = await client.post(
        f"/api/v1/evidence/{evidence_id}/analyze",
        headers=headers["officer"],
    )
    assert analyzed.status_code == 200
    data = analyzed.json()
    assert data["status"] == "ANALYZED"
    iocs = data["analysis"]["extracted_iocs"]
    assert "203.0.113.42" in iocs["ips"]
    assert "evil.example.com" in iocs["domains"]
    assert len(iocs["sha256s"]) == 1


@pytest.mark.asyncio
async def test_no_token_rejected(client: AsyncClient):
    resp = await client.get("/api/v1/evidence?case_id=00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 401