"""In-memory CRM for tests and demos. Optionally appends every change to a JSONL file."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from leadagent.crm.base import CRMError, LeadCard
from leadagent.timeutil import utcnow


class MockCRM:
    name = "mock"

    def __init__(self, log_path: str | None = None, fail_times: int = 0) -> None:
        self.leads: dict[str, dict[str, Any]] = {}
        self.by_key: dict[str, str] = {}
        self.notifications: list[str] = []
        self.calls = 0
        self.fail_times = fail_times
        self.log_path = Path(log_path) if log_path else None
        self._next_id = 1

    def _log(self, event: str, payload: dict[str, Any]) -> None:
        if not self.log_path:
            return
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"at": utcnow().isoformat(), "event": event, **payload}, ensure_ascii=False, default=str) + "\n")

    async def upsert_lead(self, card: LeadCard, crm_lead_id: str | None = None) -> str:
        self.calls += 1
        if self.fail_times > 0:
            self.fail_times -= 1
            raise CRMError("mock CRM is down")
        lead_id = crm_lead_id or self.by_key.get(card.key)
        if lead_id is None:
            lead_id = str(self._next_id)
            self._next_id += 1
            self.by_key[card.key] = lead_id
            self._log("lead_created", {"id": lead_id, **asdict(card)})
        else:
            self._log("lead_updated", {"id": lead_id, **asdict(card)})
        self.leads[lead_id] = asdict(card)
        return lead_id

    async def notify_manager(self, text: str, crm_lead_id: str | None = None) -> None:
        self.notifications.append(text)
        self._log("manager_notified", {"lead_id": crm_lead_id, "text": text})

    async def health(self) -> dict[str, Any]:
        return {"status": "ok", "adapter": "mock", "leads": len(self.leads)}
