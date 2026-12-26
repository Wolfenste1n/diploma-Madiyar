"""Data that travel through one turn of the dialogue."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable
from dataclasses import dataclass, field
from typing import Any, Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from leadagent.core.lead_schema import (
    ModelOutput,
)
from leadagent.db.models import Contact, Conversation, Lead, Message
from leadagent.llm.base import LLMResult


@dataclass
class EngineOptions:
    """Switches used by the evaluation (baseline B2 and ablations A1/A2)."""

    use_retrieval: bool = True
    use_state_machine: bool = True
    use_validation: bool = True
    use_guardrails: bool = True
    use_schema: bool = True            # A2: False = no constrained JSON, the reply is parsed from free text
    llm_timeout_s: float = 30.0
    llm_retries: int = 1
    max_history: int = 6
    analysis: bool = False             # a short private analysis before the reply (JSON field "analysis")
    max_reply_chars: int = 700
    max_messages_per_hour: int = 0     # of one customer; 0 = no limit (evaluation)


@dataclass
class TurnResult:
    conversation_id: uuid.UUID | None = None
    state: str = ""
    reply: str | None = None
    ask_phone: bool = False
    choices: list[str] = field(default_factory=list)
    fields: dict[str, Any] = field(default_factory=dict)
    qualification: str = ""
    missing: list[str] = field(default_factory=list)
    handoff_reason: str | None = None
    flags: list[str] = field(default_factory=list)
    trace_id: uuid.UUID | None = None
    skipped: bool = False
    schema_valid_first_try: bool | None = None
    latency_ms: int = 0


@dataclass
class _LLMOutcome:
    output: ModelOutput | None
    result: LLMResult
    attempts: int
    error: str | None
    valid_first_try: bool


class QuietPause(Protocol):
    """The time in which the customer may still add something to his message (leadagent.core.service.Pause)."""

    async def over(self) -> None: ...

    async def during(self, work: Awaitable[Any]) -> Any: ...


@dataclass
class _Turn:
    s: AsyncSession
    msg: Message
    conv: Conversation
    contact: Contact
    lead: Lead
    history: list[tuple[str, str]]
    sync_reason: str | None = None
    forced_class: str | None = None
    class_cap: str | None = None
    disclosed: bool = False
    language: str = "ru"
    pause: QuietPause | None = None  # until it is over, nothing may leave the agent


@dataclass
class Said:
    """What the customer has said, as the rules read it."""

    text: str                  # this message
    fixed: str                 # the same with misspelt product words corrected
    texts: list[str]           # all his messages of the dialogue, this one last
    asked: str | None = None   # the field the agent has asked for
    phone: str | None = None   # a number found in this message
    correcting: bool = False   # he answers the summary with something other than yes
    pending: str | None = None # a handoff that waits until the message is read
    profile_name: str | None = None
