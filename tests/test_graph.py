"""Tests for the LangGraph triage pipeline (classify -> urgency)."""

from triage_agent.audit import AuditLog
from triage_agent.graph import build_graph, run_triage
from triage_agent.models import Category, Ticket, Urgency
from triage_agent.samples import get_sample_ticket, load_sample_tickets


def _ticket(subject: str, body: str) -> Ticket:
    return Ticket(id="T-X", subject=subject, body=body, customer="Test")


def test_pipeline_classifies_and_scores():
    result = run_triage(_ticket(
        "Charged twice",
        "I was charged twice for my subscription, please refund."))
    assert result.category == Category.BILLING
    assert result.urgency == Urgency.P2
    assert result.demo is True


def test_pipeline_writes_both_decisions_to_audit_log(tmp_path):
    audit = AuditLog(tmp_path / "audit.jsonl")
    run_triage(_ticket("App crashes",
                       "The app crashes every time I open Settings."),
               audit=audit)
    events = [e["event_type"] for e in audit.read_all()]
    assert events == ["classified", "urgency_scored", "draft_created"]


def test_pipeline_runs_without_an_audit_log():
    result = run_triage(_ticket("Hello", "Just saying hello."))
    assert result.category == Category.GENERAL
    assert result.urgency == Urgency.P4


def test_graph_nodes_run_in_order():
    graph = build_graph()
    result = graph.invoke({"ticket": _ticket(
        "Package stuck", "My package tracking says in transit.")})
    assert result["category"] == Category.SHIPPING
    assert "urgency" in result


def test_all_sample_tickets_triage_without_error(tmp_path):
    audit = AuditLog(tmp_path / "audit.jsonl")
    results = [run_triage(t, audit=audit) for t in load_sample_tickets()]
    assert len(results) == 15
    # Every ticket gets a category, an urgency, a draft and three
    # audit entries.
    assert len(audit) == 45
    assert all(r.draft is not None for r in results)
    assert {r.category for r in results} >= {
        Category.BILLING, Category.TECHNICAL, Category.ACCOUNT,
        Category.SHIPPING, Category.GENERAL}


def test_checkout_outage_sample_is_p1():
    result = run_triage(get_sample_ticket("T-1002"))
    assert result.category == Category.TECHNICAL
    assert result.urgency == Urgency.P1


def test_data_loss_sample_is_p1():
    result = run_triage(get_sample_ticket("T-1013"))
    assert result.urgency == Urgency.P1


def test_feature_request_sample_is_p4_general():
    result = run_triage(get_sample_ticket("T-1008"))
    assert result.category == Category.GENERAL
    assert result.urgency == Urgency.P4
