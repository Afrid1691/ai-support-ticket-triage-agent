"""FastAPI service wiring the full triage pipeline end to end.

Endpoints:

- ``GET /health`` — liveness check.
- ``GET /tickets`` — the synthetic sample tickets.
- ``GET /tickets/{ticket_id}`` — one ticket plus its triage result
  and drafted reply (triaged on demand, draft stored for review).
- ``GET /tickets/{ticket_id}/triage`` — the triage result + draft
  for one ticket.
- ``GET /drafts`` — every draft in the review queue, pending first.
- ``POST /tickets/{ticket_id}/draft/approve`` — approve a draft.
- ``POST /tickets/{ticket_id}/draft/edit`` — edit a pending draft.
- ``POST /tickets/{ticket_id}/draft/reject`` — reject a pending draft.
- ``POST /tickets/{ticket_id}/draft/send`` — mark an approved draft
  as sent (demo only: no email is delivered).

Nothing is marked sent without an approve action first. Every draft
and every human decision is written to the append-only audit log.

Run it with::

    uvicorn triage_agent.api:app --reload
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .audit import AuditLog
from .graph import run_triage
from .models import Ticket
from .review import ReviewError, ReviewStore
from .samples import get_sample_ticket, load_sample_tickets

DEFAULT_AUDIT_PATH = Path(__file__).resolve().parent.parent / "audit_log.jsonl"
DEFAULT_STATE_PATH = Path(__file__).resolve().parent.parent / "review_state.json"


class EditDraftRequest(BaseModel):
    """New text for a pending draft."""

    text: str = Field(..., min_length=1)


class RejectDraftRequest(BaseModel):
    """Why a draft was rejected."""

    reason: str = ""


class ActorRequest(BaseModel):
    """Who is making the decision (defaults to "human")."""

    actor: str = "human"


def create_app(audit_path: Path | str | None = None,
               state_path: Path | str | None = None) -> FastAPI:
    """Build the app with its own audit log and review store."""
    audit = AuditLog(audit_path or os.environ.get("TRIAGE_AUDIT_PATH")
                     or str(DEFAULT_AUDIT_PATH))
    store = ReviewStore(state_path or os.environ.get("TRIAGE_STATE_PATH")
                        or str(DEFAULT_STATE_PATH), audit=audit)

    app = FastAPI(title="AI Support Ticket Triage Agent",
                  description="Classify, score urgency, draft replies — "
                              "with a human approve/edit/reject step "
                              "before anything is sent.")

    def _get_ticket_or_404(ticket_id: str) -> Ticket:
        try:
            return get_sample_ticket(ticket_id)
        except KeyError:
            raise HTTPException(status_code=404,
                                detail=f"no ticket {ticket_id!r}")

    def _triage(ticket: Ticket) -> dict:
        result = run_triage(ticket, audit=audit)
        if store.get(ticket.id) is None and result.draft is not None:
            store.add(result.draft)
        draft = store.get(ticket.id)
        payload = result.to_dict()
        payload["draft"] = draft.to_dict() if draft else None
        return payload

    def _require_draft(ticket_id: str):
        draft = store.get(ticket_id)
        if draft is None:
            raise HTTPException(
                status_code=404,
                detail=f"no draft for ticket {ticket_id!r}; "
                       f"triage it first via GET /tickets/{ticket_id}")
        return draft

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "demo": True}

    @app.get("/tickets")
    def list_tickets() -> list[dict]:
        return [t.to_dict() for t in load_sample_tickets()]

    @app.get("/tickets/{ticket_id}")
    def get_ticket(ticket_id: str) -> dict:
        ticket = _get_ticket_or_404(ticket_id)
        return {"ticket": ticket.to_dict(), "triage": _triage(ticket)}

    @app.get("/tickets/{ticket_id}/triage")
    def get_triage(ticket_id: str) -> dict:
        return _triage(_get_ticket_or_404(ticket_id))

    @app.get("/drafts")
    def list_drafts() -> list[dict]:
        return [d.to_dict() for d in store.list_all()]

    @app.post("/tickets/{ticket_id}/draft/approve")
    def approve_draft(ticket_id: str, body: ActorRequest) -> dict:
        _require_draft(ticket_id)
        try:
            return store.approve(ticket_id, actor=body.actor).to_dict()
        except ReviewError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    @app.post("/tickets/{ticket_id}/draft/edit")
    def edit_draft(ticket_id: str, body: EditDraftRequest) -> dict:
        _require_draft(ticket_id)
        try:
            return store.edit(ticket_id, body.text).to_dict()
        except ReviewError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    @app.post("/tickets/{ticket_id}/draft/reject")
    def reject_draft(ticket_id: str, body: RejectDraftRequest) -> dict:
        _require_draft(ticket_id)
        try:
            return store.reject(ticket_id, reason=body.reason).to_dict()
        except ReviewError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    @app.post("/tickets/{ticket_id}/draft/send")
    def send_draft(ticket_id: str, body: ActorRequest) -> dict:
        _require_draft(ticket_id)
        try:
            return store.send(ticket_id, actor=body.actor).to_dict()
        except ReviewError as exc:
            raise HTTPException(status_code=409, detail=str(exc))

    return app


app = create_app()
