"""Append-only audit log.

Every classification, draft and human decision is recorded here as one
JSON object per line, newest last. The log is append-only by design:
entries are never edited or deleted, so the full history of a ticket
can always be reconstructed.

The file is plain JSONL, so it can be read with ``jq`` or any text
tool — no database needed for the demo.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path


class AuditLog:
    """A JSONL file that only ever grows."""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, event_type: str, ticket_id: str,
               payload: dict | None = None, actor: str = "system") -> dict:
        """Append one event and return the recorded entry."""
        entry = {
            "event_id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "ticket_id": ticket_id,
            "actor": actor,
            "payload": payload or {},
        }
        with open(self.path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
        return entry

    def read_all(self) -> list[dict]:
        """Read every entry, oldest first. Empty log reads as []."""
        if not self.path.exists():
            return []
        entries = []
        with open(self.path, encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    entries.append(json.loads(line))
        return entries

    def for_ticket(self, ticket_id: str) -> list[dict]:
        """All entries for one ticket, in the order they happened."""
        return [e for e in self.read_all() if e["ticket_id"] == ticket_id]

    def __len__(self) -> int:
        return len(self.read_all())
