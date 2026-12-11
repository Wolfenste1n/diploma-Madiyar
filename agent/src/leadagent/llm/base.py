"""Common interface for language model clients."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ChatMessage:
    role: str  # "system" | "user" | "assistant"
    content: str


@dataclass
class LLMResult:
    text: str = ""
    model: str = ""
    digest: str | None = None
    latency_ms: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    error: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.error is None and bool(self.text)


class LLMClient(Protocol):
    name: str

    async def generate(
        self, messages: list[ChatMessage], schema: dict[str, Any] | None, timeout_s: float
    ) -> LLMResult: ...

    async def health(self) -> dict[str, Any]: ...
