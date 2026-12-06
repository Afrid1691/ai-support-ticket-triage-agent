"""End-to-end demo: run the sample tickets through the full pipeline.

Offline demo mode — deterministic classifier, urgency scorer and
knowledge-base drafts, no API key needed. Prints each ticket's
category, urgency and drafted reply, then a summary table. Every
decision is appended to ``audit_log.jsonl`` and drafts are stored in
``review_state.json`` for the approve / edit / reject flow:

    python demo.py
    python demo.py --ticket T-1007
    python -m triage_agent review approve T-1007
    python -m triage_agent review send T-1007
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from triage_agent.audit import AuditLog  # noqa: E402
from triage_agent.graph import run_triage  # noqa: E402
from triage_agent.review import ReviewStore  # noqa: E402
from triage_agent.samples import get_sample_ticket, load_sample_tickets  # noqa: E402

AUDIT_PATH = Path(__file__).resolve().parent / "audit_log.jsonl"
STATE_PATH = Path(__file__).resolve().parent / "review_state.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="AI Support Ticket Triage Agent — end-to-end demo")
    parser.add_argument("--ticket", default=None,
                        help="run one sample ticket by id, e.g. T-1007")
    args = parser.parse_args(argv)

    audit_path = os.environ.get("TRIAGE_AUDIT_PATH") or str(AUDIT_PATH)
    state_path = os.environ.get("TRIAGE_STATE_PATH") or str(STATE_PATH)
    audit = AuditLog(audit_path)
    store = ReviewStore(state_path, audit=audit)

    tickets = ([get_sample_ticket(args.ticket)] if args.ticket
               else load_sample_tickets())
    rows = []
    for ticket in tickets:
        result = run_triage(ticket, audit=audit)
        if result.draft is not None and store.get(ticket.id) is None:
            store.add(result.draft)
        draft = store.get(ticket.id)
        rows.append((ticket.id, result.category.value, result.urgency.value,
                     draft.status if draft else "-"))
        print(f"== {ticket.id} — {ticket.subject} "
              f"({ticket.customer}, {ticket.channel})")
        print(f"   category: {result.category.value} "
              f"(confidence {result.category_confidence:.2f}; "
              f"signals: {', '.join(result.category_signals) or 'none'})")
        print(f"   urgency:  {result.urgency.value} "
              f"({'; '.join(result.urgency_reasons)})")
        if result.draft is not None:
            print(f"   draft [{draft.status if draft else 'pending'}]:")
            for line in result.draft.text.splitlines():
                print(f"     {line}")
        print()

    print(f"{'Ticket':<8} {'Category':<10} {'Urgency':<8} {'Draft':<9}")
    print("-" * 38)
    for ticket_id, category, urgency, status in rows:
        print(f"{ticket_id:<8} {category:<10} {urgency:<8} {status:<9}")
    print()
    print(f"Triaged {len(rows)} ticket(s). Audit log: {audit_path}")
    print("Review a draft with: "
          "python -m triage_agent review approve|edit|reject|send <id>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
