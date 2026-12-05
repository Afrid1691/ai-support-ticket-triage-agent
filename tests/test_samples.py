"""Tests for loading the synthetic sample tickets."""

import pytest

from triage_agent.samples import get_sample_ticket, load_sample_tickets


def test_fifteen_sample_tickets_load():
    tickets = load_sample_tickets()
    assert len(tickets) == 15


def test_sample_tickets_have_unique_ids():
    tickets = load_sample_tickets()
    assert len({t.id for t in tickets}) == len(tickets)


def test_every_category_is_represented():
    tickets = load_sample_tickets()
    subjects = " ".join(t.text().lower() for t in tickets)
    # Spot-check that the set covers the range of topics the demo promises.
    assert "charged twice" in subjects
    assert "checkout" in subjects
    assert "password" in subjects
    assert "tracking" in subjects
    assert "dark mode" in subjects


def test_get_sample_ticket_by_id():
    ticket = get_sample_ticket("T-1002")
    assert "checkout" in ticket.subject.lower()


def test_get_sample_ticket_unknown_id_raises():
    with pytest.raises(KeyError):
        get_sample_ticket("T-9999")
