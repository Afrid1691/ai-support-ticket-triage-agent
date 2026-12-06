"""Tests for the CLI demo + review commands."""

import json
from pathlib import Path

import pytest

from triage_agent.__main__ import main


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    monkeypatch.setenv("TRIAGE_AUDIT_PATH", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("TRIAGE_STATE_PATH", str(tmp_path / "review.json"))
    return tmp_path


def test_demo_triages_all_samples(capsys, isolated_env):
    assert main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "Triaged 15 ticket(s)" in out
    assert "draft [pending]" in out


def test_demo_single_ticket(capsys, isolated_env):
    assert main(["demo", "--ticket", "T-1007"]) == 0
    out = capsys.readouterr().out
    assert "T-1007" in out
    assert "Triaged 1 ticket(s)" in out


def test_legacy_demo_flag_still_works(capsys, isolated_env):
    assert main(["--demo", "--ticket", "T-1001"]) == 0
    assert "Triaged 1 ticket(s)" in capsys.readouterr().out


def test_no_args_prints_help(capsys, isolated_env):
    assert main([]) == 2


def test_review_list_empty(capsys, isolated_env):
    assert main(["review", "list"]) == 0
    assert "No drafts yet" in capsys.readouterr().out


def test_review_approve_then_send(capsys, isolated_env):
    assert main(["review", "approve", "T-1001"]) == 0
    assert "approved" in capsys.readouterr().out
    assert main(["review", "send", "T-1001"]) == 0
    assert "marked sent" in capsys.readouterr().out
    state = json.loads((isolated_env / "review.json").read_text())
    assert state[0]["status"] == "sent"


def test_review_send_before_approve_fails(capsys, isolated_env):
    assert main(["review", "send", "T-1001"]) == 1
    assert "cannot move draft" in capsys.readouterr().err


def test_review_edit_and_reject(capsys, isolated_env):
    assert main(["review", "edit", "T-1003",
                 "--text", "Hi Priya,\n\nCustom reply."]) == 0
    assert main(["review", "reject", "T-1008",
                 "--reason", "Too generic"]) == 0
    state = json.loads((isolated_env / "review.json").read_text())
    by_id = {d["ticket_id"]: d for d in state}
    assert by_id["T-1003"]["edited"] is True
    assert by_id["T-1008"]["status"] == "rejected"
    assert by_id["T-1008"]["decision_reason"] == "Too generic"


def test_review_unknown_ticket_fails(capsys, isolated_env):
    assert main(["review", "approve", "T-9999"]) == 1
    assert "no sample ticket" in capsys.readouterr().err


def test_review_decisions_are_audit_logged(isolated_env):
    main(["review", "approve", "T-1001"])
    main(["review", "reject", "T-1002", "--reason", "nope"])
    events = [json.loads(line)["event_type"]
              for line in Path(isolated_env / "audit.jsonl").read_text().splitlines()]
    assert "draft_approved" in events
    assert "draft_rejected" in events
    # Triage ran first for each ticket: classify, urgency, draft.
    assert events.count("draft_created") == 2
