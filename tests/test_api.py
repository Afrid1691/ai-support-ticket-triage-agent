"""Tests for the FastAPI service."""

import pytest
from fastapi.testclient import TestClient

from triage_agent.api import create_app


@pytest.fixture()
def client(tmp_path):
    app = create_app(audit_path=tmp_path / "audit.jsonl",
                     state_path=tmp_path / "review.json")
    return TestClient(app)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "demo": True}


def test_list_tickets_returns_all_samples(client):
    response = client.get("/tickets")
    assert response.status_code == 200
    tickets = response.json()
    assert len(tickets) == 15
    assert {t["id"] for t in tickets} == {f"T-{1000 + n}" for n in range(1, 16)}


def test_get_ticket_triages_and_drafts(client):
    response = client.get("/tickets/T-1001")
    assert response.status_code == 200
    body = response.json()
    assert body["ticket"]["id"] == "T-1001"
    triage = body["triage"]
    assert triage["category"] == "billing"
    assert triage["urgency"] == "P2"
    assert triage["draft"]["status"] == "pending"
    assert "refund" in triage["draft"]["text"].lower()


def test_get_unknown_ticket_404s(client):
    assert client.get("/tickets/T-9999").status_code == 404


def test_triage_endpoint_returns_draft(client):
    response = client.get("/tickets/T-1002/triage")
    assert response.status_code == 200
    body = response.json()
    assert body["category"] == "technical"
    assert body["urgency"] == "P1"
    assert body["draft"] is not None
    assert body["draft"]["status"] == "pending"


def test_drafts_list_is_empty_before_any_triage(client):
    assert client.get("/drafts").json() == []


def test_approve_flow_end_to_end(client):
    client.get("/tickets/T-1001")  # triage + draft
    response = client.post("/tickets/T-1001/draft/approve", json={})
    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    # Approved drafts can be sent; nothing is sent before approve.
    response = client.post("/tickets/T-1001/draft/send", json={})
    assert response.status_code == 200
    assert response.json()["status"] == "sent"


def test_send_before_approve_is_rejected(client):
    client.get("/tickets/T-1001")
    response = client.post("/tickets/T-1001/draft/send", json={})
    assert response.status_code == 409


def test_edit_then_approve(client):
    client.get("/tickets/T-1003")
    response = client.post("/tickets/T-1003/draft/edit",
                           json={"text": "Hi Priya,\n\nCustom reply."})
    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    assert response.json()["edited"] is True
    assert response.json()["text"] == "Hi Priya,\n\nCustom reply."
    response = client.post("/tickets/T-1003/draft/approve", json={})
    assert response.json()["status"] == "approved"


def test_reject_flow(client):
    client.get("/tickets/T-1008")
    response = client.post("/tickets/T-1008/draft/reject",
                           json={"reason": "Too generic"})
    assert response.status_code == 200
    assert response.json()["status"] == "rejected"
    assert response.json()["decision_reason"] == "Too generic"
    # A rejected draft cannot be approved or sent.
    assert client.post("/tickets/T-1008/draft/approve", json={}).status_code == 409
    assert client.post("/tickets/T-1008/draft/send", json={}).status_code == 409


def test_review_without_a_draft_404s(client):
    assert client.post("/tickets/T-1001/draft/approve", json={}).status_code == 404
    assert client.post("/tickets/T-1001/draft/edit",
                       json={"text": "x"}).status_code == 404


def test_empty_edit_is_rejected_by_validation(client):
    client.get("/tickets/T-1001")
    response = client.post("/tickets/T-1001/draft/edit", json={"text": ""})
    assert response.status_code == 422


def test_drafts_list_shows_pending_first(client):
    client.get("/tickets/T-1001")
    client.get("/tickets/T-1002")
    client.post("/tickets/T-1001/draft/approve", json={})
    drafts = client.get("/drafts").json()
    assert [d["ticket_id"] for d in drafts] == ["T-1002", "T-1001"]
