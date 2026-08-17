"""CISA advisory intelligence collector."""
import feedparser

from feed_utils import insert_intelligence, get_connection, log_message

CISA_FEED_URL = "https://www.cisa.gov/news.xml"


def collect():
    """Fetch CISA advisories and store new ones. Returns count added."""
    conn = get_connection()
    added = 0

    try:
        feed = feedparser.parse(CISA_FEED_URL)

        for entry in feed.entries:
            try:
                if insert_intelligence(
                    conn,
                    source="CISA",
                    title=entry.title,
                    link=entry.link,
                    threat_score=80,
                    sentiment="Negative",
                ):
                    added += 1
            except Exception as exc:
                log_message("WARN", f"CISA entry insert failed: {exc}")

        conn.commit()
    finally:
        conn.close()

    return added


def main():
    added = collect()
    print(f"CISA Added: {added}")


if __name__ == "__main__":
    main()
