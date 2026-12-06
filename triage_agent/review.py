"""Human-in-the-loop review of drafted replies.

A draft is never sent by the pipeline. It sits in ``pending`` until a
human does one of:

- ``approve`` — the draft is approved for sending.
- ``edit`` — the draft text is changed; it stays pending, flagged as
  edited, until it is approved or rejected.
- ``reject`` — the draft is dropped, with a reason.
- ``send`` — marks an *approved* draft as sent. This is the only way
  a draft reaches ``sent``; calling it on a pending or rejected draft
  raises.

Every decision is written to the append-only audit log, so the full
history of a draft — who decided what, and when — is reconstructable.
Drafts are persisted as JSON in a small state file so the CLI and the
API share the same review queue.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .audit import AuditLog
from .models import DraftReply

VALID_TRANSITIONS = {
    "pending": {"approved", "rejected"},
    "approved": {"sent"},
    "rejected": set(),
    "sent": set(),
}


class ReviewError(ValueError):
    """Raised when a review action is not allowed for a draft's state."""


class ReviewStore:
    """The review queue: drafts keyed by ticket id, persisted as JSON."""

    def __init__(self, path: Path | str,
                 audit: AuditLog | None = None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.audit = audit
        self._drafts: dict[str, DraftReply] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        with open(self.path, encoding="utf-8") as handle:
            raw = json.load(handle)
        self._drafts = {item["ticket_id"]: DraftReply.from_dict(item)
                        for item in raw}

    def _save(self) -> None:
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump([d.to_dict() for d in self._drafts.values()],
                      handle, indent=2)

    def _record(self, event_type: str, draft: DraftReply,
                payload: dict | None = None, actor: str = "human") -> None:
        if self.audit is not None:
            self.audit.append(event_type, draft.ticket_id,
                              payload or {}, actor=actor)

    def add(self, draft: DraftReply) -> DraftReply:
        """Store a fresh draft (pending). Overwrites any existing one."""
        self._drafts[draft.ticket_id] = draft
        self._save()
        return draft

    def get(self, ticket_id: str) -> DraftReply | None:
        return self._drafts.get(ticket_id)

    def list_all(self) -> list[DraftReply]:
        """All drafts, pending first, then the rest in ticket order."""
        order = {"pending": 0, "approved": 1, "rejected": 2, "sent": 3}
        return sorted(self._drafts.values(),
                      key=lambda d: (order[d.status], d.ticket_id))

    def _require(self, ticket_id: str) -> DraftReply:
        draft = self.get(ticket_id)
        if draft is None:
            raise ReviewError(f"no draft for ticket {ticket_id!r}")
        return draft

    def _transition(self, draft: DraftReply, new_status: str) -> None:
        allowed = VALID_TRANSITIONS[draft.status]
        if new_status not in allowed:
            raise ReviewError(
                f"cannot move draft {draft.ticket_id} from "
                f"{draft.status!r} to {new_status!r} "
                f"(allowed: {sorted(allowed) or 'none'})")

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def approve(self, ticket_id: str, actor: str = "human") -> DraftReply:
        """Approve a pending draft for sending."""
        draft = self._require(ticket_id)
        self._transition(draft, "approved")
        draft.status = "approved"
        draft.decided_by = actor
        draft.decided_at = self._now()
        self._save()
        self._record("draft_approved", draft,
                     {"status": "approved"}, actor=actor)
        return draft

    def edit(self, ticket_id: str, text: str,
             actor: str = "human") -> DraftReply:
        """Replace a pending draft's text. It stays pending."""
        draft = self._require(ticket_id)
        if draft.status != "pending":
            raise ReviewError(
                f"cannot edit draft {draft.ticket_id} while it is "
                f"{draft.status!r}; only pending drafts can be edited")
        if not text.strip():
            raise ReviewError("edited draft text must not be empty")
        draft.text = text
        draft.edited = True
        self._save()
        self._record("draft_edited", draft,
                     {"text": text}, actor=actor)
        return draft

    def reject(self, ticket_id: str, reason: str = "",
               actor: str = "human") -> DraftReply:
        """Reject a pending draft, with an optional reason."""
        draft = self._require(ticket_id)
        self._transition(draft, "rejected")
        draft.status = "rejected"
        draft.decision_reason = reason
        draft.decided_by = actor
        draft.decided_at = self._now()
        self._save()
        self._record("draft_rejected", draft,
                     {"reason": reason}, actor=actor)
        return draft

    def send(self, ticket_id: str, actor: str = "human") -> DraftReply:
        """Mark an approved draft as sent.

        In this demo the "send" is only a status change — no email is
        actually delivered. The gate is the point: a draft can only
        reach ``sent`` after a human approved it.
        """
        draft = self._require(ticket_id)
        self._transition(draft, "sent")
        draft.status = "sent"
        draft.sent_at = self._now()
        self._save()
        self._record("draft_sent", draft,
                     {"text": draft.text}, actor=actor)
        return draft
