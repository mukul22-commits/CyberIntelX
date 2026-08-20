import asyncio
import struct

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from backend.app.db.models.evidence import Evidence
from backend.app.models.enums import UserRole
from backend.tests.conftest import create_test_user, login_as

CREDS = {"email": "officer@test.com", "password": "StrongPassword123!"}

PNG_MAGIC = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20
PDF_MAGIC = b"%PDF-1.7\n" + b"x" * 40
TEXT_CONTENT = b"Plain text evidence report.\n" * 10
EICAR = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"

INFECTED = {"status": "INFECTED", "signature": "Eicar-Test-Signature"}
CLEAN = {"status": "CLEAN"}


async def _setup(client: AsyncClient, db_session) -> dict:
    await create_test_user(
        db_session, email=CREDS["email"], role=UserRole.OFFICER, full_name="Officer"
    )
    tokens = await login_as(client, CREDS["email"], CREDS["password"])
    return {"Authorization": f"Bearer {tokens['access_token']}"}


async def _create_case(client: AsyncClient, headers: dict) -> dict:
    resp = await client.post(
        "/api/v1/cases",
        json={
            "title": "File security test case",
            "description": "Case created to exercise upload verification.",
            "category": "phishing",
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _upload(client: AsyncClient, headers: dict, case_id: str, filename: str, content: bytes, mime: str):
    return await client.post(
        "/api/v1/evidence",
        data={"case_id": case_id},
        files={"file": (filename, content, mime)},
        headers=headers,
    )


@pytest.mark.asyncio
async def test_st_file_01_exe_with_png_mime_rejected(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers)
    exe = b"MZ\x90\x00" + b"\x00" * 30

    resp = await _upload(client, headers, case["id"], "malware.exe", exe, "image/png")
    assert resp.status_code == 415, resp.text

    count = (await db_session.execute(select(func.count()).select_from(Evidence))).scalar()
    assert count == 0


@pytest.mark.asyncio
async def test_st_file_07_disallowed_extension_on_allowed_magic(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers)

    resp = await _upload(client, headers, case["id"], "payload.exe", PNG_MAGIC, "image/png")
    assert resp.status_code == 415, resp.text

    count = (await db_session.execute(select(func.count()).select_from(Evidence))).scalar()
    assert count == 0


@pytest.mark.asyncio
async def test_spoofed_text_plain_with_binary_magic(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers)

    resp = await _upload(client, headers, case["id"], "notes.txt", PDF_MAGIC, "text/plain")
    assert resp.status_code == 415, resp.text


@pytest.mark.asyncio
async def test_st_file_03_path_traversal_filename_sanitized(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers)

    resp = await _upload(client, headers, case["id"], "../../etc/passwd", TEXT_CONTENT, "text/plain")
    # Basename has no allowed extension, so it is rejected; the raw path is
    # never used for storage either way (uuid4 stored name).
    assert resp.status_code == 415, resp.text

    count = (await db_session.execute(select(func.count()).select_from(Evidence))).scalar()
    assert count == 0

    # A benign name under the same path shape still works via basename only.
    ok = await _upload(client, headers, case["id"], "..\\..\\tmp\\report.txt", TEXT_CONTENT, "text/plain")
    assert ok.status_code == 201, ok.text
    assert ok.json()["original_filename"] == "report.txt"


@pytest.mark.asyncio
async def test_st_file_04_oversized_file_rejected(client: AsyncClient, db_session, monkeypatch):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers)

    from backend.app.api.v1 import evidence as evidence_api
    from backend.app.services import evidence as evidence_service

    class StubSettings:
        MAX_UPLOAD_SIZE_MB = 1
        EVIDENCE_DIR = evidence_service.get_settings().EVIDENCE_DIR
        AV_ENABLED = False

    monkeypatch.setattr(evidence_api, "settings", StubSettings())
    monkeypatch.setattr(evidence_service, "get_settings", lambda: StubSettings())

    resp = await _upload(client, headers, case["id"], "big.zip", b"PK\x03\x04" + b"\x00" * (2 * 1024 * 1024), "application/zip")
    assert resp.status_code == 413, resp.text

    count = (await db_session.execute(select(func.count()).select_from(Evidence))).scalar()
    assert count == 0


@pytest.mark.asyncio
async def test_st_file_02_eicar_blocked_evidence_not_registered(client: AsyncClient, db_session, monkeypatch):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers)

    from backend.app.services import evidence as evidence_service
    from backend.app.services import scanner

    class StubSettings:
        MAX_UPLOAD_SIZE_MB = 50
        EVIDENCE_DIR = evidence_service.get_settings().EVIDENCE_DIR
        AV_ENABLED = True

    async def fake_scan(content, host=None, port=None, timeout=None):
        if EICAR in content:
            return type("R", (), INFECTED)()
        return type("R", (), CLEAN)()

    monkeypatch.setattr(evidence_service, "get_settings", lambda: StubSettings())
    monkeypatch.setattr(scanner, "clamav_scan", fake_scan)

    resp = await _upload(client, headers, case["id"], "eicar.txt", EICAR, "text/plain")
    assert resp.status_code == 400, resp.text
    assert "antivirus" in resp.json()["detail"].lower()

    count = (await db_session.execute(select(func.count()).select_from(Evidence))).scalar()
    assert count == 0


