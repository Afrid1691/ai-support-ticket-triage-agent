"""Tests for the knowledge-base reply drafts."""

from triage_agent.knowledge_base import KNOWLEDGE_BASE, draft_reply
from triage_agent.models import Category, Ticket, Urgency


def _ticket(subject: str, body: str, customer: str = "Maya R.") -> Ticket:
    return Ticket(id="T-X", subject=subject, body=body, customer=customer)


def test_every_category_has_a_knowledge_base_entry():
    assert set(KNOWLEDGE_BASE) == set(Category)


def test_billing_draft_mentions_refund_and_uses_first_name():
    text = draft_reply(_ticket("Charged twice", "I was charged twice."),
                       Category.BILLING, Urgency.P2)
    assert text.startswith("Hi Maya,")
    assert "refund" in text.lower()
    assert "billing" in text.lower() or "charge" in text.lower()


def test_urgent_draft_flags_priority():
    text = draft_reply(_ticket("Checkout down", "Checkout is down."),
                       Category.TECHNICAL, Urgency.P1)
    assert "urgent" in text.lower()


def test_low_urgency_draft_has_no_urgent_line():
    text = draft_reply(_ticket("Dark mode?", "A dark mode would be nice."),
                       Category.GENERAL, Urgency.P4)
    assert "urgent" not in text.lower()


def test_draft_is_deterministic():
    ticket = _ticket("Locked out", "I am locked out of my account.")
    first = draft_reply(ticket, Category.ACCOUNT, Urgency.P2)
    second = draft_reply(ticket, Category.ACCOUNT, Urgency.P2)
    assert first == second


def test_draft_has_next_steps_and_signoff():
    text = draft_reply(_ticket("Package stuck", "Tracking says in transit."),
                       Category.SHIPPING, Urgency.P3)
    assert "what happens next" in text.lower()
    assert text.rstrip().endswith("The Support Team")


def test_account_draft_covers_reset_email():
    text = draft_reply(_ticket("Reset never arrives",
                               "The password reset email never arrives."),
                       Category.ACCOUNT, Urgency.P2)
    assert "spam" in text.lower()
