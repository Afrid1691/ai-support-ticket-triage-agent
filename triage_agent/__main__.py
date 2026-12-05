"""CLI: triage the synthetic sample tickets in demo mode.

Usage:
    python -m triage_agent --demo              # all 15 sample tickets
    python -m triage_agent --demo --ticket T-1007   # one ticket
    python -m triage_agent --demo --audit path/to/log.jsonl

Demo mode runs fully offline with the deterministic rule-based
classifier — no API key needed. Every decision is appended to the
audit log (default: audit_log.jsonl next to the repo root).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .audit import AuditLog
from .graph import run_triage
from .samples import get_sample_ticket, load_sample_tickets

DEFAULT_AUDIT_PATH = Path(__file__).resolve().parent.parent / "audit_log.jsonl"


def _print_result(result) -> None:
    print(f"{result.ticket_id}  [{result.category.value}]  "
          f"{result.urgency.value}  (confidence "
          f"{result.category_confidence:.2f})")
    print(f"  signals: {', '.join(result.category_signals) or 'none'}")
    print(f"  urgency: {'; '.join(result.urgency_reasons)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="AI Support Ticket Triage Agent (demo mode)")
    parser.add_argument("--demo", action="store_true",
                        help="run the offline demo pipeline")
    parser.add_argument("--ticket", default=None,
                        help="triage one sample ticket by id, e.g. T-1007")
    parser.add_argument("--audit", default=None,
                        help="audit log path (default: audit_log.jsonl)")
    args = parser.parse_args(argv)

    if not args.demo:
        parser.print_help()
        print("\nDemo mode is the only mode in day 1 — pass --demo.")
        return 2

    audit_path = args.audit or os.environ.get("TRIAGE_AUDIT_PATH") \
        or str(DEFAULT_AUDIT_PATH)
    audit = AuditLog(audit_path)

    tickets = ([get_sample_ticket(args.ticket)] if args.ticket
               else load_sample_tickets())
    for ticket in tickets:
        result = run_triage(ticket, audit=audit)
        print(f"{ticket.subject}")
        _print_result(result)
        print()
    print(f"Triaged {len(tickets)} ticket(s). "
          f"Audit log: {audit_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
