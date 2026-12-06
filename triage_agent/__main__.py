"""CLI: triage the synthetic sample tickets in demo mode, and review drafts.

Usage:
    python -m triage_agent --demo              # all 15 sample tickets
    python -m triage_agent --demo --ticket T-1007   # one ticket
    python -m triage_agent --demo --audit path/to/log.jsonl

    python -m triage_agent review list
    python -m triage_agent review approve T-1001
    python -m triage_agent review edit T-1001 --text "New reply text"
    python -m triage_agent review reject T-1001 --reason "Wrong tone"
    python -m triage_agent review send T-1001

Demo mode runs fully offline with the deterministic rule-based
classifier — no API key needed. Every decision is appended to the
audit log (default: audit_log.jsonl next to the repo root). Review
decisions are stored in review_state.json; a draft is never sent
without an approve action first.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .audit import AuditLog
from .graph import run_triage
from .review import ReviewError, ReviewStore
from .samples import get_sample_ticket, load_sample_tickets

DEFAULT_AUDIT_PATH = Path(__file__).resolve().parent.parent / "audit_log.jsonl"
DEFAULT_STATE_PATH = Path(__file__).resolve().parent.parent / "review_state.json"


def _print_result(result) -> None:
    print(f"{result.ticket_id}  [{result.category.value}]  "
          f"{result.urgency.value}  (confidence "
          f"{result.category_confidence:.2f})")
    print(f"  signals: {', '.join(result.category_signals) or 'none'}")
    print(f"  urgency: {'; '.join(result.urgency_reasons)}")
    if result.draft is not None:
        print(f"  draft [{result.draft.status}]:")
        for line in result.draft.text.splitlines():
            print(f"    {line}")


def _audit_and_store(audit_path_override: str | None = None) \
        -> tuple[AuditLog, ReviewStore]:
    audit_path = audit_path_override \
        or os.environ.get("TRIAGE_AUDIT_PATH") or str(DEFAULT_AUDIT_PATH)
    state_path = os.environ.get("TRIAGE_STATE_PATH") or str(DEFAULT_STATE_PATH)
    audit = AuditLog(audit_path)
    return audit, ReviewStore(state_path, audit=audit)


def _ensure_draft(ticket_id: str, audit: AuditLog,
                  store: ReviewStore):
    """Triage the ticket if it has no draft yet, then return the draft."""
    draft = store.get(ticket_id)
    if draft is None:
        result = run_triage(get_sample_ticket(ticket_id), audit=audit)
        if result.draft is not None:
            store.add(result.draft)
        draft = result.draft
    return draft


def _cmd_demo(args) -> int:
    audit, store = _audit_and_store(getattr(args, "audit", None))
    audit_path = audit.path
    tickets = ([get_sample_ticket(args.ticket)] if args.ticket
               else load_sample_tickets())
    for ticket in tickets:
        result = run_triage(ticket, audit=audit)
        if result.draft is not None and store.get(ticket.id) is None:
            store.add(result.draft)
        print(f"{ticket.subject}")
        _print_result(result)
        print()
    print(f"Triaged {len(tickets)} ticket(s). "
          f"Audit log: {audit_path}")
    return 0


def _cmd_review(args) -> int:
    audit, store = _audit_and_store()
    if args.review_cmd == "list":
        drafts = store.list_all()
        if not drafts:
            print("No drafts yet — run `python -m triage_agent --demo` "
                  "first, or review a ticket directly.")
            return 0
        for draft in drafts:
            edited = " (edited)" if draft.edited else ""
            print(f"{draft.ticket_id}  [{draft.category.value}]  "
                  f"{draft.urgency.value}  {draft.status}{edited}")
        return 0

    ticket_id = args.ticket
    try:
        ticket = get_sample_ticket(ticket_id)
    except KeyError:
        print(f"error: no sample ticket with id {ticket_id!r}", file=sys.stderr)
        return 1
    draft = _ensure_draft(ticket_id, audit, store)
    if draft is None:
        print(f"error: could not draft a reply for {ticket_id}",
              file=sys.stderr)
        return 1

    try:
        if args.review_cmd == "approve":
            store.approve(ticket_id, actor=args.actor)
            print(f"{ticket_id}: draft approved — ready to send.")
        elif args.review_cmd == "edit":
            store.edit(ticket_id, args.text, actor=args.actor)
            print(f"{ticket_id}: draft edited (still pending review).")
        elif args.review_cmd == "reject":
            store.reject(ticket_id, reason=args.reason, actor=args.actor)
            print(f"{ticket_id}: draft rejected.")
        elif args.review_cmd == "send":
            store.send(ticket_id, actor=args.actor)
            print(f"{ticket_id}: draft marked sent.")
    except ReviewError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="AI Support Ticket Triage Agent (demo mode)")
    subparsers = parser.add_subparsers(dest="command")

    demo = subparsers.add_parser("demo", help="triage the sample tickets")
    demo.add_argument("--ticket", default=None,
                      help="triage one sample ticket by id, e.g. T-1007")
    demo.add_argument("--audit", default=None,
                      help="audit log path (default: audit_log.jsonl)")

    review = subparsers.add_parser(
        "review", help="approve / edit / reject a drafted reply")
    review_sub = review.add_subparsers(dest="review_cmd", required=True)
    review_sub.add_parser("list", help="list drafts and their status")
    for name in ("approve", "edit", "reject", "send"):
        cmd = review_sub.add_parser(name, help=f"{name} a draft")
        cmd.add_argument("ticket", help="ticket id, e.g. T-1001")
        cmd.add_argument("--actor", default="human",
                         help="who is making the decision")
        if name == "edit":
            cmd.add_argument("--text", required=True,
                             help="replacement reply text")
        if name == "reject":
            cmd.add_argument("--reason", default="",
                             help="why the draft was rejected")

    # Backwards-compatible: `python -m triage_agent --demo` still works.
    # Detect the legacy form before the subcommand parser runs, because
    # argparse would otherwise swallow `--ticket`'s value as the
    # subcommand positional.
    argv_list = list(argv) if argv is not None else sys.argv[1:]
    if "--demo" in argv_list and not {"demo", "review"} & set(argv_list):
        legacy = argparse.ArgumentParser(
            description="AI Support Ticket Triage Agent (demo mode)")
        legacy.add_argument("--demo", action="store_true",
                            help="run the offline demo pipeline")
        legacy.add_argument("--ticket", default=None)
        legacy.add_argument("--audit", default=None)
        return _cmd_demo(legacy.parse_args(argv_list))

    args, _unknown = parser.parse_known_args(argv)

    if args.command is None:
        parser.print_help()
        print("\nDemo mode is the only mode — try "
              "`python -m triage_agent demo` or `--demo`.")
        return 2
    if args.command == "demo":
        return _cmd_demo(args)
    return _cmd_review(args)


if __name__ == "__main__":
    sys.exit(main())
