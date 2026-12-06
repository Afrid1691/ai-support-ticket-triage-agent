"""Tests for the labeled eval set and eval script."""

from pathlib import Path

from eval import load_eval_tickets, run_eval

EVAL_PATH = Path(__file__).resolve().parent.parent / "data" / "eval_tickets.json"


def test_eval_set_has_twelve_labeled_tickets():
    tickets = load_eval_tickets(EVAL_PATH)
    assert len(tickets) == 12
    for item in tickets:
        assert item["expected_category"] in {
            "billing", "technical", "account", "shipping", "general"}
        assert item["expected_urgency"] in {"P1", "P2", "P3", "P4"}


def test_eval_covers_every_category():
    tickets = load_eval_tickets(EVAL_PATH)
    assert {t["expected_category"] for t in tickets} == {
        "billing", "technical", "account", "shipping", "general"}


def test_eval_reports_scores():
    result = run_eval(EVAL_PATH)
    assert result["total"] == 12
    assert 0.0 <= result["category_accuracy"] <= 1.0
    assert 0.0 <= result["urgency_accuracy"] <= 1.0
    assert len(result["rows"]) == 12
    for row in result["rows"]:
        assert set(row) == {
            "id", "expected_category", "predicted_category",
            "category_correct", "expected_urgency", "predicted_urgency",
            "urgency_correct"}
