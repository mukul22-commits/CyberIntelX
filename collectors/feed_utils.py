"""Shared helpers for intelligence feed collectors.

Collectors write into `intelligence_data` (and related tables) inside the
cybercrime database. This module centralises connection handling, logging
and deduplicated inserts so every collector behaves consistently.
"""
import os
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "database" / "cybercrime.db"
LOG_DIR = ROOT_DIR / "logs"


def get_connection():
    """Open a connection to the shared cybercrime database."""
    return sqlite3.connect(str(DB_PATH))


def log_message(level: str, message: str):
    """Append a line to logs/feed_errors.log."""
    LOG_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_DIR / "feed_errors.log", "a", encoding="utf-8") as log:
        log.write(f"[{stamp}] [{level}] {message}\n")


def insert_intelligence(conn, source, title, link, threat_score, sentiment, collected_at=None):
    """Insert a feed item, skipping duplicates by link.

    Returns True when a row was inserted, False when it already existed.
    """
    if collected_at is None:
        collected_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT OR IGNORE INTO intelligence_data(
            source, title, link, threat_score, sentiment, collected_at
        ) VALUES(?,?,?,?,?,?)
        """,
        (source, title, link, threat_score, sentiment, collected_at),
    )
    return cursor.rowcount > 0
