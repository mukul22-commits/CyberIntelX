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


async def _create_rule(client: AsyncClient, headers: dict, **overrides) -> dict:
    payload = {
        "name": "ioc-critical-match",
        "trigger": "severity>=HIGH",
        "severity": "CRITICAL",
        "threshold": 1,
        "window_minutes": 10,
        "channels": ["in_app", "email"],
    }
    payload.update(overrides)
    resp = await client.post("/api/v1/alerts/rules", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


async def _evaluate(client: AsyncClient, headers: dict, **overrides) -> dict:
    payload = {
        "type": "intel_event",
        "severity": "HIGH",
        "source": "NVD-CVE",
        "value": "evil.example.com",
        "title": "High severity event",
    }
    payload.update(overrides)
    resp = await client.post("/api/v1/alerts/evaluate", json=payload, headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_create_rule_admin_only(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)

    denied = await client.post(
        "/api/v1/alerts/rules",
        json={"name": "x", "trigger": "severity>=HIGH"},
        headers=headers["officer"],
    )
    assert denied.status_code == 403

    rule = await _create_rule(client, headers["admin"])
    assert rule["name"] == "ioc-critical-match"
    assert rule["severity"] == "CRITICAL"
    assert rule["enabled"] is True
    assert rule["channels"] == ["in_app", "email"]


@pytest.mark.asyncio
async def test_evaluate_fires_alert(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    rule = await _create_rule(client, headers["admin"])

    created = await _evaluate(client, headers["admin"])
    assert len(created) == 1
    alert = created[0]
    assert alert["rule_id"] == rule["id"]
    assert alert["severity"] == "CRITICAL"
    assert alert["status"] == "NEW"
    assert alert["related_value"] == "evil.example.com"

    alerts = await client.get("/api/v1/alerts", headers=headers["officer"])
    assert len(alerts.json()) == 1


@pytest.mark.asyncio
async def test_alert_dedupe_same_day(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    await _create_rule(client, headers["admin"])

    await _evaluate(client, headers["admin"])
    await _evaluate(client, headers["admin"])
    await _evaluate(client, headers["admin"])

    alerts = await client.get("/api/v1/alerts", headers=headers["officer"])
    assert len(alerts.json()) == 1
    assert alerts.json()[0]["hit_count"] == 3


@pytest.mark.asyncio
async def test_threshold_requires_hits_in_window(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    await _create_rule(client, headers["admin"], name="burst-rule", threshold=3, window_minutes=10)

    first = await _evaluate(client, headers["admin"])
    assert first == []
    second = await _evaluate(client, headers["admin"])
    assert second == []
    third = await _evaluate(client, headers["admin"])
    assert len(third) == 1
    assert third[0]["hit_count"] == 3

    fourth = await _evaluate(client, headers["admin"])
    assert fourth == []

    alerts = await client.get("/api/v1/alerts", headers=headers["officer"])
    assert len(alerts.json()) == 1


@pytest.mark.asyncio
async def test_trigger_no_match_no_alert(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    await _create_rule(client, headers["admin"], name="high-only", trigger="severity>=HIGH")

    created = await _evaluate(client, headers["admin"], severity="LOW", value="benign.example.com")
    assert created == []


@pytest.mark.asyncio
async def test_disabled_rule_does_not_fire(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    rule = await _create_rule(client, headers["admin"])

    toggle = await client.post(f"/api/v1/alerts/rules/{rule['id']}/toggle?enabled=false", headers=headers["admin"])
    assert toggle.status_code == 200
    assert toggle.json()["enabled"] is False

    created = await _evaluate(client, headers["admin"])
    assert created == []

    re_enable = await client.post(f"/api/v1/alerts/rules/{rule['id']}/toggle?enabled=true", headers=headers["admin"])
    assert re_enable.json()["enabled"] is True


@pytest.mark.asyncio
async def test_acknowledge_and_resolve_alert(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    await _create_rule(client, headers["admin"])
    created = await _evaluate(client, headers["admin"])
    alert_id = created[0]["id"]

    ack = await client.post(f"/api/v1/alerts/{alert_id}/acknowledge", headers=headers["officer"])
    assert ack.status_code == 200
    assert ack.json()["status"] == "ACKNOWLEDGED"

    resolved = await client.post(f"/api/v1/alerts/{alert_id}/resolve", headers=headers["officer"])
    assert resolved.json()["status"] == "RESOLVED"

    filtered = await client.get("/api/v1/alerts?status=RESOLVED", headers=headers["officer"])
    assert len(filtered.json()) == 1

    missing = await client.post(
        "/api/v1/alerts/00000000-0000-0000-0000-000000000000/acknowledge",
        headers=headers["officer"],
    )
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_alerts_require_auth(client: AsyncClient):
    resp = await client.get("/api/v1/alerts")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_event_bus_wires_intel_ingest(client: AsyncClient, db_session, monkeypatch):
    from backend.app.services.intel import COLLECTORS

    async def _nvd_stub(fetch_fn=None):
        return [
            {
                "source": "NVD-CVE",
                "title": "CVE-2026-9999 - Critical auth bypass",
                "link": "https://nvd.nist.gov/vuln/detail/CVE-2026-9999",
                "severity": "HIGH",
                "confidence": 0.8,
                "threat_score": 90,
                "sentiment": "Negative",
                "related_iocs": ["CVE-2026-9999"],
                "raw_data": {"cve_id": "CVE-2026-9999"},
            }
        ]

    monkeypatch.setitem(COLLECTORS["nvd"], "fn", _nvd_stub)

    headers = await _setup(client, db_session)
    await _create_rule(
        client,
        headers["admin"],
        name="nvd-critical",
        trigger="source=NVD-CVE",
        severity="HIGH",
    )

    run = await client.post("/api/v1/intel/collectors/nvd/run", headers=headers["admin"])
    assert run.status_code == 200
    assert run.json()["items_added"] == 1

    alerts = await client.get("/api/v1/alerts", headers=headers["officer"])
    assert len(alerts.json()) == 1
    alert = alerts.json()[0]
    assert alert["rule_name"] == "nvd-critical"
    assert alert["severity"] == "HIGH"
    assert alert["source_type"] == "intel_event"

    second_run = await client.post("/api/v1/intel/collectors/nvd/run", headers=headers["admin"])
    assert second_run.json()["items_added"] == 0
    alerts_after = await client.get("/api/v1/alerts", headers=headers["officer"])
    assert len(alerts_after.json()) == 1


@pytest.mark.asyncio
async def test_rule_upsert_by_name(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    first = await _create_rule(client, headers["admin"], name="named-rule", trigger="severity>=HIGH")
    second = await _create_rule(client, headers["admin"], name="named-rule", trigger="severity>=CRITICAL")

    assert second["id"] == first["id"]
    assert second["trigger"] == "severity>=CRITICAL"

    rules = await client.get("/api/v1/alerts/rules", headers=headers["officer"])
    matching = [r for r in rules.json() if r["name"] == "named-rule"]
    assert len(matching) == 1


@pytest.mark.asyncio
async def test_dismiss_alert(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    await _create_rule(client, headers["admin"])
    created = await _evaluate(client, headers["admin"])
    alert_id = created[0]["id"]

    # Dismiss the alert
    dismissed = await client.post(
        f"/api/v1/alerts/{alert_id}/dismiss",
        json={"reason": "False positive"},
        headers=headers["officer"],
    )
    assert dismissed.status_code == 200
    assert dismissed.json()["status"] == "DISMISSED"

    # Verify it appears in dismissed filter
    filtered = await client.get("/api/v1/alerts?status=DISMISSED", headers=headers["officer"])
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["id"] == alert_id

    # Dismissed alert cannot be acknowledged
    ack = await client.post(f"/api/v1/alerts/{alert_id}/acknowledge", headers=headers["officer"])
    assert ack.status_code == 400  # Invalid transition


@pytest.mark.asyncio
async def test_assign_alert(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    await _create_rule(client, headers["admin"])
    created = await _evaluate(client, headers["admin"])
    alert_id = created[0]["id"]

    # Get officer user ID
    me = await client.get("/api/v1/auth/me", headers=headers["officer"])
    officer_id = me.json()["id"]

    # Assign alert to officer
    assigned = await client.post(
        f"/api/v1/alerts/{alert_id}/assign",
        json={"user_id": officer_id},
        headers=headers["officer"],
    )
    assert assigned.status_code == 200
    assert assigned.json()["assigned_to"] == officer_id

    # Verify assignment appears in list
    alerts = await client.get("/api/v1/alerts", headers=headers["officer"])
    assert alerts.json()[0]["assigned_to"] == officer_id


@pytest.mark.asyncio
async def test_alert_stats(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    await _create_rule(client, headers["admin"])
    await _evaluate(client, headers["admin"])

    stats = await client.get("/api/v1/alerts/stats/summary", headers=headers["officer"])
    assert stats.status_code == 200
    data = stats.json()
    assert data["total"] >= 1
    assert "by_status" in data
    assert "by_severity" in data
    assert "NEW" in data["by_status"]
    assert "CRITICAL" in data["by_severity"]


@pytest.mark.asyncio
async def test_invalid_alert_id(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    fake_id = "00000000-0000-0000-0000-000000000000"

    for endpoint in ["acknowledge", "resolve", "dismiss", "assign"]:
        if endpoint == "dismiss":
            resp = await client.post(f"/api/v1/alerts/{fake_id}/{endpoint}", json={"reason": "test"}, headers=headers["officer"])
        elif endpoint == "assign":
            resp = await client.post(f"/api/v1/alerts/{fake_id}/{endpoint}", json={"user_id": fake_id}, headers=headers["officer"])
        else:
            resp = await client.post(f"/api/v1/alerts/{fake_id}/{endpoint}", headers=headers["officer"])
        assert resp.status_code == 404


@pytest.mark.asyncio
async def test_alert_list_pagination(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    await _create_rule(client, headers["admin"])

    # Create multiple alerts
    for i in range(5):
        await _evaluate(client, headers["admin"], value=f"test{i}.example.com")

    # Test pagination
    page1 = await client.get("/api/v1/alerts?limit=2&offset=0", headers=headers["officer"])
    assert page1.status_code == 200
    assert len(page1.json()) == 2

    page2 = await client.get("/api/v1/alerts?limit=2&offset=2", headers=headers["officer"])
    assert page2.status_code == 200
    assert len(page2.json()) == 2

    # No overlap
    page1_ids = {a["id"] for a in page1.json()}
    page2_ids = {a["id"] for a in page2.json()}
    assert page1_ids.isdisjoint(page2_ids)


@pytest.mark.asyncio
async def test_alert_list_filters(client: AsyncClient, db_session):
    headers = await _setup(client, db_session)
    await _create_rule(client, headers["admin"])
    await _evaluate(client, headers["admin"], severity="HIGH")
    await _evaluate(client, headers["admin"], severity="CRITICAL")

    # Filter by severity
    critical = await client.get("/api/v1/alerts?severity=CRITICAL", headers=headers["officer"])
    assert critical.status_code == 200
    assert all(a["severity"] == "CRITICAL" for a in critical.json())

    # Filter by status
    new_alerts = await client.get("/api/v1/alerts?status=NEW", headers=headers["officer"])
    assert new_alerts.status_code == 200
    assert all(a["status"] == "NEW" for a in new_alerts.json())