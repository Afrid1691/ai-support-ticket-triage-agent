"""Evaluate the demo classifier + urgency scorer on a labeled set.

Runs every ticket in ``data/eval_tickets.json`` through the
deterministic demo pipeline and reports classification accuracy and
urgency accuracy, with a per-ticket table so misses are visible.

    python eval.py

Demo-mode numbers only: the classifier is rule-based, and the eval
set is small (12 tickets) and written to exercise those same rules,
so the accuracy reflects the demo, not a production model. The README
reports the numbers exactly as this script prints them.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from triage_agent.classifier import classify_ticket, score_urgency  # noqa: E402
from triage_agent.models import Category, Ticket, Urgency  # noqa: E402

EVAL_PATH = Path(__file__).resolve().parent / "data" / "eval_tickets.json"


def load_eval_tickets(path: Path = EVAL_PATH) -> list[dict]:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def run_eval(path: Path = EVAL_PATH) -> dict:
    """Run the eval set and return the scored results."""
    rows = []
    for item in load_eval_tickets(path):
        ticket = Ticket(id=item["id"], subject=item["subject"],
                        body=item["body"], customer=item["customer"])
        category, _confidence, _signals = classify_ticket(ticket)
        urgency, _reasons = score_urgency(ticket, category)
        expected_category = Category(item["expected_category"])
        expected_urgency = Urgency(item["expected_urgency"])
        rows.append({
            "id": ticket.id,
            "expected_category": expected_category.value,
            "predicted_category": category.value,
            "category_correct": category == expected_category,
            "expected_urgency": expected_urgency.value,
            "predicted_urgency": urgency.value,
            "urgency_correct": urgency == expected_urgency,
        })
    total = len(rows)
    category_correct = sum(r["category_correct"] for r in rows)
    urgency_correct = sum(r["urgency_correct"] for r in rows)
    return {
        "total": total,
        "category_correct": category_correct,
        "urgency_correct": urgency_correct,
        "category_accuracy": category_correct / total if total else 0.0,
        "urgency_accuracy": urgency_correct / total if total else 0.0,
        "rows": rows,
    }


def main() -> int:
    result = run_eval()
    print(f"{'Ticket':<8} {'Expected':<22} {'Predicted':<22} {'OK?':<4}")
    print("-" * 60)
    for row in result["rows"]:
        expected = f"{row['expected_category']}/{row['expected_urgency']}"
        predicted = f"{row['predicted_category']}/{row['predicted_urgency']}"
        ok = "✓" if (row["category_correct"] and row["urgency_correct"]) \
            else "✗"
        print(f"{row['id']:<8} {expected:<22} {predicted:<22} {ok:<4}")
    print()
    print(f"Tickets: {result['total']}")
    print(f"Classification accuracy: {result['category_correct']}/"
          f"{result['total']} = {result['category_accuracy']:.1%}")
    print(f"Urgency accuracy:        {result['urgency_correct']}/"
          f"{result['total']} = {result['urgency_accuracy']:.1%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
