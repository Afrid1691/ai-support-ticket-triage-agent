"""Deterministic demo classifier and urgency scorer.

This is the offline demo implementation: keyword rules plus sentiment
signals, no model call, so results are reproducible and the tests can
lean on them. The live-LLM path is a separate, stubbed entry point
(see :func:`classify_with_live_llm`) behind ``TRIAGE_USE_LIVE_LLM``;
it is off by default and raises until it is wired up on day 2.
"""

from __future__ import annotations

import os
import re

from .models import URGENCY_ORDER, Category, Ticket, TriageResult, Urgency

# Keyword -> (category, weight). A ticket scores in every category; the
# highest total wins. Weights favour specific phrases over loose words.
CATEGORY_KEYWORDS: dict[Category, list[tuple[str, int]]] = {
    Category.BILLING: [
        ("charged twice", 5), ("duplicate charge", 5), ("refund", 4),
        ("invoice", 4), ("billing", 4), ("charged", 3), ("charge", 3),
        ("payment failed", 3), ("subscription", 3), ("price", 2),
        ("plan", 2), ("discount", 2), ("paid", 2), ("payment", 2),
        ("money", 2),
    ],
    Category.TECHNICAL: [
        ("checkout is down", 6), ("checkout", 4),
        ("crash", 5), ("crashes", 5), ("500 error", 5), ("not working", 4),
        ("broken", 4), ("bug", 3), ("error", 3), ("fails", 3),
        ("down", 3), ("disappeared", 3), ("sync", 2), ("export", 2),
        ("update", 1), ("app", 1),
    ],
    Category.ACCOUNT: [
        ("locked out", 5), ("password reset", 5), ("two-factor", 5),
        ("2fa", 5), ("password", 4), ("log in", 4), ("login", 4),
        ("account", 3), ("email address", 3), ("close my account", 4),
        ("delete my data", 4), ("authenticator", 4), ("sign in", 3),
    ],
    Category.SHIPPING: [
        ("tracking", 5), ("in transit", 5), ("wrong item", 5),
        ("delivered", 4), ("package", 4), ("shipment", 4),
        ("delivery", 3), ("order", 2), ("arrive", 2), ("shipped", 2),
    ],
    Category.GENERAL: [
        ("feature request", 4), ("suggestion", 3), ("discount", 2),
        ("pricing", 2), ("dark mode", 3), ("nonprofit", 3),
    ],
}

# Phrases that set a floor on urgency regardless of category.
URGENCY_RULES: list[tuple[str, Urgency, str]] = [
    ("checkout is down", Urgency.P1, "checkout is down"),
    ("whole team locked out", Urgency.P1, "whole team locked out"),
    ("data loss", Urgency.P1, "reports data loss"),
    ("projects have disappeared", Urgency.P1, "data appears lost"),
    ("all of my projects", Urgency.P1, "all projects missing"),
    ("losing sales", Urgency.P1, "revenue impact reported"),
    ("charged twice", Urgency.P2, "duplicate charge"),
    ("payment failed", Urgency.P2, "payment failed"),
    ("money has gone out", Urgency.P2, "money left the account"),
    ("locked out", Urgency.P2, "customer locked out"),
    ("password reset", Urgency.P2, "password reset not arriving"),
    ("500 error", Urgency.P2, "server error (500)"),
    ("crashes", Urgency.P2, "app crashes"),
    ("stuck in transit", Urgency.P3, "shipment delayed"),
    ("wrong item", Urgency.P3, "wrong item delivered"),
    ("wrong amount", Urgency.P3, "invoice amount disputed"),
]

# Sentiment signals. Strong distress bumps urgency one level (never
# past P1); calm, explicitly unhurried language is recorded but does
# not lower urgency on its own.
DISTRESS_WORDS = (
    "urgent", "immediately", "asap", "disaster", "panicking", "panic",
    "frustrating", "frustrated", "angry", "furious", "worried",
    "unacceptable", "losing", "critical",
)
CALM_WORDS = ("no rush", "not urgent", "whenever", "just thought")


def _count_keyword(text: str, phrase: str) -> int:
    return len(re.findall(rf"\b{re.escape(phrase)}\b", text))


