"""Loads the synthetic sample tickets shipped with the project.

All tickets are fictional, written for the demo. No real customer data.
"""

from __future__ import annotations

import json
from pathlib import Path

from .models import Ticket

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SAMPLE_TICKETS_PATH = DATA_DIR / "sample_tickets.json"


def load_sample_tickets(path: Path | str = SAMPLE_TICKETS_PATH) -> list[Ticket]:
    """Load every ticket in the sample file, in file order."""
    with open(path, encoding="utf-8") as handle:
        raw = json.load(handle)
    return [Ticket.from_dict(item) for item in raw]


def get_sample_ticket(ticket_id: str,
                      path: Path | str = SAMPLE_TICKETS_PATH) -> Ticket:
    """Load one ticket by id, or raise KeyError when it is not there."""
    for ticket in load_sample_tickets(path):
        if ticket.id == ticket_id:
            return ticket
    raise KeyError(f"no sample ticket with id {ticket_id!r}")
