"""Threat feed collector for the threat_monitoring database.

Maintains the lightweight `threat_feed` table used by the real-time
ticker components.
"""
import sqlite3
from pathlib import Path

import feedparser

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "database" / "threat_monitoring.db"

FEEDS = {
    "BleepingComputer": "https://www.bleepingcomputer.com/feed/",
    "The Hacker News": "https://feeds.feedburner.com/TheHackersNews",
    "CISA": "https://www.cisa.gov/news.xml",
}

LIMIT_PER_FEED = 20


def collect():
    """Populate the threat_feed table from all sources. Returns rows added."""
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS threat_feed(
            source TEXT,
            title TEXT,
            link TEXT
        )
        """
    )

    added = 0
    try:
        for source, url in FEEDS.items():
            feed = feedparser.parse(url)
            for entry in feed.entries[:LIMIT_PER_FEED]:
                cursor.execute(
                    "SELECT 1 FROM threat_feed WHERE link=?",
                    (entry.link,),
                )
                if cursor.fetchone():
                    continue
                cursor.execute(
                    "INSERT INTO threat_feed(source, title, link) VALUES(?,?,?)",
                    (source, entry.title, entry.link),
                )
                added += 1

        conn.commit()
    finally:
        conn.close()

    return added


def main():
    added = collect()
    print(f"Threat Feed Updated: {added} rows")


if __name__ == "__main__":
    main()
