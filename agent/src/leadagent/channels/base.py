"""Channel-independent message types and the sender interface."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol


@dataclass
class InboundMessage:
    channel: str            # "telegram" | "whatsapp" | "test"
    chat_id: str
    message_id: str
    text: str = ""
    kind: str = "text"      # "text" | "contact" | "unsupported"
    name: str | None = None
    phone: str | None = None
    sent_at: datetime | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class OutboundMessage:
    chat_id: str
    text: str
    ask_phone: bool = False
    choices: list[str] = field(default_factory=list)  # answers offered as buttons; the customer may still write anything


class ChannelSender(Protocol):
    channel: str

    async def send(self, msg: OutboundMessage) -> str | None:
        """Send a message and return its id in the channel, if known."""
        ...

    async def typing(self, chat_id: str, reply_to: str | None = None) -> None: ...


class CollectingSender:
    """Keeps sent messages in memory. Used by /chat, the demo page and tests."""

    def __init__(self, channel: str = "test") -> None:
        self.channel = channel
        self.sent: list[OutboundMessage] = []

    async def send(self, msg: OutboundMessage) -> str | None:
        self.sent.append(msg)
        return f"{self.channel}-out-{uuid.uuid4().hex}"

    async def typing(self, chat_id: str, reply_to: str | None = None) -> None:
        return None

    def last_for(self, chat_id: str) -> OutboundMessage | None:
        for msg in reversed(self.sent):
            if msg.chat_id == chat_id:
                return msg
        return None
