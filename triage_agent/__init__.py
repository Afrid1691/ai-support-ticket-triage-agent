"""AI Support Ticket Triage Agent.

Reads support tickets, classifies them, scores urgency (P1-P4), and —
from day 2 — drafts a reply held for human approval before anything is
sent. Every step is written to an append-only audit log.

Demo mode runs fully offline with a deterministic, rule-based
classifier; no API key needed.
"""

from .audit import AuditLog
from .classifier import classify_ticket, score_urgency
from .knowledge_base import draft_reply
from .models import Category, DraftReply, Ticket, TriageResult, Urgency
from .review import ReviewError, ReviewStore

__all__ = [
    "AuditLog",
    "Category",
    "DraftReply",
    "ReviewError",
    "ReviewStore",
    "Ticket",
    "TriageResult",
    "Urgency",
    "classify_ticket",
    "draft_reply",
    "score_urgency",
]
