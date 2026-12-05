"""Tests for the append-only audit log."""

import json

from triage_agent.audit import AuditLog


def test_empty_log_reads_as_empty_list(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    assert log.read_all() == []
    assert len(log) == 0


def test_appended_entries_read_back_in_order(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    log.append("classified", "T-1", {"category": "billing"})
    log.append("urgency_scored", "T-1", {"urgency": "P2"})
    entries = log.read_all()
    assert [e["event_type"] for e in entries] == [
        "classified", "urgency_scored"]
    assert entries[0]["payload"]["category"] == "billing"
    assert entries[1]["payload"]["urgency"] == "P2"


def test_entries_carry_ids_timestamps_and_actor(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    entry = log.append("classified", "T-1", actor="system")
    assert entry["event_id"]
    assert entry["timestamp"]
    assert entry["actor"] == "system"
    assert entry["ticket_id"] == "T-1"


def test_append_never_truncates_existing_entries(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path)
    log.append("classified", "T-1")
    first_bytes = path.read_bytes()
    log.append("classified", "T-2")
    assert path.read_bytes().startswith(first_bytes)
    assert len(log) == 2


def test_for_ticket_filters_by_ticket(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    log.append("classified", "T-1")
    log.append("classified", "T-2")
    log.append("urgency_scored", "T-1")
    assert len(log.for_ticket("T-1")) == 2
    assert len(log.for_ticket("T-2")) == 1


def test_log_file_is_valid_jsonl(tmp_path):
    path = tmp_path / "audit.jsonl"
    log = AuditLog(path)
    log.append("classified", "T-1", {"category": "billing"})
    for line in path.read_text().splitlines():
        assert json.loads(line)["event_type"] == "classified"
