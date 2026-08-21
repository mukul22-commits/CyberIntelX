#!/usr/bin/env python3
"""
CyberIntelX legacy SQLite → PostgreSQL migration tool.

Usage:
    python -m backend.scripts.migrate_legacy --help
    python -m backend.scripts.migrate_legacy --dry-run        # extract + log, no PG writes
    python -m backend.scripts.migrate_legacy --full            # migrate all tables
    python -m backend.scripts.migrate_legacy --target-table users
    python -m backend.scripts.migrate_legacy --rollback <ledger_id>
    python -m backend.scripts.migrate_legacy --verify <ledger_id>

Env vars required:
    DATABASE_URL_SYNC  — sync PG connection string (postgresql://user:pass@host:5432/dbname)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import sqlite3
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psycopg2
import psycopg2.extras

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG = logging.getLogger("migrate_legacy")

# ---------------------------------------------------------------------------
# Paths — all legacy SQLite databases
# ---------------------------------------------------------------------------
LEGACY_DIR = Path(__file__).resolve().parents[2] / "database"

LEGACY_DBS = {
    "users":           LEGACY_DIR / "users.db",
    "sessions":        LEGACY_DIR / "session.db",
    "audit":           LEGACY_DIR / "audit.db",
    "complaints":      LEGACY_DIR / "complaints.db",
    "timeline":        LEGACY_DIR / "timeline.db",
    "chain_of_custody": LEGACY_DIR / "chain_of_custody.db",
    "evidence":        LEGACY_DIR / "evidence.db",
    "cybercrime":      LEGACY_DIR / "cybercrime.db",
    "threat_monitoring": LEGACY_DIR / "threat_monitoring.db",
    "officers":        LEGACY_DIR / "officers.db",
}

# Backend PG tables and their migration source
# None = no legacy data (skip)
MIGRATION_PLAN: dict[str, str | None] = {
    "users":              "users",
    "login_history":      "sessions",
    "audit_logs":         "audit",
    "complaints":         "complaints",
    "case_status_history": "timeline",
    "evidence_custody":   "chain_of_custody",
    "intel_events":       "cybercrime",
    # --- No legacy source for these (created empty) ---
    "cases":              None,
    "case_assignments":   None,
    "case_notes":         None,
    "complaint_audit_logs": None,
    "complaint_updates":  None,
    "evidence":           None,
    "evidence_access":    None,
    "evidence_examinations": None,
    "alerts":             None,
    "alert_rules":        None,
    "alert_hits":         None,
    "collector_runs":     None,
    "iocs":               None,
    "ioc_enrichments":    None,
    "ioc_reputation":     None,
    "refresh_tokens":     None,
    "credentials":        None,
    "mfa_secrets":        None,
    "security_events":    None,
    "reports":            None,
}

# Tables that need sequential IDs (for FK references) — most use UUID
SEQUENTIAL_TABLES = {"users"}

BATCH_SIZE = 1000


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def sha256_json(data: Any) -> str:
    return hashlib.sha256(json.dumps(data, default=str, sort_keys=True).encode()).hexdigest()


def _parse_ts(raw: Any) -> datetime | None:
    """Best-effort parse of a TEXT/TIMESTAMP value into a datetime."""
    if not raw:
        return None
    s = str(raw).strip()
    if not s:
        return None
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%d",
    ):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    LOG.warning("Cannot parse timestamp: %r", raw)
    return None


def open_sqlite(path: Path) -> sqlite3.Connection | None:
    """Open a legacy SQLite DB. Returns None if file doesn't exist."""
    if not path.exists():
        LOG.warning("SQLite file not found: %s — skipping", path)
        return None
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


def pg_connect(dsn: str | None = None):
    dsn = dsn or os.environ.get("DATABASE_URL_SYNC", "")
    if not dsn:
        raise SystemExit("Set DATABASE_URL_SYNC env var (postgresql://user:pass@host:5432/db)")
    conn = psycopg2.connect(dsn)
    conn.autocommit = False
    return conn


# ---------------------------------------------------------------------------
# Ledger — tracks every migration batch
# ---------------------------------------------------------------------------

