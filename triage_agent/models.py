"""Ticket model for the triage pipeline.

All tickets in this project are synthetic / fictional demo data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class Category(str, Enum):
    """What the ticket is about."""

    BILLING = "billing"
    TECHNICAL = "technical"
    ACCOUNT = "account"
    SHIPPING = "shipping"
    GENERAL = "general"


class Urgency(str, Enum):
    """How fast the ticket needs a human. P1 is the most urgent."""

    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"


# Lower number = more urgent; used for ordering and bumping.
URGENCY_ORDER = {Urgency.P1: 1, Urgency.P2: 2, Urgency.P3: 3, Urgency.P4: 4}


@dataclass
class Ticket:
    """One support ticket, as it arrives from the queue."""

    id: str
    subject: str
    body: str
    customer: str
    channel: str = "email"
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def text(self) -> str:
        """Subject + body, the text the classifier reads."""
        return f"{self.subject}\n{self.body}"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "subject": self.subject,
            "body": self.body,
            "customer": self.customer,
            "channel": self.channel,
            "created_at": self.created_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Ticket":
        return cls(
            id=str(data["id"]),
            subject=str(data["subject"]),
            body=str(data["body"]),
            customer=str(data["customer"]),
            channel=str(data.get("channel", "email")),
            created_at=str(data.get("created_at", "")),
        )


@dataclass
class TriageResult:
    """What the pipeline decided about one ticket."""

    ticket_id: str
    category: Category
    category_confidence: float
    category_signals: list[str]
    urgency: Urgency
    urgency_reasons: list[str]
    demo: bool = True

    def to_dict(self) -> dict:
        return {
            "ticket_id": self.ticket_id,
            "category": self.category.value,
            "category_confidence": self.category_confidence,
            "category_signals": self.category_signals,
            "urgency": self.urgency.value,
            "urgency_reasons": self.urgency_reasons,
            "demo": self.demo,
        }
