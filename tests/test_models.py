"""Tests for the ticket model."""

from triage_agent.models import Category, Ticket, TriageResult, Urgency


def test_ticket_text_combines_subject_and_body():
    ticket = Ticket(id="T-1", subject="Login fails",
                    body="I cannot log in.", customer="Test User")
    assert "Login fails" in ticket.text()
    assert "I cannot log in." in ticket.text()


def test_ticket_round_trips_through_dict():
    ticket = Ticket(id="T-1", subject="Login fails",
                    body="I cannot log in.", customer="Test User",
                    channel="chat", created_at="2026-12-05T09:00:00")
    rebuilt = Ticket.from_dict(ticket.to_dict())
    assert rebuilt == ticket


def test_ticket_defaults_to_email_channel():
    ticket = Ticket(id="T-1", subject="Hi", body="Hello", customer="Test")
    assert ticket.channel == "email"


def test_category_values_cover_the_five_buckets():
    assert {c.value for c in Category} == {
        "billing", "technical", "account", "shipping", "general"}


def test_urgency_values_are_p1_to_p4():
    assert {u.value for u in Urgency} == {"P1", "P2", "P3", "P4"}


def test_triage_result_serialises_cleanly():
    result = TriageResult(
        ticket_id="T-1", category=Category.BILLING,
        category_confidence=0.9, category_signals=["charged twice"],
        urgency=Urgency.P2, urgency_reasons=["duplicate charge"])
    data = result.to_dict()
    assert data["category"] == "billing"
    assert data["urgency"] == "P2"
    assert data["demo"] is True
