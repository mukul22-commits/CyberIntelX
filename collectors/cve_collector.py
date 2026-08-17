"""NVD CVE intelligence collector.

Pulls recent CVE entries from the NVD 2.0 API with retry logic and
deduplicated inserts.
"""
import time

import requests

from feed_utils import insert_intelligence, get_connection, log_message

NVD_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0?resultsPerPage=20"
MAX_ATTEMPTS = 5
RETRY_DELAY_SECONDS = 5


def fetch_cves():
    """Fetch the latest CVE payload, retrying on transient failures."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            print(f"Attempt {attempt}")
            response = requests.get(
                NVD_URL,
                timeout=60,
                headers={"User-Agent": "CyberIntelX/1.0"},
            )
            if response.status_code == 200:
                return response.json()
            print(f"Status: {response.status_code}")
        except Exception as exc:
            log_message("ERROR", f"NVD fetch attempt {attempt} failed: {exc}")
        time.sleep(RETRY_DELAY_SECONDS)

    return None


def collect():
    """Store new CVEs in the database. Returns count added."""
    data = fetch_cves()
    if not data:
        print("NVD Feed Unavailable")
        return 0

    conn = get_connection()
    added = 0

    try:
        for item in data.get("vulnerabilities", []):
            try:
                cve = item["cve"]
                cve_id = cve["id"]
                description = cve["descriptions"][0]["value"]
                link = f"https://nvd.nist.gov/vuln/detail/{cve_id}"

                if insert_intelligence(
                    conn,
                    source="NVD-CVE",
                    title=f"{cve_id} - {description}",
                    link=link,
                    threat_score=90,
                    sentiment="Negative",
                ):
                    added += 1
            except Exception as exc:
                log_message("WARN", f"CVE insert failed: {exc}")

        conn.commit()
    finally:
        conn.close()

    return added


def main():
    added = collect()
    print(f"NVD CVEs Added: {added}")


if __name__ == "__main__":
    main()
