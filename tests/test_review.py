"""Tests for the human-in-the-loop review flow."""

import pytest

from triage_agent.audit import AuditLog
from triage_agent.models import Category, DraftReply, Urgency
from triage_agent.review import ReviewError, ReviewStore


def _draft(ticket_id: str = "T-1001") -> DraftReply:
    return DraftReply(ticket_id=ticket_id, category=Category.BILLING,
                      urgency=Urgency.P2, text="Hi Maya,\n\nRefund steps.")


def _store(tmp_path, with_audit: bool = True) -> ReviewStore:
    audit = AuditLog(tmp_path / "audit.jsonl") if with_audit else None
    return ReviewStore(tmp_path / "review.json", audit=audit)


def test_new_draft_starts_pending(tmp_path):
    store = _store(tmp_path)
    store.add(_draft())
    assert store.get("T-1001").status == "pending"


def test_approve_moves_pending_to_approved_and_logs_it(tmp_path):
    store = _store(tmp_path)
    store.add(_draft())
    approved = store.approve("T-1001", actor="afrid")
    assert approved.status == "approved"
    assert approved.decided_by == "afrid"
    assert approved.decided_at
    events = [e["event_type"] for e in store.audit.read_all()]
    assert events == ["draft_approved"]


def test_edit_keeps_draft_pending_and_flags_edited(tmp_path):
    store = _store(tmp_path)
    store.add(_draft())
    edited = store.edit("T-1001", "Hi Maya,\n\nNew text here.")
    assert edited.status == "pending"
    assert edited.edited is True
    assert edited.text == "Hi Maya,\n\nNew text here."
    events = [e["event_type"] for e in store.audit.read_all()]
    assert events == ["draft_edited"]


def test_edit_then_approve_works(tmp_path):
    store = _store(tmp_path)
    store.add(_draft())
    store.edit("T-1001", "Edited reply.")
    approved = store.approve("T-1001")
    assert approved.status == "approved"
    assert approved.edited is True


def test_reject_records_reason(tmp_path):
    store = _store(tmp_path)
    store.add(_draft())
    rejected = store.reject("T-1001", reason="Wrong tone")
    assert rejected.status == "rejected"
    assert rejected.decision_reason == "Wrong tone"
    events = [e["event_type"] for e in store.audit.read_all()]
    assert events == ["draft_rejected"]


def test_send_requires_approve_first(tmp_path):
    store = _store(tmp_path)
    store.add(_draft())
    with pytest.raises(ReviewError):
        store.send("T-1001")


def test_send_after_approve_marks_sent(tmp_path):
    store = _store(tmp_path)
    store.add(_draft())
    store.approve("T-1001")
    sent = store.send("T-1001")
    assert sent.status == "sent"
    assert sent.sent_at
    events = [e["event_type"] for e in store.audit.read_all()]
    assert events == ["draft_approved", "draft_sent"]


def test_cannot_approve_twice(tmp_path):
    store = _store(tmp_path)
    store.add(_draft())
    store.approve("T-1001")
    with pytest.raises(ReviewError):
        store.approve("T-1001")


def test_cannot_edit_after_approve(tmp_path):
    store = _store(tmp_path)
    store.add(_draft())
    store.approve("T-1001")
    with pytest.raises(ReviewError):
        store.edit("T-1001", "Too late.")


def test_cannot_reject_after_send(tmp_path):
    store = _store(tmp_path)
    store.add(_draft())
    store.approve("T-1001")
    store.send("T-1001")
    with pytest.raises(ReviewError):
        store.reject("T-1001")


def test_unknown_ticket_raises(tmp_path):
    store = _store(tmp_path)
    with pytest.raises(ReviewError):
        store.approve("T-9999")


def test_empty_edit_rejected(tmp_path):
    store = _store(tmp_path)
    store.add(_draft())
    with pytest.raises(ReviewError):
        store.edit("T-1001", "   ")


def test_store_persists_across_instances(tmp_path):
    store = _store(tmp_path)
    store.add(_draft())
    store.approve("T-1001")
    reloaded = ReviewStore(tmp_path / "review.json")
    assert reloaded.get("T-1001").status == "approved"


def test_list_all_puts_pending_first(tmp_path):
    store = _store(tmp_path)
    store.add(_draft("T-1002"))
    store.add(_draft("T-1001"))
    store.approve("T-1001")
    ids = [d.ticket_id for d in store.list_all()]
    assert ids == ["T-1002", "T-1001"]


def test_store_works_without_an_audit_log(tmp_path):
    store = _store(tmp_path, with_audit=False)
    store.add(_draft())
    assert store.approve("T-1001").status == "approved"
