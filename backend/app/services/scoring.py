"""Threat scoring and intelligence scoring services.

Ported from processing/threat_score.py, processing/threat_score_v2.py,
and processing/intelligence_score.py — keyword-based, no external deps.
"""
from __future__ import annotations

THREAT_KEYWORDS: dict[str, int] = {
    "zero-day": 40,
    "ransomware": 35,
    "data breach": 35,
    "apt": 35,
    "phishing": 30,
    "cve": 30,
    "botnet": 30,
    "malware": 25,
    "breach": 25,
    "exploit": 25,
    "ddos": 25,
    "credential": 20,
    "vulnerability": 20,
    "laundering": 20,
    "fraud": 20,
    "scam": 20,
    "attack": 15,
    "hacker": 15,
    "hackers": 15,
    "crypto": 15,
}

SOURCE_BONUS: dict[str, int] = {
    "CISA": 20,
    "NVD-CVE": 15,
    "NVD": 15,
    "MITRE": 10,
}


def calculate_threat_score(title: str, description: str = "", source: str = "") -> int:
    """Keyword-based threat score, capped at 100.

    Combines v1 (keyword matching on full text) and v2 (source bonus).
    """
    text = f"{title} {description}".lower()
    score = 0
    for keyword, value in THREAT_KEYWORDS.items():
        if keyword in text:
            score += value
    score += SOURCE_BONUS.get(source, 0)
    return min(score, 100)


def threat_severity(score: int) -> str:
    """Map numeric score to severity label."""
    if score >= 70:
        return "Critical"
    if score >= 50:
        return "High"
    if score >= 30:
        return "Medium"
    return "Low"


def calculate_intelligence_score(
    risk_score: int, linked_cases: int = 0
) -> tuple[int, str]:
    """Capped intelligence score with severity level.

    Ported from processing/intelligence_score.py.
    """
    score = risk_score + (linked_cases * 10)
    score = min(score, 100)

    if score >= 80:
        level = "Critical"
    elif score >= 60:
        level = "High"
    elif score >= 30:
        level = "Medium"
    else:
        level = "Low"
    return score, level
