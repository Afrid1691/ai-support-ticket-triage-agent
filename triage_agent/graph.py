"""LangGraph pipeline: classify, score urgency, draft a reply.

    START ──> classify ──> urgency ──> draft ──> END

Both the classifier and the urgency scorer are deterministic in demo
mode: plain rule-based functions (see classifier.py), so a ticket
always triages the same way. The draft node fills a template from the
built-in knowledge base (see knowledge_base.py) — also deterministic,
no model call. The live-LLM path is stubbed behind
``TRIAGE_USE_LIVE_LLM`` and off by default.

Each node writes its decision to the append-only audit log when one
is supplied, so the full history of a ticket is reconstructable. A
draft is only ever a draft: it is held for a human approve / edit /
reject step (see review.py) and is never sent by the pipeline.
"""

from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .audit import AuditLog
from .classifier import classify_ticket, score_urgency
from .knowledge_base import draft_reply
from .models import Category, DraftReply, Ticket, TriageResult, Urgency


class TriageState(TypedDict, total=False):
    """State carried through the triage graph for one ticket."""

    ticket: Ticket
    category: Category
    category_confidence: float
    category_signals: list[str]
    urgency: Urgency
    urgency_reasons: list[str]
    draft: DraftReply
    demo: bool


def _classify_node(audit: AuditLog | None):
    def node(state: TriageState) -> dict:
        ticket = state["ticket"]
        category, confidence, signals = classify_ticket(ticket)
        if audit is not None:
            audit.append("classified", ticket.id, {
                "category": category.value,
                "confidence": confidence,
                "signals": signals,
            })
        return {
            "category": category,
            "category_confidence": confidence,
            "category_signals": signals,
        }

    return node


def _urgency_node(audit: AuditLog | None):
    def node(state: TriageState) -> dict:
        ticket = state["ticket"]
        urgency, reasons = score_urgency(ticket, state["category"])
        if audit is not None:
            audit.append("urgency_scored", ticket.id, {
                "urgency": urgency.value,
                "reasons": reasons,
            })
        return {"urgency": urgency, "urgency_reasons": reasons}

    return node


def _draft_node(audit: AuditLog | None):
    def node(state: TriageState) -> dict:
        ticket = state["ticket"]
        text = draft_reply(ticket, state["category"], state["urgency"])
        draft = DraftReply(
            ticket_id=ticket.id,
            category=state["category"],
            urgency=state["urgency"],
            text=text,
        )
        if audit is not None:
            audit.append("draft_created", ticket.id, {
                "category": draft.category.value,
                "urgency": draft.urgency.value,
                "text": draft.text,
            })
        return {"draft": draft}

    return node


def build_graph(audit: AuditLog | None = None):
    """Compile the classify -> urgency -> draft graph."""
    builder = StateGraph(TriageState)
    builder.add_node("classify", _classify_node(audit))
    builder.add_node("urgency", _urgency_node(audit))
    builder.add_node("draft", _draft_node(audit))
    builder.add_edge(START, "classify")
    builder.add_edge("classify", "urgency")
    builder.add_edge("urgency", "draft")
    builder.add_edge("draft", END)
    return builder.compile()


def run_triage(ticket: Ticket,
               audit: AuditLog | None = None) -> TriageResult:
    """Run one ticket through the pipeline and return the result."""
    graph = build_graph(audit)
    result = graph.invoke({"ticket": ticket, "demo": True})
    return TriageResult(
        ticket_id=ticket.id,
        category=result["category"],
        category_confidence=result["category_confidence"],
        category_signals=result["category_signals"],
        urgency=result["urgency"],
        urgency_reasons=result["urgency_reasons"],
        demo=True,
        draft=result["draft"],
    )
