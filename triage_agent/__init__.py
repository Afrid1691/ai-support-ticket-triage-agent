"""AI Support Ticket Triage Agent.

Reads support tickets, classifies them, scores urgency (P1-P4), and —
from day 2 — drafts a reply held for human approval before anything is
sent. Every step is written to an append-only audit log.

Demo mode runs fully offline with a deterministic, rule-based
classifier; no API key needed.
"""

from .audit import AuditLog
from .classifier import classify_ticket, score_urgency
from .models import Category, Ticket, TriageResult, Urgency

__all__ = [
    "AuditLog",
    "Category",
    "Ticket",
    "TriageResult",
    "Urgency",
    "classify_ticket",
    "score_urgency",
]
