"""LangGraph pipeline v1: classify, then score urgency.

    START ──> classify ──> urgency ──> END

Both nodes are deterministic in demo mode: the classifier and the
urgency scorer are plain rule-based functions (see classifier.py), so
a ticket always triages the same way. The live-LLM path is stubbed
behind ``TRIAGE_USE_LIVE_LLM`` and off by default.

Each node writes its decision to the append-only audit log when one
is supplied, so the full history of a ticket is reconstructable.
"""

from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from .audit import AuditLog
from .classifier import classify_ticket, score_urgency
from .models import Category, Ticket, TriageResult, Urgency


class TriageState(TypedDict, total=False):
    """State carried through the triage graph for one ticket."""

    ticket: Ticket
    category: Category
    category_confidence: float
    category_signals: list[str]
    urgency: Urgency
    urgency_reasons: list[str]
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


def build_graph(audit: AuditLog | None = None):
    """Compile the classify -> urgency graph."""
    builder = StateGraph(TriageState)
    builder.add_node("classify", _classify_node(audit))
    builder.add_node("urgency", _urgency_node(audit))
    builder.add_edge(START, "classify")
    builder.add_edge("classify", "urgency")
    builder.add_edge("urgency", END)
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
    )