def classify_ticket(ticket: Ticket) -> tuple[Category, float, list[str]]:
    """Classify a ticket. Returns (category, confidence, signals).

    Confidence is the winning category's share of all keyword hits,
    scaled so a clear single-category ticket scores high and a ticket
    matching nothing scores 0 and falls back to ``general``.
    """
    text = ticket.text().lower()
    scores: dict[Category, int] = {c: 0 for c in Category}
    signals: dict[Category, list[str]] = {c: [] for c in Category}
    for category, keywords in CATEGORY_KEYWORDS.items():
        for phrase, weight in keywords:
            hits = _count_keyword(text, phrase)
            if hits:
                scores[category] += weight * hits
                signals[category].append(phrase)
    best = max(scores, key=lambda c: scores[c])
    total = sum(scores.values())
    if total == 0:
        return Category.GENERAL, 0.0, []
    confidence = round(scores[best] / total, 2)
    return best, confidence, signals[best]


def _bump(urgency: Urgency) -> Urgency:
    """One level more urgent; P1 stays P1."""
    order = sorted(URGENCY_ORDER, key=lambda u: URGENCY_ORDER[u])
    idx = order.index(urgency)
    return order[max(0, idx - 1)]


def score_urgency(ticket: Ticket,
                  category: Category) -> tuple[Urgency, list[str]]:
    """Score urgency P1-P4 from rules, then sentiment signals.

    Starts at P4 and applies the strongest matching rule as the floor.
    Sentiment signals (distress words, ALL-CAPS shouting, repeated
    exclamation marks) together bump urgency at most one level — tone
    alone never escalates a routine ticket to P1. "Not urgent" is
    stripped before the distress scan so a customer saying "not urgent"
    is not misread as distressed. The category only breaks ties in the
    reasons, never overrides a rule.
    """
    text = ticket.text()
    lower = text.lower()
    urgency = Urgency.P4
    reasons: list[str] = []
    for phrase, level, reason in URGENCY_RULES:
        if phrase in lower and URGENCY_ORDER[level] < URGENCY_ORDER[urgency]:
            urgency = level
            reasons.append(reason)
    # "not urgent" is a calm signal, not a distress word.
    sentiment_text = lower.replace("not urgent", "")
    bumped = False

    def _sentiment_bump() -> None:
        nonlocal urgency, bumped
        if not bumped:
            urgency = _bump(urgency)
            bumped = True

    distress = [w for w in DISTRESS_WORDS if w in sentiment_text]
    if distress:
        _sentiment_bump()
        reasons.append(f"distress signals: {', '.join(sorted(set(distress)))}")
    caps_words = re.findall(r"\b[A-Z]{3,}\b", text)
    if len(caps_words) >= 2:
        _sentiment_bump()
        reasons.append("shouting (ALL-CAPS words)")
    if text.count("!") >= 2:
        _sentiment_bump()
        reasons.append("repeated exclamation marks")
    if any(w in lower for w in CALM_WORDS):
        reasons.append("customer says no rush")
    if not reasons:
        reasons.append("routine request, no urgency signals")
    return urgency, reasons


def triage_ticket(ticket: Ticket) -> TriageResult:
    """Run the demo classifier + urgency scorer over one ticket."""
    category, confidence, signals = classify_ticket(ticket)
    urgency, reasons = score_urgency(ticket, category)
    return TriageResult(
        ticket_id=ticket.id,
        category=category,
        category_confidence=confidence,
        category_signals=signals,
        urgency=urgency,
        urgency_reasons=reasons,
        demo=True,
    )


def classify_with_live_llm(ticket: Ticket) -> TriageResult:
    """Live-LLM classification. Stubbed until day 2.

    Enabled only when ``TRIAGE_USE_LIVE_LLM=true`` and
    ``OPENAI_API_KEY`` is set; until the day-2 wiring lands it raises
    :class:`NotImplementedError` so a half-wired model path can never
    silently stand in for the demo classifier.
    """
    if os.environ.get("TRIAGE_USE_LIVE_LLM", "").lower() != "true":
        raise RuntimeError(
            "live LLM path is off; set TRIAGE_USE_LIVE_LLM=true to use it")
    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("live LLM path needs OPENAI_API_KEY set")
    raise NotImplementedError(
        "live LLM classification lands on day 2; demo classifier in use")
