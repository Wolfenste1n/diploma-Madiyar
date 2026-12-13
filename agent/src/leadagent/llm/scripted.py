"""A client that returns prepared answers. Used in tests and in demos without a GPU."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from leadagent.llm.base import ChatMessage, LLMResult

Responder = Callable[[list[ChatMessage]], "str | dict[str, Any] | LLMResult"]


class ScriptedLLM:
    """Returns answers from a list (one per call) or from a function of the prompt."""

    def __init__(self, answers: list[Any] | None = None, responder: Responder | None = None,
                 model: str = "scripted") -> None:
        self.answers = list(answers or [])
        self.responder = responder
        self.calls: list[list[ChatMessage]] = []
        self.name = model
        self.model = model

    async def generate(
        self, messages: list[ChatMessage], schema: dict[str, Any] | None, timeout_s: float
    ) -> LLMResult:
        self.calls.append(messages)
        if self.responder is not None:
            answer: Any = self.responder(messages)
        elif self.answers:
            answer = self.answers.pop(0)
        else:
            answer = LLMResult(error="no scripted answer left", model=self.model)
        if isinstance(answer, LLMResult):
            answer.model = answer.model or self.model
            return answer
        if isinstance(answer, dict):
            answer = json.dumps(answer, ensure_ascii=False)
        return LLMResult(text=str(answer), model=self.model, latency_ms=1, tokens_in=10, tokens_out=10)

    async def health(self) -> dict[str, Any]:
        return {"status": "ok", "model": self.model}


def make_output(reply: str, confidence: float = 0.8, qualification: str = "WARM",
                understood: bool = True, needs_human: bool = False, **lead: str) -> dict[str, Any]:
    """Build a valid model answer for tests."""
    fields = {k: "" for k in ["intent", "product_category", "product_details", "quantity", "project_type",
                              "urgency", "fulfilment", "city", "budget", "name", "phone", "company"]}
    fields.update(lead)
    return {"reply": reply, "lead": fields, "qualification": qualification, "confidence": confidence,
            "understood": understood, "needs_human": needs_human}
