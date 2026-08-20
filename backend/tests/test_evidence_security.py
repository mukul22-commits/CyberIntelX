import re
import uuid
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from backend.app.core.config import get_settings
from backend.app.db.models.evidence import Evidence
from backend.app.db.models.evidence_security import EvidenceAccess, EvidenceCustody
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
        db_session, email="other@test.com", role=UserRole.OFFICER, full_name="Other Officer"
    )
    admin_tokens = await login_as(client, ADMIN_CREDS["email"], ADMIN_CREDS["password"])
    officer_tokens = await login_as(client, CREDS["email"], CREDS["password"])
    other_tokens = await login_as(client, "other@test.com", "StrongPassword123!")
    return {
        "admin": {"Authorization": f"Bearer {admin_tokens['access_token']}"},
        "officer": {"Authorization": f"Bearer {officer_tokens['access_token']}"},
        "other": {"Authorization": f"Bearer {other_tokens['access_token']}"},
    }


async def _create_case(client: AsyncClient, headers: dict) -> dict:
    resp = await client.post(
        "/api/v1/cases",
        json={
            "title": "Evidence security test case",
            "description": "Case created to exercise evidence custody and access controls.",
            "category": "phishing",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _upload(client: AsyncClient, headers: dict, case_id: str) -> dict:
    resp = await client.post(
        "/api/v1/evidence",
        data={"case_id": case_id},
        files={"file": ("report.txt", b"Evidence content with IP 192.168.1.10", "text/plain")},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_evidence_number_format_and_unique(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])
    e1 = await _upload(client, headers["officer"], case["id"])
    e2 = await _upload(client, headers["officer"], case["id"])

    assert re.fullmatch(r"EV-\d{4}-\d{6}", e1["evidence_number"])
    assert e1["evidence_number"] != e2["evidence_number"]


@pytest.mark.asyncio
async def test_access_records_written_for_every_action(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])
    ev = await _upload(client, headers["officer"], case["id"])

    await client.get(f"/api/v1/evidence/{ev['id']}", headers=headers["officer"])
    dl = await client.get(f"/api/v1/evidence/{ev['id']}/download", headers=headers["officer"])
    assert dl.status_code == 200
    await client.post(f"/api/v1/evidence/{ev['id']}/analyze", headers=headers["officer"])

    rows = (await db_session.execute(
        select(EvidenceAccess)
        .where(EvidenceAccess.evidence_id == uuid.UUID(ev["id"]))
        .order_by(EvidenceAccess.accessed_at)
    )).scalars().all()
    actions = [r.action.value for r in rows]
    assert actions == ["view", "view", "download", "analyze"]
    assert all(r.result == "SUCCESS" for r in rows)


@pytest.mark.asyncio
async def test_tampered_file_blocks_download(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])
    ev = await _upload(client, headers["officer"], case["id"])

    row = (await db_session.execute(
        select(Evidence).where(Evidence.id == uuid.UUID(ev["id"]))
    )).scalar_one()
    tampered_path = Path(get_settings().EVIDENCE_DIR) / row.stored_filename
    tampered_path.write_bytes(b"TAMPERED-CONTENT")

    resp = await client.get(f"/api/v1/evidence/{ev['id']}/download", headers=headers["officer"])
    assert resp.status_code == 409

    denied = (await db_session.execute(
        select(EvidenceAccess).where(
            EvidenceAccess.evidence_id == uuid.UUID(ev["id"]),
            EvidenceAccess.action == "denied",
        )
    )).scalars().all()
    assert len(denied) == 1
    assert denied[0].result == "DENIED"


@pytest.mark.asyncio
async def test_custody_transfer_requires_recipient_confirmation(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])
    ev = await _upload(client, headers["officer"], case["id"])

    # Admin looks up the recipient user id.
    users = (await client.get(
        "/api/v1/admin/users?role=officer",
        headers=headers["admin"],
    )).json()
    recipient_id = next(u["id"] for u in users if u["email"] == "other@test.com")

    resp = await client.post(
        f"/api/v1/evidence/{ev['id']}/transfer",
        json={"to_user_id": recipient_id, "reason": "Forensic handover"},
        headers=headers["officer"],
    )
    assert resp.status_code == 201, resp.text
    custody_id = resp.json()["id"]

    detail = await client.get(f"/api/v1/evidence/{ev['id']}", headers=headers["officer"])
    assert detail.json()["custody_status"] == "CHECKED_OUT"

    # Wrong recipient cannot confirm.
    wrong = await client.post(
        f"/api/v1/evidence/{ev['id']}/transfer/confirm",
        json={"custody_id": custody_id},
        headers=headers["officer"],
    )
    assert wrong.status_code == 400

    ok = await client.post(
        f"/api/v1/evidence/{ev['id']}/transfer/confirm",
        json={"custody_id": custody_id},
        headers=headers["other"],
    )
    assert ok.status_code == 200
    assert ok.json()["received_at"] is not None

    detail = await client.get(f"/api/v1/evidence/{ev['id']}", headers=headers["admin"])
    assert detail.json()["custody_status"] == "IN_CUSTODY"

    chain = (await client.get(
        f"/api/v1/evidence/{ev['id']}/custody", headers=headers["admin"]
    )).json()
    assert len(chain) == 1
    assert chain[0]["to_user_id"] == recipient_id


@pytest.mark.asyncio
async def test_sealed_evidence_cannot_transfer(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])
    ev = await _upload(client, headers["officer"], case["id"])

    seal = await client.post(
        f"/api/v1/evidence/{ev['id']}/seal",
        json={"reason": "Case closed"},
        headers=headers["officer"],
    )
    assert seal.status_code == 200
    assert seal.json()["custody_status"] == "SEALED"
    assert seal.json()["sealed_at"] is not None

    users = (await client.get(
        "/api/v1/admin/users?role=officer",
        headers=headers["admin"],
    )).json()
    recipient_id = next(u["id"] for u in users if u["email"] == "other@test.com")

    resp = await client.post(
        f"/api/v1/evidence/{ev['id']}/transfer",
        json={"to_user_id": recipient_id, "reason": "Late handover"},
        headers=headers["officer"],
    )
    assert resp.status_code == 400
    assert "sealed" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_access_history_requires_scope(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers["officer"])
    ev = await _upload(client, headers["officer"], case["id"])

    # The case is assigned to the officer only; other officer is denied.
    resp = await client.get(f"/api/v1/evidence/{ev['id']}/access", headers=headers["other"])
    assert resp.status_code == 404

    rows = await client.get(f"/api/v1/evidence/{ev['id']}/access", headers=headers["officer"])
    assert rows.status_code == 200
    assert len(rows.json()) >= 1