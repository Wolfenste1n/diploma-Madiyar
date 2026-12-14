"""Client for a hosted model behind the common /v1/chat/completions HTTP API.

Used only by the evaluation harness as the reference R1 (docs/09). It must
never receive real customer data: the harness refuses datasets marked "real",
and the production container does not import this module.
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from leadagent.llm.base import ChatMessage, LLMResult


class ReferenceClient:
    def __init__(self, base_url: str, api_key: str, model: str, *, temperature: float = 0.2,
                 http: httpx.AsyncClient | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.temperature = temperature
        self.name = f"reference:{model}"
        self._http = http or httpx.AsyncClient(timeout=None)

    async def generate(
        self, messages: list[ChatMessage], schema: dict[str, Any] | None, timeout_s: float
    ) -> LLMResult:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": self.temperature,
        }
        if schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "lead_turn", "schema": schema},
            }
        started = time.perf_counter()
        try:
            resp = await self._http.post(
                f"{self.base_url}/chat/completions",
                json=body,
                headers={"Authorization": f"Bearer {self.api_key}"},
                timeout=timeout_s,
            )
        except httpx.TimeoutException:
            return LLMResult(model=self.model, error="timeout")
        except httpx.HTTPError as exc:
            return LLMResult(model=self.model, error=f"connection: {exc.__class__.__name__}")
        latency = int((time.perf_counter() - started) * 1000)
        if resp.status_code != 200:
            return LLMResult(model=self.model, error=f"http {resp.status_code}", latency_ms=latency)
        data = resp.json()
        usage = data.get("usage") or {}
        return LLMResult(
            text=data["choices"][0]["message"].get("content") or "",
            model=data.get("model", self.model),
            latency_ms=latency,
            tokens_in=int(usage.get("prompt_tokens") or 0),
            tokens_out=int(usage.get("completion_tokens") or 0),
        )

    async def health(self) -> dict[str, Any]:
        return {"status": "ok", "model": self.model}
