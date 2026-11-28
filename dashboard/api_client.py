"""Dashboard API client — HTTP bridge to the FastAPI backend.

Used by dashboard pages that have been migrated to API-first.
Pages still using direct SQLite calls are unaffected.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Optional

import requests

logger = logging.getLogger(__name__)

_DEFAULT_TIMEOUT = 30  # seconds


class APIError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"API {status_code}: {detail}")


class CyberIntelXClient:
    """Synchronous HTTP client for the CyberIntelX FastAPI backend.

    Stores token in Streamlit session_state. Handles 401 by clearing state
    so the login page re-renders.
    """

    def __init__(self, base_url: str, access_token: Optional[str] = None):
        self.base_url = base_url.rstrip("/")
        self.access_token = access_token
        self.session = requests.Session()
        self.session.headers["Content-Agent"] = "Dashboard/1.0"
        if access_token:
            self.session.headers["Authorization"] = f"Bearer {access_token}"

    # ------------------------------------------------------------------
    # Auth
    # ------------------------------------------------------------------
    def login(self, email: str, password: str) -> dict:
        """Authenticate and return {access_token, refresh_token, user}."""
        resp = self.session.post(
            f"{self.base_url}/auth/login",
            json={"email": email, "password": password},
            timeout=_DEFAULT_TIMEOUT,
        )
        if resp.status_code == 401:
            data = resp.json()
            raise APIError(401, data.get("detail", "Invalid credentials"))
        if resp.status_code == 429:
            raise APIError(429, "Rate limited — try again later")
        resp.raise_for_status()
        data = resp.json()
        self.access_token = data.get("access_token") or data.get("token")
        if self.access_token:
            self.session.headers["Authorization"] = f"Bearer {self.access_token}"
        return data

    def refresh_token(self, refresh_token: str) -> dict:
        resp = self.session.post(
            f"{self.base_url}/auth/refresh",
            json={"refresh_token": refresh_token},
            timeout=_DEFAULT_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        self.access_token = data.get("access_token")
        if self.access_token:
            self.session.headers["Authorization"] = f"Bearer {self.access_token}"
        return data

    def get_me(self) -> dict:
        return self._get("/auth/me")

    def logout(self, refresh_token: str) -> None:
        try:
            self._post("/auth/logout", json={"refresh_token": refresh_token})
        except APIError:
            pass

    # ------------------------------------------------------------------
    # Cases
    # ------------------------------------------------------------------
    def list_cases(self, **params) -> list[dict]:
        return self._get("/cases/", params=params)

    def get_case(self, case_id: str) -> dict:
        return self._get(f"/cases/{case_id}")

    def create_case(self, payload: dict) -> dict:
        return self._post("/cases/", json=payload)

    def assign_case(self, case_id: str, payload: dict) -> dict:
        return self._post(f"/cases/{case_id}/assign", json=payload)

    def case_timeline(self, case_id: str) -> list[dict]:
        return self._get(f"/cases/{case_id}/timeline")

    def list_officers(self) -> list[dict]:
        return self._get("/cases/officers")

    # ------------------------------------------------------------------
    # Complaints (internal — officer/admin)
    # ------------------------------------------------------------------
    def list_complaints(self, **params) -> list[dict]:
        return self._get("/complaints/", params=params)

    def get_complaint(self, complaint_id: str) -> dict:
        return self._get(f"/complaints/{complaint_id}")

    def update_complaint_status(self, complaint_id: str, payload: dict) -> dict:
        return self._put(f"/complaints/{complaint_id}/status", json=payload)

    def assign_complaint(self, complaint_id: str, payload: dict) -> dict:
        return self._put(f"/complaints/{complaint_id}/assign", json=payload)

    def update_complaint_notes(self, complaint_id: str, payload: dict) -> dict:
        return self._put(f"/complaints/{complaint_id}/notes", json=payload)

    def complaint_timeline(self, complaint_id: str) -> list[dict]:
        return self._get(f"/complaints/{complaint_id}/timeline")

    def add_complaint_update(self, complaint_id: str, payload: dict) -> dict:
        return self._post(f"/complaints/{complaint_id}/updates", json=payload)

    def complaint_summary(self) -> dict:
        return self._get("/complaints/summary")

    def complaint_evidence(self, complaint_id: str) -> list[dict]:
        return self._get(f"/complaints/{complaint_id}/evidence")

    def download_complaint_evidence(self, complaint_id: str, file_index: int) -> bytes:
        """Download raw evidence bytes from the backend."""
        url = f"{self.base_url}/complaints/{complaint_id}/evidence/{file_index}/download"
        try:
            resp = self.session.get(url, timeout=_DEFAULT_TIMEOUT, stream=True)
        except requests.RequestException as exc:
            raise APIError(0, f"Connection failed: {exc}") from exc
        if resp.status_code == 401:
            raise APIError(401, "Session expired")
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            raise APIError(resp.status_code, detail)
        return resp.content

    # ------------------------------------------------------------------
    # Threat monitoring
    # ------------------------------------------------------------------
    def list_threat_feed(self, **params) -> list[dict]:
        return self._get("/threat-monitoring/feed", params=params)

    def threat_feed_summary(self) -> dict:
        return self._get("/threat-monitoring/feed/summary")

    # ------------------------------------------------------------------
    # Complaints (public)
    # ------------------------------------------------------------------
    def track_complaint(self, ref: str) -> dict:
        return self._get(f"/public/complaints/{ref}")

    # ------------------------------------------------------------------
    # Evidence
    # ------------------------------------------------------------------
    def list_evidence(self, case_id: str) -> list[dict]:
        return self._get("/evidence/", params={"case_id": case_id})

    def get_evidence(self, evidence_id: str) -> dict:
        return self._get(f"/evidence/{evidence_id}")

    def download_evidence(self, evidence_id: str) -> bytes:
        """Download raw evidence file from the backend."""
        url = f"{self.base_url}/evidence/{evidence_id}/download"
        try:
            resp = self.session.get(url, timeout=_DEFAULT_TIMEOUT, stream=True)
        except requests.RequestException as exc:
            raise APIError(0, f"Connection failed: {exc}") from exc
        if resp.status_code == 401:
            raise APIError(401, "Session expired")
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            raise APIError(resp.status_code, detail)
        return resp.content

    def analyze_evidence(self, evidence_id: str) -> dict:
        return self._post(f"/evidence/{evidence_id}/analyze")

    # Chain of Custody
    def get_custody_history(self, evidence_id: str) -> list[dict]:
        return self._get(f"/evidence/{evidence_id}/custody")

    def get_access_history(self, evidence_id: str) -> list[dict]:
        return self._get(f"/evidence/{evidence_id}/access")

    def transfer_evidence(self, evidence_id: str, to_user_id: str, reason: str | None = None) -> dict:
        payload = {"to_user_id": to_user_id}
        if reason:
            payload["reason"] = reason
        return self._post(f"/evidence/{evidence_id}/transfer", json=payload)

    def confirm_transfer(self, evidence_id: str, custody_id: str) -> dict:
        return self._post(f"/evidence/{evidence_id}/transfer/confirm", json={"custody_id": custody_id})

    def seal_evidence(self, evidence_id: str, reason: str | None = None) -> dict:
        payload = {}
        if reason:
            payload["reason"] = reason
        return self._post(f"/evidence/{evidence_id}/seal", json=payload)

    # ------------------------------------------------------------------
    # IOCs
    # ------------------------------------------------------------------
    def list_iocs(self, **params) -> list[dict]:
        return self._get("/iocs/", params=params)

    def search_iocs(self, q: str) -> list[dict]:
        return self._get("/iocs/search", params={"q": q})

    # ------------------------------------------------------------------
    # Intel
    # ------------------------------------------------------------------
    def list_intel_events(self, **params) -> list[dict]:
        return self._get("/intel/events", params=params)

    # ------------------------------------------------------------------
    # Alerts
    # ------------------------------------------------------------------
    def list_alerts(self, **params) -> list[dict]:
        return self._get("/alerts/", params=params)

    def get_alert(self, alert_id: str) -> dict:
        return self._get(f"/alerts/{alert_id}")

    def acknowledge_alert(self, alert_id: str) -> dict:
        return self._post(f"/alerts/{alert_id}/acknowledge")

    def resolve_alert(self, alert_id: str) -> dict:
        return self._post(f"/alerts/{alert_id}/resolve")

    def dismiss_alert(self, alert_id: str, reason: str | None = None) -> dict:
        payload = {}
        if reason:
            payload["reason"] = reason
        return self._post(f"/alerts/{alert_id}/dismiss", json=payload)

    def assign_alert(self, alert_id: str, user_id: str) -> dict:
        return self._post(f"/alerts/{alert_id}/assign", json={"user_id": user_id})

    def alert_stats(self) -> dict:
        return self._get("/alerts/stats/summary")

    def list_alert_rules(self) -> list[dict]:
        return self._get("/alerts/rules")

    # ------------------------------------------------------------------
    # Analytics
    # ------------------------------------------------------------------
    def complaints_kpis(self, days: int = 30) -> dict:
        return self._get("/analytics/complaints", params={"days": days})

    def cases_kpis(self, days: int = 30) -> dict:
        return self._get("/analytics/cases", params={"days": days})

    def ioc_kpis(self, days: int = 30) -> dict:
        return self._get("/analytics/iocs", params={"days": days})

    def officer_kpis(self, days: int = 90) -> dict:
        return self._get("/analytics/officers", params={"days": days})

    # ------------------------------------------------------------------
    # Audit
    # ------------------------------------------------------------------
    def list_audit_logs(self, **params) -> list[dict]:
        return self._get("/audit/", params=params)

    def verify_audit_chain(self) -> dict:
        return self._get("/audit/verify")

    # ------------------------------------------------------------------
    # Reports
    # ------------------------------------------------------------------
    def list_reports(self) -> list[dict]:
        return self._get("/reports/")

    # ------------------------------------------------------------------
    # Admin
    # ------------------------------------------------------------------
    def list_users(self, **params) -> list[dict]:
        return self._get("/admin/users", params=params)

    def create_user(self, payload: dict) -> dict:
        return self._post("/admin/users", json=payload)

    def update_user(self, user_id: str, payload: dict) -> dict:
        return self._put(f"/admin/users/{user_id}", json=payload)

    def reset_user_password(self, user_id: str, payload: dict) -> dict:
        return self._post(f"/admin/users/{user_id}/reset-password", json=payload)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _get(self, path: str, params: dict | None = None) -> Any:
        return self._request("GET", path, params=params)

    def _post(self, path: str, **kwargs) -> Any:
        return self._request("POST", path, **kwargs)

    def _put(self, path: str, **kwargs) -> Any:
        return self._request("PUT", path, **kwargs)

    def _delete(self, path: str, **kwargs) -> Any:
        return self._request("DELETE", path, **kwargs)

    def _request(self, method: str, path: str, **kwargs) -> Any:
        url = f"{self.base_url}{path}"
        kwargs.setdefault("timeout", _DEFAULT_TIMEOUT)
        try:
            resp = self.session.request(method, url, **kwargs)
        except requests.RequestException as exc:
            raise APIError(0, f"Connection failed: {exc}") from exc

        if resp.status_code == 401:
            self.access_token = None
            self.session.headers.pop("Authorization", None)
            raise APIError(401, "Session expired — please log in again")

        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            raise APIError(resp.status_code, detail)

        if resp.status_code == 204:
            return None
        return resp.json()


# ---------------------------------------------------------------------------
# Session-state integration helpers
# ---------------------------------------------------------------------------

def get_client() -> CyberIntelXClient:
    """Get or create the API client from Streamlit session state."""
    import streamlit as st

    client: CyberIntelXClient | None = st.session_state.get("api_client")
    if client and client.access_token:
        return client

    base_url = st.session_state.get("api_base_url", "http://localhost:8000/api/v1")
    token = st.session_state.get("jwt_token")
    client = CyberIntelXClient(base_url, access_token=token)
    st.session_state["api_client"] = client
    return client


def api_login(email: str, password: str) -> dict:
    """Authenticate via API and store tokens in session state."""
    import streamlit as st

    client = CyberIntelXClient(
        st.session_state.get("api_base_url", "http://localhost:8000/api/v1")
    )
    data = client.login(email, password)
    st.session_state["jwt_token"] = client.access_token
    st.session_state["refresh_token"] = data.get("refresh_token")
    st.session_state["api_client"] = client
    return data


def api_mfa_verify(mfa_token: str, code: str) -> dict:
    """Complete an MFA challenge and return {tokens, user}."""
    import streamlit as st

    client = CyberIntelXClient(
        st.session_state.get("api_base_url", "http://localhost:8000/api/v1")
    )
    tokens = client._post("/auth/mfa/verify", json={"mfa_token": mfa_token, "code": code})
    client.access_token = tokens.get("access_token")
    if client.access_token:
        client.session.headers["Authorization"] = f"Bearer {client.access_token}"
    st.session_state["jwt_token"] = client.access_token
    st.session_state["refresh_token"] = tokens.get("refresh_token")
    st.session_state["api_client"] = client
    return {"tokens": tokens, "user": client.get_me()}


def is_api_available() -> bool:
    """Quick health check to determine if the backend is reachable."""
    import streamlit as st

    base_url = st.session_state.get("api_base_url", "http://localhost:8000/api/v1")
    health_url = base_url.replace("/api/v1", "/health")
    try:
        resp = requests.get(health_url, timeout=3)
        return resp.status_code == 200
    except Exception:
        return False
