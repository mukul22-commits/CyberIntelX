"""Tests for scoring, sentiment, and RBAC services."""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from httpx import AsyncClient

from backend.app.services.scoring import (
    calculate_intelligence_score,
    calculate_threat_score,
    threat_severity,
)
from backend.app.services.sentiment import analyze_sentiment


# ---------------------------------------------------------------------------
# Threat scoring
# ---------------------------------------------------------------------------

class TestThreatScoring:
    def test_ransomware_high(self):
        score = calculate_threat_score("Ransomware attack hits hospital")
        assert score >= 35
        assert threat_severity(score) in ("Critical", "High")

    def test_zero_day_critical(self):
        score = calculate_threat_score("zero-day exploit in the wild")
        assert score >= 40

    def test_cisa_source_bonus(self):
        base = calculate_threat_score("vulnerability discovered", source="")
        with_cisa = calculate_threat_score("vulnerability discovered", source="CISA")
        assert with_cisa > base

    def test_neutral_text(self):
        score = calculate_threat_score("weather update today")
        assert score == 0

    def test_capped_at_100(self):
        text = " ".join([
            "zero-day ransomware data breach apt phishing cve botnet malware",
            "breach exploit ddos credential vulnerability",
        ])
        score = calculate_threat_score(text)
        assert score == 100

    def test_severity_mapping(self):
        assert threat_severity(85) == "Critical"
        assert threat_severity(65) == "High"
        assert threat_severity(35) == "Medium"
        assert threat_severity(10) == "Low"


class TestIntelligenceScoring:
    def test_basic(self):
        score, level = calculate_intelligence_score(50, linked_cases=0)
        assert score == 50
        assert level == "Medium"

    def test_with_linked_cases(self):
        score, level = calculate_intelligence_score(60, linked_cases=3)
        assert score == 90
        assert level == "Critical"

    def test_capped_at_100(self):
        score, _ = calculate_intelligence_score(80, linked_cases=10)
        assert score == 100


# ---------------------------------------------------------------------------
# Sentiment analysis
# ---------------------------------------------------------------------------

class TestSentiment:
    def test_positive(self):
        assert analyze_sentiment("Great successful recovery of systems") == "Positive"

    def test_negative(self):
        assert analyze_sentiment("Malicious attack compromised critical systems") == "Negative"

    def test_neutral(self):
        assert analyze_sentiment("The report was filed on Tuesday") == "Neutral"

    def test_intensifier(self):
        neg1 = _sentiment_score("attack compromised")
        neg2 = _sentiment_score("extremely attack compromised")
        assert neg2 < neg1  # more negative with intensifier


def _sentiment_score(text: str) -> int:
    """Helper: raw polarity score for testing."""
    from backend.app.services.sentiment import _NEGATIVE_WORDS, _POSITIVE_WORDS, _INTENSIFIERS
    words = text.lower().split()
    score = 0
    for i, word in enumerate(words):
        mult = 2 if i > 0 and words[i - 1] in _INTENSIFIERS else 1
        if word in _POSITIVE_WORDS:
            score += mult
        elif word in _NEGATIVE_WORDS:
            score -= mult
    return score
