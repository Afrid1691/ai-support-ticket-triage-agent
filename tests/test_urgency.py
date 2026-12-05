"""Tests for urgency scoring (rules + sentiment signals)."""

from triage_agent.classifier import score_urgency
from triage_agent.models import Category, Ticket, Urgency


def _ticket(subject: str, body: str) -> Ticket:
    return Ticket(id="T-X", subject=subject, body=body, customer="Test")


def test_checkout_down_is_p1():
    ticket = _ticket("Checkout is down",
                     "Our checkout is down and we are losing sales.")
    urgency, reasons = score_urgency(ticket, Category.TECHNICAL)
    assert urgency == Urgency.P1
    assert any("checkout" in r for r in reasons)


def test_data_loss_is_p1():
    ticket = _ticket("All my projects are gone",
                     "After sync, all of my projects have disappeared.")
    urgency, _ = score_urgency(ticket, Category.TECHNICAL)
    assert urgency == Urgency.P1


def test_duplicate_charge_is_p2():
    ticket = _ticket("Charged twice",
                     "I was charged twice for my subscription this month.")
    urgency, _ = score_urgency(ticket, Category.BILLING)
    assert urgency == Urgency.P2


def test_locked_out_account_is_p2():
    ticket = _ticket("Locked out",
                     "I am locked out, the password reset never arrives.")
    urgency, _ = score_urgency(ticket, Category.ACCOUNT)
    assert urgency == Urgency.P2


def test_routine_request_is_p4():
    ticket = _ticket("Dark mode idea",
                     "A dark mode option would be nice. No rush at all.")
    urgency, reasons = score_urgency(ticket, Category.GENERAL)
    assert urgency == Urgency.P4
    assert any("no rush" in r for r in reasons)


def test_distress_words_bump_urgency_one_level():
    calm = _ticket("Invoice question",
                   "My invoice shows the wrong amount, please check.")
    urgent = _ticket("Invoice question",
                     "My invoice shows the wrong amount, this is URGENT, "
                     "please fix it immediately!")
    calm_level, _ = score_urgency(calm, Category.BILLING)
    urgent_level, _ = score_urgency(urgent, Category.BILLING)
    assert urgent_level == Urgency.P2
    assert calm_level == Urgency.P3


def test_urgency_never_bumps_past_p1():
    ticket = _ticket("URGENT: checkout is down!!!",
                     "URGENT!! Our checkout is down, losing sales every "
                     "minute, this is a DISASTER, fix it IMMEDIATELY!!!")
    urgency, _ = score_urgency(ticket, Category.TECHNICAL)
    assert urgency == Urgency.P1


def test_shouting_and_exclamations_bump_routine_ticket():
    ticket = _ticket("Package late",
                     "MY PACKAGE IS LATE AND NOBODY IS HELPING!! "
                     "This is completely unacceptable!!")
    urgency, reasons = score_urgency(ticket, Category.SHIPPING)
    assert urgency in (Urgency.P2, Urgency.P3)
    assert any("shouting" in r or "exclamation" in r for r in reasons)
