"""Sentiment analysis service — keyword-based, no external NLP deps.

Ported from processing/sentiment_analysis.py. Uses a polarity lexicon
instead of TextBlob to avoid the heavy dependency.
"""
from __future__ import annotations

_POSITIVE_WORDS = frozenset({
    "good", "great", "excellent", "positive", "safe", "secure", "protected",
    "success", "successful", "resolved", "mitigated", "blocked", "defended",
    "prevented", "contained", "recovered", "patched", "updated", "improved",
    "strengthened", "robust", "effective", "hardened", "compliant", "clean",
})

_NEGATIVE_WORDS = frozenset({
    "bad", "poor", "negative", "dangerous", "malicious", "threat", "attack",
    "breach", "compromised", "infected", "vulnerable", "exploit", "phishing",
    "ransomware", "malware", "stolen", "exposed", "leaked", "unauthorized",
    "suspicious", "failed", "denied", "blocked", "risk", "critical", "severe",
    "urgent", "incident", "violation", "tampered", "corrupted", "disabled",
})

_INTENSIFIERS = frozenset({
    "very", "extremely", "highly", "severely", "critically", "massive",
    "widespread", "significant", "major", "devastating",
})


def analyze_sentiment(text: str) -> str:
    """Return 'Positive', 'Negative', or 'Neutral' based on keyword polarity.

    Scoring: +1 per positive word, -1 per negative word, magnitude
    doubled when preceded by an intensifier. Neutral at 0.
    """
    words = str(text).lower().split()
    score = 0

    for i, word in enumerate(words):
        multiplier = 2 if i > 0 and words[i - 1] in _INTENSIFIERS else 1
        if word in _POSITIVE_WORDS:
            score += multiplier
        elif word in _NEGATIVE_WORDS:
            score -= multiplier

    if score > 0:
        return "Positive"
    if score < 0:
        return "Negative"
    return "Neutral"
