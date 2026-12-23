"""CRM adapter interface and the lead card sent to the CRM."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class LeadCard:
    key: str                      # stable id: channel + chat id + conversation
    title: str
    qualification: str
    name: str | None = None
    phone: str | None = None
    city: str | None = None
    summary: str = ""
    missing: list[str] = field(default_factory=list)
    source: str = ""              # "telegram" | "whatsapp" | ...
    chat_link: str | None = None
    transcript: str = ""
    fields: dict[str, Any] = field(default_factory=dict)
    stage: str = ""               # dialogue state (New, Collecting, Handoff, Done, ...) for CRM status mapping
    track: bool = False           # compare the CRM card with `fingerprint` before writing and refresh it after
    fingerprint: str | None = None


class CRMError(RuntimeError):
    def __init__(self, message: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


class CRMTakenByManager(CRMError):
    """A person has changed the card in the CRM since the agent's last write: the agent leaves it alone."""

    def __init__(self, crm_id: str) -> None:
        super().__init__(f"card {crm_id} was changed by a person", retryable=False)
        self.crm_id = crm_id


class CRMAdapter(Protocol):
    name: str

    async def upsert_lead(self, card: LeadCard, crm_lead_id: str | None = None) -> str:
        """Create or update the lead and return its id in the CRM."""
        ...

    async def notify_manager(self, text: str, crm_lead_id: str | None = None) -> None: ...

    async def health(self) -> dict[str, Any]: ...
