import pytest
from httpx import AsyncClient

from backend.app.models.enums import UserRole
from backend.app.services import iocs as iocs_service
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


@pytest.mark.asyncio
async def test_create_ioc_success(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)

    resp = await client.post(
        "/api/v1/iocs",
        json={
            "type": "ip",
            "value": "203.0.113.42",
            "confidence": 0.8,
            "severity": "HIGH",
            "source": "evidence-analysis",
            "tags": ["phishing", "campaign-x"],
        },
        headers=headers["officer"],
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["type"] == "ip"
    assert data["value"] == "203.0.113.42"
    assert data["confidence"] == 0.8
    assert data["severity"] == "HIGH"
    assert data["source"] == "evidence-analysis"
    assert data["tags"] == ["phishing", "campaign-x"]


@pytest.mark.asyncio
async def test_create_ioc_normalizes_values(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)

    domain = await client.post(
        "/api/v1/iocs",
        json={"type": "domain", "value": "EVIL.Example.COM."},
        headers=headers["officer"],
    )
    assert domain.status_code == 201
    assert domain.json()["value"] == "evil.example.com"

    ip = await client.post(
        "/api/v1/iocs",
        json={"type": "ip", "value": "008.007.006.005"},
        headers=headers["officer"],
    )
    assert ip.status_code == 201
    assert ip.json()["value"] == "8.7.6.5"

    sha = await client.post(
        "/api/v1/iocs",
        json={"type": "sha256", "value": "A" * 64},
        headers=headers["officer"],
    )
    assert sha.status_code == 201
    assert sha.json()["value"] == "a" * 64


@pytest.mark.asyncio
async def test_create_ioc_invalid_value_rejected(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)

    resp = await client.post(
        "/api/v1/iocs",
        json={"type": "ip", "value": "999.1.1.1"},
        headers=headers["officer"],
    )
    assert resp.status_code == 400

    bad_hash = await client.post(
        "/api/v1/iocs",
        json={"type": "sha256", "value": "not-a-hash"},
        headers=headers["officer"],
    )
    assert bad_hash.status_code == 400


@pytest.mark.asyncio
async def test_create_ioc_duplicate_upserts(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)

    first = await client.post(
        "/api/v1/iocs",
        json={"type": "ip", "value": "198.51.100.7", "confidence": 0.3},
        headers=headers["officer"],
    )
    assert first.status_code == 201

    second = await client.post(
        "/api/v1/iocs",
        json={"type": "ip", "value": "198.51.100.7", "confidence": 0.9},
        headers=headers["officer"],
    )
    assert second.status_code == 201
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["confidence"] == 0.9

    listing = await client.get("/api/v1/iocs", headers=headers["officer"])
    assert len(listing.json()) == 1


@pytest.mark.asyncio
async def test_list_iocs_filters(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    for value, ioc_type, severity, confidence in [
        ("203.0.113.1", "ip", "HIGH", 0.9),
        ("evil.example.com", "domain", "CRITICAL", 0.95),
        ("203.0.113.2", "ip", "LOW", 0.2),
    ]:
        resp = await client.post(
            "/api/v1/iocs",
            json={"type": ioc_type, "value": value, "severity": severity, "confidence": confidence},
            headers=headers["officer"],
        )
        assert resp.status_code == 201

    by_type = await client.get("/api/v1/iocs?type=ip", headers=headers["officer"])
    assert len(by_type.json()) == 2

    by_severity = await client.get("/api/v1/iocs?severity=CRITICAL", headers=headers["officer"])
    assert len(by_severity.json()) == 1
    assert by_severity.json()[0]["value"] == "evil.example.com"

    by_confidence = await client.get("/api/v1/iocs?min_confidence=0.9", headers=headers["officer"])
    assert len(by_confidence.json()) == 2


@pytest.mark.asyncio
async def test_search_iocs_by_query(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    await client.post(
        "/api/v1/iocs",
        json={"type": "domain", "value": "phishy-bank.example.com", "source": "feodo"},
        headers=headers["officer"],
    )

    by_value = await client.get("/api/v1/iocs/search?q=phishy", headers=headers["officer"])
    assert by_value.status_code == 200
    assert len(by_value.json()) == 1
    assert by_value.json()[0]["value"] == "phishy-bank.example.com"

    by_source = await client.get("/api/v1/iocs/search?q=feodo", headers=headers["officer"])
    assert len(by_source.json()) == 1

    no_match = await client.get("/api/v1/iocs/search?q=zzzznothing", headers=headers["officer"])
    assert no_match.json() == []


@pytest.mark.asyncio
async def test_iocs_require_auth(client: AsyncClient):
    resp = await client.get("/api/v1/iocs")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_delete_ioc_requires_admin(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    created = await client.post(
        "/api/v1/iocs",
        json={"type": "ip", "value": "203.0.113.9"},
        headers=headers["officer"],
    )
    ioc_id = created.json()["id"]

    denied = await client.delete(f"/api/v1/iocs/{ioc_id}", headers=headers["officer"])
    assert denied.status_code == 403

    deleted = await client.delete(f"/api/v1/iocs/{ioc_id}", headers=headers["admin"])
    assert deleted.status_code == 204

    gone = await client.get(f"/api/v1/iocs/{ioc_id}", headers=headers["officer"])
    assert gone.status_code == 404


@pytest.mark.asyncio
async def test_update_ioc_admin_only(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    created = await client.post(
        "/api/v1/iocs",
        json={"type": "ip", "value": "203.0.113.10", "confidence": 0.5},
        headers=headers["officer"],
    )
    ioc_id = created.json()["id"]

    denied = await client.put(
        f"/api/v1/iocs/{ioc_id}",
        json={"confidence": 1.0},
        headers=headers["officer"],
    )
    assert denied.status_code == 403

    updated = await client.put(
        f"/api/v1/iocs/{ioc_id}",
        json={"confidence": 1.0, "severity": "CRITICAL"},
        headers=headers["admin"],
    )
    assert updated.status_code == 200
    assert updated.json()["confidence"] == 1.0
    assert updated.json()["severity"] == "CRITICAL"


@pytest.mark.asyncio
async def test_enrich_ioc_success(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    created = await client.post(
        "/api/v1/iocs",
        json={"type": "ip", "value": "185.45.7.10"},
        headers=headers["officer"],
    )
    ioc_id = created.json()["id"]

    resp = await client.post(f"/api/v1/iocs/{ioc_id}/enrich", headers=headers["officer"])
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["provider"] == "aggregate"
    assert data["verdict"] == "MALICIOUS"
    assert data["score"] == 25
    assert data["ioc_id"] == ioc_id

    reputation = await client.get(f"/api/v1/iocs/{ioc_id}/reputation", headers=headers["officer"])
    assert reputation.status_code == 200
    providers = {r["provider"] for r in reputation.json()}
    assert providers == {"virustotal", "nvd", "geoip", "aggregate"}


@pytest.mark.asyncio
async def test_enrich_ioc_rate_limited(client: AsyncClient, db_session, monkeypatch):
    from backend.app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "MAX_ENRICHMENTS_PER_DAY", 1)
    iocs_service._daily_counts.clear()

    headers = await _setup(client, db_session)
    created = await client.post(
        "/api/v1/iocs",
        json={"type": "ip", "value": "8.8.8.8"},
        headers=headers["officer"],
    )
    ioc_id = created.json()["id"]

    first = await client.post(f"/api/v1/iocs/{ioc_id}/enrich", headers=headers["officer"])
    assert first.status_code == 200

    second = await client.post(f"/api/v1/iocs/{ioc_id}/enrich", headers=headers["officer"])
    assert second.status_code == 429
    assert "limit" in second.json()["detail"]


@pytest.mark.asyncio
async def test_enrich_unknown_ioc_404(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    resp = await client.post(
        "/api/v1/iocs/00000000-0000-0000-0000-000000000000/enrich",
        headers=headers["officer"],
    )
    assert resp.status_code == 404