@pytest.mark.asyncio
async def test_av_fail_open_accepts_with_pending_scan(client: AsyncClient, db_session, monkeypatch):
    headers = await _setup(client, db_session)
    case = await _create_case(client, headers)

    from backend.app.services import evidence as evidence_service
    from backend.app.services import scanner

    class StubSettings:
        MAX_UPLOAD_SIZE_MB = 50
        EVIDENCE_DIR = evidence_service.get_settings().EVIDENCE_DIR
        AV_ENABLED = True

    async def fake_scan(content, host=None, port=None, timeout=None):
        return type("R", (), {"status": "ERROR", "signature": None, "error": "connection refused"})()

    monkeypatch.setattr(evidence_service, "get_settings", lambda: StubSettings())
    monkeypatch.setattr(scanner, "clamav_scan", fake_scan)

    resp = await _upload(client, headers, case["id"], "report.txt", TEXT_CONTENT, "text/plain")
    assert resp.status_code == 201, resp.text
    assert resp.json()["av_status"] == "PENDING_SCAN"

    row = (await db_session.execute(select(Evidence))).scalar_one()
    assert row.av_status == "PENDING_SCAN"


@pytest.mark.asyncio
async def test_clamav_instream_protocol():
    import socket
    import threading

    from backend.app.services.scanner import clamav_scan

    received = []

    def server(sock: socket.socket):
        while True:
            try:
                conn, _ = sock.accept()
            except OSError:
                return
            data = b""
            while True:
                chunk = conn.recv(8192)
                if not chunk:
                    break
                data += chunk
                if data.endswith(struct.pack(">I", 0)):
                    break
            received.append(data)
            if b"EICAR" in data:
                conn.sendall(b"stream: Eicar-Test-Signature FOUND\n")
            else:
                conn.sendall(b"stream: OK\n")
            conn.close()

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    port = sock.getsockname()[1]
    thread = threading.Thread(target=server, args=(sock,), daemon=True)
    thread.start()

    clean = await clamav_scan(b"clean content", host="127.0.0.1", port=port, timeout=2.0)
    assert clean.status == "CLEAN"

    infected = await clamav_scan(EICAR, host="127.0.0.1", port=port, timeout=2.0)
    assert infected.status == "INFECTED"
    assert "Eicar" in infected.signature

    assert received[0].startswith(b"zINSTREAM\x00")
    sock.close()
    thread.join(timeout=3)


@pytest.mark.asyncio
async def test_clamav_fail_open_on_unreachable_endpoint():
    from backend.app.services.scanner import clamav_scan

    result = await clamav_scan(b"data", host="127.0.0.1", port=1, timeout=0.5)
    assert result.status == "ERROR"