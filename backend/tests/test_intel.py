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
    admin_tokens = await login_as(client, ADMIN_CREDS["email"], ADMIN_CREDS["password"])
    officer_tokens = await login_as(client, CREDS["email"], CREDS["password"])
    return {
        "admin": {"Authorization": f"Bearer {admin_tokens['access_token']}"},
        "officer": {"Authorization": f"Bearer {officer_tokens['access_token']}"},
    }


async def _rss_stub(fetch_fn=None):
    return [
        {
            "source": "The Hacker News",
            "title": "New phishing campaign uses 203.0.113.77 and evil.example.com",
            "link": "https://example.com/hn-1",
            "severity": "LOW",
            "confidence": 0.4,
            "sentiment": "Neutral",
            "related_iocs": ["203.0.113.77", "evil.example.com"],
        },
        {
            "source": "Bleeping Computer",
            "title": "Ransomware hits healthcare sector",
            "link": "https://example.com/bc-1",
            "severity": "HIGH",
            "confidence": 0.7,
            "sentiment": "Negative",
            "related_iocs": [],
        },
    ]


async def _nvd_stub(fetch_fn=None):
    return {
        "vulnerabilities": [
            {
                "cve": {
                    "id": "CVE-2026-1234",
                    "descriptions": [{"value": "Critical RCE in demo package"}],
                }
            },
            {
                "cve": {
                    "id": "CVE-2026-5678",
                    "descriptions": [{"value": "SQL injection in web console"}],
                }
            },
        ]
    }


async def _vt_stub(fetch_fn=None):
    return {
        "data": [
            {
                "attributes": {
                    "url": "https://evil.example.net/payload",
                    "reputation": -50,
                }
            }
        ]
    }


@pytest.mark.asyncio
async def test_rss_collector_ingest(client: AsyncClient, db_session, monkeypatch):
    from backend.app.services.intel import COLLECTORS

    monkeypatch.setitem(COLLECTORS["rss"], "fn", _rss_stub)
    headers = await _setup(client, db_session)

    resp = await client.post(
        "/api/v1/intel/collectors/rss/run",
        headers=headers["admin"],
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["status"] == "SUCCESS"
    assert data["items_added"] == 2

    events = await client.get("/api/v1/intel/events", headers=headers["officer"])
    assert events.status_code == 200
    assert len(events.json()) == 2
    hacker_news = next(e for e in events.json() if e["source"] == "The Hacker News")
    assert "203.0.113.77" in hacker_news["related_iocs"]
    assert "evil.example.com" in hacker_news["related_iocs"]

    iocs = await client.get("/api/v1/iocs?type=ip", headers=headers["officer"])
    assert any(i["value"] == "203.0.113.77" for i in iocs.json())


@pytest.mark.asyncio
async def test_ingest_dedupe_same_link(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)

    from backend.app.services.intel import IntelService

    async with db_session as db:
        service = IntelService(db)
        run1 = await service.run_collector("rss", fetch_fn=_rss_stub)
        await db.commit()
        assert run1.items_added == 2
        run2 = await service.run_collector("rss", fetch_fn=_rss_stub)
        await db.commit()
        assert run2.items_added == 0
        assert run2.items_skipped == 2

    events = await client.get("/api/v1/intel/events", headers=headers["officer"])
    assert len(events.json()) == 2


@pytest.mark.asyncio
async def test_nvd_collector_ingest(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)

    from backend.app.services.intel import IntelService

    async with db_session as db:
        service = IntelService(db)
        run = await service.run_collector("nvd", fetch_fn=_nvd_stub)
        await db.commit()
        assert run.status.value == "SUCCESS"
        assert run.items_added == 2

    events = await client.get("/api/v1/intel/events?source=NVD-CVE", headers=headers["officer"])
    assert len(events.json()) == 2
    event = events.json()[0]
    assert event["severity"] == "HIGH"
    assert event["threat_score"] == 90
    assert event["related_iocs"] in (["cve-2026-1234"], ["cve-2026-5678"])


@pytest.mark.asyncio
async def test_virustotal_collector_ingest(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)

    from backend.app.services.intel import IntelService

    async with db_session as db:
        service = IntelService(db)
        run = await service.run_collector("virustotal", fetch_fn=_vt_stub)
        await db.commit()
        assert run.status.value == "SUCCESS"
        assert run.items_added == 1

    events = await client.get("/api/v1/intel/events?source=VirusTotal", headers=headers["officer"])
    assert len(events.json()) == 1
    assert events.json()[0]["severity"] == "HIGH"

    url_ioc = await client.get("/api/v1/iocs?type=url", headers=headers["officer"])
    assert any(i["value"] == "https://evil.example.net/payload" for i in url_ioc.json())


@pytest.mark.asyncio
async def test_correlate_by_ioc_value(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)

    from backend.app.services.intel import IntelService

    async with db_session as db:
        service = IntelService(db)
        await service.run_collector("rss", fetch_fn=_rss_stub)
        await db.commit()

    resp = await client.get(
        "/api/v1/intel/correlate?value=evil.example.com",
        headers=headers["officer"],
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["value"] == "evil.example.com"
    assert len(data["events"]) == 1
    assert data["events"][0]["source"] == "The Hacker News"
    assert len(data["iocs"]) == 1
    assert data["iocs"][0]["type"] == "domain"

    no_match = await client.get("/api/v1/intel/correlate?value=nothing.example.com", headers=headers["officer"])
    assert no_match.json()["events"] == []


@pytest.mark.asyncio
async def test_collector_status_requires_admin(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)

    denied = await client.get("/api/v1/intel/collectors", headers=headers["officer"])
    assert denied.status_code == 403

    ok = await client.get("/api/v1/intel/collectors", headers=headers["admin"])
    assert ok.status_code == 200
    names = {c["name"] for c in ok.json()}
    assert names == {"rss", "nvd", "virustotal"}


@pytest.mark.asyncio
async def test_collector_run_requires_admin(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    resp = await client.post("/api/v1/intel/collectors/rss/run", headers=headers["officer"])
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_unknown_collector_404(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    resp = await client.post("/api/v1/intel/collectors/bogus/run", headers=headers["admin"])
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_intel_events_require_auth(client: AsyncClient):
    resp = await client.get("/api/v1/intel/events")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_events_list_filters(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)

    from backend.app.services.intel import IntelService

    async with db_session as db:
        service = IntelService(db)
        await service.run_collector("rss", fetch_fn=_rss_stub)
        await service.run_collector("nvd", fetch_fn=_nvd_stub)
        await db.commit()

    by_severity = await client.get("/api/v1/intel/events?severity=HIGH", headers=headers["officer"])
    assert len(by_severity.json()) == 3

    by_source = await client.get("/api/v1/intel/events?source=The Hacker News", headers=headers["officer"])
    assert len(by_source.json()) == 1

    single = await client.get(f"/api/v1/intel/events/{by_severity.json()[0]['id']}", headers=headers["officer"])
    assert single.status_code == 200
    assert single.json()["id"] == by_severity.json()[0]["id"]