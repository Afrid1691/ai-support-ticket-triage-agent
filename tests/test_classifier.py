"""Tests for the demo classifier."""

import pytest

from triage_agent.classifier import classify_ticket, classify_with_live_llm
from triage_agent.models import Category, Ticket


def _ticket(subject: str, body: str) -> Ticket:
    return Ticket(id="T-X", subject=subject, body=body, customer="Test")


def test_billing_ticket_classified_billing():
    ticket = _ticket("Charged twice",
                     "I was charged twice for my subscription, please refund.")
    category, confidence, signals = classify_ticket(ticket)
    assert category == Category.BILLING
    assert confidence > 0.5
    assert "charged twice" in signals


def test_technical_ticket_classified_technical():
    ticket = _ticket("App crashes",
                     "The app crashes every time I open Settings.")
    category, _, _ = classify_ticket(ticket)
    assert category == Category.TECHNICAL


def test_account_ticket_classified_account():
    ticket = _ticket("Password reset never arrives",
                     "I requested a password reset and I am locked out.")
    category, _, _ = classify_ticket(ticket)
    assert category == Category.ACCOUNT


def test_shipping_ticket_classified_shipping():
    ticket = _ticket("Package stuck",
                     "My package tracking says in transit for 6 days.")
    category, _, _ = classify_ticket(ticket)
    assert category == Category.SHIPPING


def test_unmatched_ticket_falls_back_to_general_with_zero_confidence():
    ticket = _ticket("Hello there", "Just saying hello, have a nice day.")
    category, confidence, signals = classify_ticket(ticket)
    assert category == Category.GENERAL
    assert confidence == 0.0
    assert signals == []


def test_feature_request_is_general():
    ticket = _ticket("Feature request: dark mode",
                     "A dark mode option would be great, just a suggestion.")
    category, _, _ = classify_ticket(ticket)
    assert category == Category.GENERAL


def test_classification_is_deterministic():
    ticket = _ticket("Invoice wrong",
                     "My invoice shows the wrong amount for my plan.")
    first = classify_ticket(ticket)
    second = classify_ticket(ticket)
    assert first == second


def test_live_llm_path_is_off_by_default(monkeypatch):
    monkeypatch.delenv("TRIAGE_USE_LIVE_LLM", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="live LLM path is off"):
        classify_with_live_llm(_ticket("Hi", "Hello"))


def test_live_llm_path_without_key_reports_missing_key(monkeypatch):
    monkeypatch.setenv("TRIAGE_USE_LIVE_LLM", "true")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        classify_with_live_llm(_ticket("Hi", "Hello"))


def test_live_llm_path_is_stubbed_until_day_2(monkeypatch):
    monkeypatch.setenv("TRIAGE_USE_LIVE_LLM", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    with pytest.raises(NotImplementedError, match="day 2"):
        classify_with_live_llm(_ticket("Hi", "Hello"))
