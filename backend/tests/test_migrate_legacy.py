"""Tests for the legacy SQLite → PostgreSQL migration tool.

Tests the extractors in dry-run mode against temporary SQLite databases.
No PostgreSQL connection required.
"""
from __future__ import annotations

import json
import sqlite3
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

from backend.scripts.migrate_legacy import (
    IDMap,
    AuditExtractor,
    CaseStatusHistoryExtractor,
    ComplaintsExtractor,
    EvidenceCustodyExtractor,
    IntelEventsExtractor,
    LoginHistoryExtractor,
    UsersExtractor,
    sha256_json,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _ts(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _make_tmp_sqlite(tables: dict[str, str]) -> Path:
    """Create a temp SQLite DB with given table definitions and return path."""
    p = Path(tempfile.mktemp(suffix=".db"))
    conn = sqlite3.connect(str(p))
    for ddl in tables.values():
        conn.execute(ddl)
    conn.commit()
    conn.close()
    return p


def _patch_db_path(monkeypatch, db_name: str, path: Path):
    """Point a legacy DB key to a temp file."""
    from backend.scripts import migrate_legacy as ml
    monkeypatch.setattr(ml, "LEGACY_DBS", {**ml.LEGACY_DBS, db_name: path})


# ---------------------------------------------------------------------------
# IDMap tests
# ---------------------------------------------------------------------------

class TestIDMap:
    def test_get_creates_uuid(self, tmp_path):
        m = IDMap("test", tmp_path)
        u = m.get(1)
        assert isinstance(u, str)
        uuid.UUID(u)  # valid UUID
        assert m.get(1) == u  # deterministic

    def test_reverse_lookup(self, tmp_path):
        m = IDMap("test", tmp_path)
        u = m.get(42)
        assert m.reverse(u) == 42

    def test_save_reload(self, tmp_path):
        m = IDMap("test", tmp_path)
        m.get(1)
        m.get(2)
        m.save()
        m2 = IDMap("test", tmp_path)
        assert m2.get(1) == m.get(1)
        assert m2.get(2) == m.get(2)


# ---------------------------------------------------------------------------
# sha256_json tests
# ---------------------------------------------------------------------------

class TestChecksum:
    def test_deterministic(self):
        d = {"a": 1, "b": "hello"}
        assert sha256_json(d) == sha256_json(d)

    def test_different_data(self):
        assert sha256_json({"a": 1}) != sha256_json({"a": 2})


# ---------------------------------------------------------------------------
# UsersExtractor tests
# ---------------------------------------------------------------------------

class TestUsersExtractor:
    def test_extract(self, monkeypatch, tmp_path):
        db = _make_tmp_sqlite({
            "users": """CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                password TEXT,
                role TEXT,
                full_name TEXT,
                email TEXT,
                mobile TEXT
            )"""
        })
        _patch_db_path(monkeypatch, "users", db)
        conn = sqlite3.connect(str(db))
        conn.execute("INSERT INTO users VALUES (1, 'admin', 'hash123', 'admin', 'Admin User', 'a@b.com', '999')")
        conn.execute("INSERT INTO users VALUES (2, 'officer1', 'hash456', 'officer', 'Officer One', 'o@c.com', '888')")
        conn.commit()
        conn.close()

        idmap = IDMap("users", tmp_path)
        result = UsersExtractor().extract(idmap)

        assert result is not None
        assert result.target_count == 2
        usernames = {r["username"] for r in result.rows}
        assert usernames == {"admin", "officer1"}
        # All IDs are valid UUIDs
        for r in result.rows:
            uuid.UUID(r["id"])
        assert len(result.checksum) == 64  # SHA-256

    def test_empty_source(self, monkeypatch):
        db = _make_tmp_sqlite({
            "users": """CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE, password TEXT, role TEXT,
                full_name TEXT, email TEXT, mobile TEXT
            )"""
        })
        _patch_db_path(monkeypatch, "users", db)
        result = UsersExtractor().extract()
        assert result is None


# ---------------------------------------------------------------------------
# ComplaintsExtractor tests
# ---------------------------------------------------------------------------

class TestComplaintsExtractor:
    def test_extract_with_status(self, monkeypatch):
        db = _make_tmp_sqlite({
            "complaints": """CREATE TABLE complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT, email TEXT, phone TEXT, state TEXT,
                category TEXT, description TEXT, evidence_file TEXT,
                risk_score INTEGER, created_at TIMESTAMP,
                status TEXT, officer_name TEXT, priority TEXT,
                investigation_notes TEXT, victim_username TEXT,
                assigned_username TEXT
            )"""
        })
        _patch_db_path(monkeypatch, "complaints", db)
        conn = sqlite3.connect(str(db))
        conn.execute("""INSERT INTO complaints VALUES
            (1, 'John', 'j@e.com', '555', 'CA', 'Phishing',
             'Lost money', 'proof.pdf', 85, '2026-01-15 10:00:00',
             'In Progress', 'Officer Smith', 'High',
             'Investigating', 'john123', 'smith')""")
        conn.commit()
        conn.close()

        result = ComplaintsExtractor().extract()
        assert result is not None
        assert result.target_count == 1
        assert result.rows[0]["category"] == "Phishing"
        assert result.rows[0]["status"] == "in progress"
        assert result.rows[0]["victim_name"] == "John"
        assert result.rows[0]["risk_score"] == 85


# ---------------------------------------------------------------------------
# AuditExtractor tests (block chain)
# ---------------------------------------------------------------------------

class TestAuditExtractor:
    def test_chain_integrity(self, monkeypatch):
        db = _make_tmp_sqlite({
            "audit_logs": """CREATE TABLE audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT, username TEXT, action TEXT, details TEXT
            )"""
        })
        _patch_db_path(monkeypatch, "audit", db)
        conn = sqlite3.connect(str(db))
        for i in range(5):
            conn.execute(
                "INSERT INTO audit_logs VALUES (?, ?, ?, ?, ?)",
                (i + 1, f"2026-01-0{i+1} 12:00:00", "admin", f"action_{i}", f"details_{i}"),
            )
        conn.commit()
        conn.close()

        result = AuditExtractor().extract()
        assert result is not None
        assert result.target_count == 5

        # Verify chain: each prev_block_hash matches previous block_hash
        for i, row in enumerate(result.rows):
            if i == 0:
                assert row["prev_block_hash"] == "0" * 64
            else:
                assert row["prev_block_hash"] == result.rows[i - 1]["block_hash"]
            assert len(row["block_hash"]) == 64
            assert row["block_index"] == i

    def test_empty_source(self, monkeypatch):
        db = _make_tmp_sqlite({
            "audit_logs": """CREATE TABLE audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT, username TEXT, action TEXT, details TEXT
            )"""
        })
        _patch_db_path(monkeypatch, "audit", db)
        result = AuditExtractor().extract()
        assert result is None


# ---------------------------------------------------------------------------
# IntelEventsExtractor dedup tests
# ---------------------------------------------------------------------------

class TestIntelExtractor:
    def test_dedup(self, monkeypatch):
        db = _make_tmp_sqlite({
            "intelligence_data": """CREATE TABLE intelligence_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT, title TEXT, link TEXT,
                sentiment TEXT, threat_score INTEGER, collected_at TEXT
            )"""
        })
        _patch_db_path(monkeypatch, "cybercrime", db)
        conn = sqlite3.connect(str(db))
        # Two identical rows + one unique
        conn.execute("INSERT INTO intelligence_data VALUES (1, 'rss', 'Title', 'http://a.com', 'negative', 80, '2026-01-01')")
        conn.execute("INSERT INTO intelligence_data VALUES (2, 'rss', 'Title', 'http://a.com', 'negative', 80, '2026-01-01')")
        conn.execute("INSERT INTO intelligence_data VALUES (3, 'cve', 'CVE-1234', 'http://b.com', 'neutral', 50, '2026-01-02')")
        conn.commit()
        conn.close()

        result = IntelEventsExtractor().extract()
        assert result is not None
        assert result.target_count == 2  # duplicate removed
        sources = {r["source"] for r in result.rows}
        assert sources == {"rss", "cve"}


# ---------------------------------------------------------------------------
# CaseStatusHistoryExtractor merge tests
# ---------------------------------------------------------------------------

class TestCaseStatusExtractor:
    def test_merges_two_sources(self, monkeypatch):
        db = _make_tmp_sqlite({
            "case_timeline": """CREATE TABLE case_timeline (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                complaint_id INTEGER, action TEXT, created_at TIMESTAMP
            )""",
            "timeline": """CREATE TABLE timeline (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                complaint_id INTEGER, action TEXT, username TEXT, timestamp TEXT
            )""",
        })
        conn = sqlite3.connect(str(db))
        conn.execute("INSERT INTO case_timeline VALUES (1, 5, 'Created', '2026-01-15 10:00:00')")
        conn.execute("INSERT INTO timeline VALUES (1, 10, 'Filed', 'admin', '2026-02-01 09:00:00')")
        conn.commit()
        conn.close()

        from backend.scripts import migrate_legacy as ml
        patched = {**ml.LEGACY_DBS, "complaints": db, "timeline": db}
        monkeypatch.setattr(ml, "LEGACY_DBS", patched)

        result = CaseStatusHistoryExtractor().extract()
        assert result is not None
        assert result.target_count == 2  # 1 from case_timeline + 1 from timeline


# ---------------------------------------------------------------------------
# EvidenceCustodyExtractor tests
# ---------------------------------------------------------------------------

class TestEvidenceCustodyExtractor:
    def test_extract_custody(self, monkeypatch):
        db = _make_tmp_sqlite({
            "custody": """CREATE TABLE custody (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                complaint_id INTEGER, evidence_file TEXT,
                sha256_hash TEXT, collected_by TEXT,
                verified_by TEXT, timestamp DATETIME
            )"""
        })
        _patch_db_path(monkeypatch, "chain_of_custody", db)
        conn = sqlite3.connect(str(db))
        conn.execute("""INSERT INTO custody VALUES
            (1, 5, 'evidence.pdf', 'abc123hash', 'officer1', 'supervisor1', '2026-01-20 14:00:00')""")
        conn.commit()
        conn.close()

        result = EvidenceCustodyExtractor().extract()
        assert result is not None
        assert result.target_count == 1
        assert result.rows[0]["evidence_file"] == "evidence.pdf"
        assert result.rows[0]["sha256_hash"] == "abc123hash"


# ---------------------------------------------------------------------------
# Missing DB graceful handling
# ---------------------------------------------------------------------------

class TestMissingDB:
    def test_extractor_returns_none_for_missing_db(self, monkeypatch):
        _patch_db_path(monkeypatch, "users", Path("/nonexistent/users.db"))
        result = UsersExtractor().extract()
        assert result is None

    def test_extractor_returns_none_for_missing_table(self, monkeypatch):
        db = _make_tmp_sqlite({
            "other_table": "CREATE TABLE other_table (id INTEGER)"
        })
        _patch_db_path(monkeypatch, "users", db)
        result = UsersExtractor().extract()
        assert result is None
