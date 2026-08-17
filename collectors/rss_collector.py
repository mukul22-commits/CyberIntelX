"""RSS threat intelligence collector.

Pulls recent articles from configured security news feeds into the
shared cybercrime database with deduplication.
"""
import feedparser

from feed_utils import insert_intelligence, get_connection, log_message

FEEDS = [
    ("The Hacker News", "https://feeds.feedburner.com/TheHackersNews"),
    ("Bleeping Computer", "https://www.bleepingcomputer.com/feed/"),
]

LIMIT_PER_FEED = 20


def collect():
    """Fetch entries from all feeds and store new ones. Returns count added."""
    conn = get_connection()
    added = 0

    try:
        for source_name, url in FEEDS:
            try:
                feed = feedparser.parse(url)
            except Exception as exc:
                log_message("ERROR", f"RSS fetch failed for {source_name}: {exc}")
                continue

            for entry in feed.entries[:LIMIT_PER_FEED]:
                try:
                    if insert_intelligence(
                        conn,
                        source=source_name,
                        title=getattr(entry, "title", ""),
                        link=getattr(entry, "link", ""),
                        threat_score=0,
                        sentiment="Neutral",
                    ):
                        added += 1
                except Exception as exc:
                    log_message("WARN", f"Entry insert failed ({source_name}): {exc}")

        conn.commit()
    finally:
        conn.close()

    return added


def main():
    added = collect()
    print(f"RSS Added: {added}")


if __name__ == "__main__":
    main()