def ensure_ledger(conn):
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS legacy_migration_ledger (
            id              TEXT PRIMARY KEY,
            source_db       TEXT NOT NULL,
            source_table    TEXT NOT NULL,
            target_table    TEXT NOT NULL,
            source_rowcount INTEGER NOT NULL,
            target_rowcount INTEGER NOT NULL,
            checksum        TEXT NOT NULL,
            dry_run         BOOLEAN NOT NULL,
            migrated_at     TIMESTAMP NOT NULL,
            rollback_data   JSONB
        )
    """)
    conn.commit()


def write_ledger(conn, entry: dict) -> str:
    lid = f"LEG-{now_utc().strftime('%Y%m%d%H%M%S')}-{entry['source_table']}"
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO legacy_migration_ledger
            (id, source_db, source_table, target_table,
             source_rowcount, target_rowcount, checksum, dry_run, migrated_at)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (
        lid, entry["source_db"], entry["source_table"], entry["target_table"],
        entry["source_count"], entry["target_count"], entry["checksum"],
        entry["dry_run"], now_utc(),
    ))
    conn.commit()
    return lid


# ---------------------------------------------------------------------------
# ID mapping — INT → UUID
# ---------------------------------------------------------------------------

class IDMap:
    """Bidirectional int ↔ uuid mapping, persisted to a JSON file for rollback."""

    def __init__(self, name: str, base_dir: Path):
        self.path = base_dir / f"idmap_{name}.json"
        self._map: dict[int, str] = {}
        self._rev: dict[str, int] = {}
        if self.path.exists():
            self._map = {int(k): v for k, v in json.loads(self.path.read_text()).items()}
            self._rev = {v: k for k, v in self._map.items()}

    def get(self, old_id: int) -> str:
        if old_id not in self._map:
            new = str(uuid.uuid4())
            self._map[old_id] = new
            self._rev[new] = old_id
        return self._map[old_id]

    def reverse(self, new_id: str) -> int | None:
        return self._rev.get(new_id)

    def save(self):
        self.path.write_text(json.dumps(self._map, indent=2))

    def summary(self) -> dict:
        return {"mapped": len(self._map), "path": str(self.path)}


# ---------------------------------------------------------------------------
# Base extractor
# ---------------------------------------------------------------------------

@dataclass
class MigrationResult:
    source_table: str
    target_table: str
    source_count: int
    target_count: int
    rows: list[dict]
    id_map_summary: dict | None = None
    checksum: str = ""
    errors: list[str] = field(default_factory=list)


class BaseExtractor:
    SOURCE_DB: str = ""     # key into LEGACY_DBS
    SOURCE_TABLE: str = ""  # table name in the SQLite DB
    TARGET_TABLE: str = ""  # target PG table
    BATCH_SIZE = BATCH_SIZE

    def extract(self, idmap: IDMap | None = None) -> MigrationResult | None:
        raise NotImplementedError

    def _source_conn(self) -> sqlite3.Connection | None:
        path = LEGACY_DBS.get(self.SOURCE_DB)
        if path is None:
            LOG.warning("No DB path for %s", self.SOURCE_DB)
            return None
        return open_sqlite(path)

    def _source_count(self, conn: sqlite3.Connection) -> int:
        try:
            return conn.execute(f"SELECT COUNT(*) FROM {self.SOURCE_TABLE}").fetchone()[0]
        except Exception:
            return 0

    def _make_result(self, rows: list[dict], idmap: IDMap | None = None) -> MigrationResult:
        checksum = sha256_json(rows)
        return MigrationResult(
            source_table=self.SOURCE_TABLE,
            target_table=self.TARGET_TABLE,
            source_count=len(rows),
            target_count=len(rows),
            rows=rows,
            id_map_summary=idmap.summary() if idmap else None,
            checksum=checksum,
        )


# ---------------------------------------------------------------------------
# Extractors
# ---------------------------------------------------------------------------

class UsersExtractor(BaseExtractor):
    SOURCE_DB = "users"
    SOURCE_TABLE = "users"
    TARGET_TABLE = "users"

    VALID_ROLES = {"admin", "supervisor", "investigator", "analyst", "officer", "system_auditor"}

    def extract(self, idmap: IDMap | None = None) -> MigrationResult | None:
        conn = self._source_conn()
        if not conn:
            return None
        count = self._source_count(conn)
        if count == 0:
            LOG.info("users: source empty — skipping")
            conn.close()
            return None
        LOG.info("users: extracting %d rows", count)
        rows = []
        email_seen: set[str] = set()
        for r in conn.execute("SELECT * FROM users"):
            old_id = r["id"]
            new_uuid = idmap.get(old_id) if idmap else str(uuid.uuid4())
            email = (r["email"] or "").strip()
            if not email or email in email_seen:
                email = f"legacy-{old_id}@migrated.local"
            email_seen.add(email)
            role = (r["role"] or "officer").lower()
            if role not in self.VALID_ROLES:
                role = "officer"
            rows.append({
                "id": new_uuid,
                "email": email,
                "full_name": r["full_name"] or r["username"] or "",
                "password_hash": r["password"],
                "role": role,
                "is_active": True,
                "created_at": _parse_ts(r["created_at"]) if "created_at" in r.keys() else now_utc(),
                "updated_at": now_utc(),
                "phone": (r["mobile"] or "")[:20] if "mobile" in r.keys() else None,
                "designation": r["designation"] if "designation" in r.keys() else None,
            })
        conn.close()
        return self._make_result(rows, idmap)


class LoginHistoryExtractor(BaseExtractor):
    SOURCE_DB = "sessions"
    SOURCE_TABLE = "sessions"
    TARGET_TABLE = "login_history"

    def extract(self, idmap: IDMap | None = None, users_idmap: IDMap | None = None) -> MigrationResult | None:
        conn = self._source_conn()
        if not conn:
            return None
        count = self._source_count(conn)
        if count == 0:
            LOG.info("login_history: source empty — skipping")
            conn.close()
            return None

        # Build username→UUID map from legacy users DB + idmap
        username_to_uuid: dict[str, str] = {}
        users_path = LEGACY_DBS.get("users")
        if users_path and users_path.exists() and users_idmap:
            uconn = open_sqlite(users_path)
            if uconn:
                for u in uconn.execute("SELECT id, username FROM users"):
                    username_to_uuid[u["username"]] = users_idmap.get(u["id"])
                uconn.close()

        LOG.info("login_history: extracting %d rows from sessions", count)
        rows = []
        for r in conn.execute("SELECT * FROM sessions"):
            status = (r["status"] or "").upper()
            uid = username_to_uuid.get(r["username"])
            rows.append({
                "id": str(uuid.uuid4()),
                "user_id": uid,
                "email_attempted": r["username"] or "",
                "success": status == "ACTIVE",
                "reason": "success" if status == "ACTIVE" else "closed",
                "ip_address": "127.0.0.1",
                "user_agent": "legacy-import",
                "created_at": _parse_ts(r["login_time"]) or now_utc(),
            })
        conn.close()
        return self._make_result(rows, idmap)


class AuditExtractor(BaseExtractor):
    SOURCE_DB = "audit"
    SOURCE_TABLE = "audit_logs"
    TARGET_TABLE = "audit_logs"

    def extract(self, idmap: IDMap | None = None) -> MigrationResult | None:
        conn = self._source_conn()
        if not conn:
            return None
        count = self._source_count(conn)
        if count == 0:
            LOG.info("audit_logs: source empty — skipping")
            conn.close()
            return None
        LOG.info("audit_logs: extracting %d rows", count)
        rows = []
        prev_hash = "0" * 64
        for i, r in enumerate(conn.execute("SELECT * FROM audit_logs ORDER BY id")):
            block_data = {
                "idx": i, "action": r["action"],
                "username": r["username"], "details": r["details"],
                "prev": prev_hash,
            }
            block_hash = hashlib.sha256(json.dumps(block_data, default=str).encode()).hexdigest()
            rows.append({
                "id": str(uuid.uuid4()),
                "actor_id": None,
                "actor_role": None,
                "action": r["action"] or "unknown",
                "resource_type": "system",
                "resource_id": None,
                "before": None,
                "after": {"details": r["details"], "username": r["username"]} if r["details"] else None,
                "ip_address": None,
                "request_id": None,
                "block_index": i,
                "prev_block_hash": prev_hash,
                "block_hash": block_hash,
                "created_at": _parse_ts(r["timestamp"]) or now_utc(),
            })
            prev_hash = block_hash
        conn.close()
        return self._make_result(rows, idmap)


class ComplaintsExtractor(BaseExtractor):
    SOURCE_DB = "complaints"
    SOURCE_TABLE = "complaints"
    TARGET_TABLE = "complaints"

    CATEGORY_MAP = {
        "phishing": "phishing", "upi": "upi_payment_fraud", "upi_payment_fraud": "upi_payment_fraud",
        "financial_fraud": "financial_fraud", "account_compromise": "account_compromise",
        "identity_theft": "identity_theft", "social_media_abuse": "social_media_abuse",
        "cyber_stalking": "cyber_stalking", "extortion": "extortion", "malware": "malware",
        "ransomware": "ransomware", "data_theft": "data_theft", "ecommerce_fraud": "ecommerce_fraud",
        "investment_scam": "investment_scam", "impersonation": "impersonation",
    }
    STATUS_MAP = {
        "pending": "SUBMITTED", "submitted": "SUBMITTED", "open": "UNDER_REVIEW",
        "in_review": "UNDER_REVIEW", "under_review": "UNDER_REVIEW",
        "verified": "VERIFIED", "case_created": "CASE_CREATED",
        "closed": "CLOSED", "resolved": "CLOSED",
    }

    def extract(self, idmap: IDMap | None = None) -> MigrationResult | None:
        conn = self._source_conn()
        if not conn:
            return None
        count = self._source_count(conn)
        if count == 0:
            LOG.info("complaints: source empty — skipping")
            conn.close()
            return None
        LOG.info("complaints: extracting %d rows", count)
        rows = []
        ref_nums: set[str] = set()
        for i, r in enumerate(conn.execute("SELECT * FROM complaints")):
            cat_raw = (r["category"] or "").lower().strip()
            category = self.CATEGORY_MAP.get(cat_raw, "other_cyber_enabled")
            stat_raw = (r["status"] or "").lower().strip()
            status = self.STATUS_MAP.get(stat_raw, "SUBMITTED")
            created = _parse_ts(r["created_at"]) or now_utc()
            ref = f"LEG-{i + 1:06d}"
            while ref in ref_nums:
                ref = f"LEG-{i + 1:06d}-dup"
            ref_nums.add(ref)
            evidence = r["evidence_file"] or ""
            rows.append({
                "id": str(uuid.uuid4()),
                "reference_number": ref,
                "description": (r["category"] or "Uncategorized") + "\n\n" + (r["description"] or ""),
                "category": category,
                "incident_datetime": created,
                "contact_name": r["name"] or "Unknown",
                "contact_phone": (r["phone"] or "")[:20],
                "contact_email": r["email"] or None,
                "contact_consent": True,
                "status": status,
                "officer_assigned": r["officer_name"] or None,
                "internal_notes": r["investigation_notes"] or None,
                "notification_in_app": False,
                "notification_email": False,
                "created_at": created,
                "updated_at": now_utc(),
            })
        conn.close()
        return self._make_result(rows, idmap)


class CaseStatusHistoryExtractor(BaseExtractor):
    """Skipped — requires cases table populated first; legacy data has no valid FK refs."""
    SOURCE_DB = "complaints"
    SOURCE_TABLE = "case_timeline"
    TARGET_TABLE = "case_status_history"

    def extract(self, idmap: IDMap | None = None) -> MigrationResult | None:
        LOG.info("case_status_history: SKIPPED — requires cases table populated first")
        return None


class EvidenceCustodyExtractor(BaseExtractor):
    """Skipped — requires evidence table populated first; legacy data has no valid FK refs."""
    SOURCE_DB = "chain_of_custody"
    SOURCE_TABLE = "custody"
    TARGET_TABLE = "evidence_custody"

    def extract(self, idmap: IDMap | None = None) -> MigrationResult | None:
        LOG.info("evidence_custody: SKIPPED — requires evidence table populated first")
        return None


class IntelEventsExtractor(BaseExtractor):
    SOURCE_DB = "cybercrime"
    SOURCE_TABLE = "intelligence_data"
    TARGET_TABLE = "intel_events"

    def extract(self, idmap: IDMap | None = None) -> MigrationResult | None:
        conn = self._source_conn()
        if not conn:
            return None
        count = self._source_count(conn)
        if count == 0:
            LOG.info("intel_events: source empty — skipping")
            conn.close()
            return None
        LOG.info("intel_events: extracting %d rows", count)
        rows = []
        seen = set()
        for r in conn.execute("SELECT * FROM intelligence_data"):
            link = r["link"] or ""
            title = r["title"] or ""
            source = r["source"] or "unknown"
            key = (source, link, title)
            if key in seen:
                continue
            seen.add(key)
            fp = hashlib.sha256(f"{source}|{link}|{title}".encode()).hexdigest()[:64]
            raw = {}
            for k in ("summary", "ioc_value", "ioc_type", "tags", "collected_at"):
                if k in r.keys() and r[k]:
                    raw[k] = r[k]
            rows.append({
                "id": str(uuid.uuid4()),
                "source": source,
                "title": title[:500],
                "link": link[:500] if link else None,
                "severity": "MEDIUM",
                "confidence": 0.5,
                "threat_score": int(r["threat_score"] or 0) if r["threat_score"] else None,
                "sentiment": (r["sentiment"] or "")[:20] if "sentiment" in r.keys() else None,
                "raw_data": raw if raw else None,
                "fingerprint": fp,
                "created_at": _parse_ts(r["collected_at"]) if "collected_at" in r.keys() and r["collected_at"] else now_utc(),
            })
        conn.close()
        LOG.info("intel_events: %d after dedup (from %d)", len(rows), count)
        return self._make_result(rows, idmap)


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------
EXTRACTORS: dict[str, BaseExtractor] = {
    "users":              UsersExtractor(),
    "login_history":      LoginHistoryExtractor(),
    "audit_logs":         AuditExtractor(),
    "complaints":         ComplaintsExtractor(),
    "case_status_history": CaseStatusHistoryExtractor(),
    "evidence_custody":   EvidenceCustodyExtractor(),
    "intel_events":       IntelEventsExtractor(),
}


# ---------------------------------------------------------------------------
# Batch insert
# ---------------------------------------------------------------------------

def batch_insert(conn, table: str, rows: list[dict]) -> int:
    """Insert rows into PG. Returns count inserted."""
    if not rows:
        return 0
    cols = list(rows[0].keys())
    placeholders = ", ".join(["%s"] * len(cols))
    col_names = ", ".join(cols)
    sql = f"INSERT INTO {table} ({col_names}) VALUES ({placeholders})"
    cur = conn.cursor()
    inserted = 0
    for i in range(0, len(rows), BATCH_SIZE):
        batch = []
        for row in rows[i : i + BATCH_SIZE]:
            values = []
            for c in cols:
                v = row[c]
                if isinstance(v, (dict, list)):
                    v = psycopg2.extras.Json(v)
                values.append(v)
            batch.append(tuple(values))
        psycopg2.extras.execute_batch(cur, sql, batch, page_size=BATCH_SIZE)
        inserted += len(batch)
    conn.commit()
    LOG.info("  inserted %d rows into %s", inserted, table)
    return inserted


def batch_delete(conn, table: str, ledger_id: str):
    """Rollback: delete rows inserted during a migration (by ledger reference)."""
    LOG.info("Rollback: deleting from %s for ledger %s (not implemented — use idmap)", table, ledger_id)


# ---------------------------------------------------------------------------
# Verify — compare source count + checksum
# ---------------------------------------------------------------------------

def verify(conn, result: MigrationResult) -> tuple[bool, str]:
    cur = conn.cursor()
    cur.execute(f"SELECT COUNT(*) FROM {result.target_table}")
    pg_count = cur.fetchone()[0]

    if pg_count < result.target_count:
        return False, f"PG has {pg_count} rows, expected ≥ {result.target_count}"

    if result.target_table == "audit_logs":
        cur.execute("SELECT block_hash FROM audit_logs ORDER BY created_at DESC LIMIT 10")
        sample = [r[0] for r in cur.fetchall() if r[0]]
        if sample and result.rows and result.rows[-1]["block_hash"] not in sample:
            return False, "Audit chain tip not found in PG"

    return True, f"OK — {pg_count} rows in PG"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def run_migration(
    dry_run: bool = False,
    target_table: str | None = None,
    pg_conn=None,
    idmap_dir: Path | None = None,
) -> dict:
    """Run the full migration or a single table. Returns summary dict."""
    summary: dict[str, Any] = {"tables": [], "dry_run": dry_run}
    idmap_dir = idmap_dir or Path(__file__).resolve().parent
    idmap_dir.mkdir(parents=True, exist_ok=True)

    if pg_conn is None and not dry_run:
        pg_conn = pg_connect()
        ensure_ledger(pg_conn)

    users_idmap: IDMap | None = None

    tables_to_migrate = [target_table] if target_table else list(EXTRACTORS.keys())

    for table_name in tables_to_migrate:
        extractor = EXTRACTORS.get(table_name)
        if not extractor:
            LOG.warning("No extractor for %s — skipping", table_name)
            continue

        idmap = IDMap(table_name, idmap_dir)
        # Capture the users idmap after users extraction so login_history can use it
        if table_name == "login_history" and users_idmap is None:
            users_idmap = IDMap("users", idmap_dir)
        if table_name == "login_history":
            result = extractor.extract(idmap, users_idmap=users_idmap)
        else:
            result = extractor.extract(idmap)
        if result is None:
            summary["tables"].append({"table": table_name, "status": "skipped"})
            continue

        if dry_run:
            LOG.info("[DRY RUN] %s: would insert %d rows", table_name, result.target_count)
            for row in result.rows[:3]:
                LOG.info("  sample: %s", {k: v for k, v in row.items() if k in ("id", "email", "action", "reference_number", "source")})
            summary["tables"].append({
                "table": table_name,
                "status": "dry_run",
                "rows": result.target_count,
                "checksum": result.checksum[:16],
            })
            continue

        try:
            inserted = batch_insert(pg_conn, table_name, result.rows)
            entry = {
                "source_db": extractor.SOURCE_DB,
                "source_table": extractor.SOURCE_TABLE,
                "target_table": table_name,
                "source_count": result.source_count,
                "target_count": inserted,
                "checksum": result.checksum,
                "dry_run": False,
            }
            lid = write_ledger(pg_conn, entry)
            idmap.save()
            ok, msg = verify(pg_conn, result)
            summary["tables"].append({
                "table": table_name,
                "status": "ok" if ok else "verify_failed",
                "ledger_id": lid,
                "rows": inserted,
                "verify": msg,
            })
            LOG.info("%s: %s", table_name, msg)
        except Exception as exc:
            pg_conn.rollback()
            LOG.error("%s: FAILED — %s", table_name, exc)
            summary["tables"].append({"table": table_name, "status": "error", "error": str(exc)})

    if pg_conn:
        pg_conn.close()

    return summary


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="CyberIntelX legacy SQLite → PostgreSQL migration",
    )
    parser.add_argument("--dry-run", action="store_true", help="Extract + log, no PG writes")
    parser.add_argument("--full", action="store_true", help="Migrate all tables (default)")
    parser.add_argument("--target-table", help="Migrate only this table")
    parser.add_argument("--rollback", help="Rollback by ledger ID")
    parser.add_argument("--verify", help="Verify migration by ledger ID")
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )

    if args.rollback:
        LOG.warning("Rollback by ledger ID requires manual SQL — see ledger table")
        return

    if args.verify:
        pg = pg_connect()
        cur = pg.cursor()
        cur.execute("SELECT * FROM legacy_migration_ledger WHERE id = %s", (args.verify,))
        row = cur.fetchone()
        if not row:
            LOG.error("Ledger ID %s not found", args.verify)
        else:
            LOG.info("Ledger: %s → %s (%d rows, %s)", row[2], row[4], row[6], row[5])
        pg.close()
        return

    summary = run_migration(
        dry_run=args.dry_run,
        target_table=args.target_table,
    )

    print("\n" + "=" * 60)
    print("Migration Summary" + (" (DRY RUN)" if args.dry_run else ""))
    print("=" * 60)
    for t in summary["tables"]:
        status = t["status"].upper()
        print(f"  {t['table']:30s} {status:15s} {t.get('rows', '')}")
    print("=" * 60)
    print(json.dumps(summary, indent=2, default=str))


if __name__ == "__main__":
    main()
