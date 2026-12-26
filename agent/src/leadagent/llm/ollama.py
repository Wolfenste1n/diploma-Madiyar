"""Client for a local Ollama server.

Defaults are tuned for a 4 GB GPU (GTX 1650 Super): one request at a time, a
4k context, a short answer limit and the model kept in memory between requests.
"""

from __future__ import annotations

import contextlib
import time
from typing import Any

import httpx

from leadagent.llm.base import ChatMessage, LLMResult


class OllamaClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        temperature: float = 0.2,
        top_p: float = 0.9,
        num_ctx: int = 4096,
        num_predict: int = 384,
        keep_alive: str = "24h",
        think: bool | None = None,
        seed: int | None = 42,
        num_gpu: int | None = None,
        http: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.name = f"ollama:{model}"
        self.options: dict[str, Any] = {
            "temperature": temperature,
            "top_p": top_p,
            "num_ctx": num_ctx,
            "num_predict": num_predict,
        }
        if seed is not None:
            self.options["seed"] = seed
        if num_gpu is not None:
            # Layers on the GPU. Ollama estimates memory conservatively and keeps part of a 4B model on
            # the CPU of a 4 GB card; 99 puts all layers on the GPU (gemma3:4b fits on a GTX 1650 Super).
            self.options["num_gpu"] = num_gpu
        self.keep_alive = keep_alive
        self.think = think
        # No limit of connections: a request cancelled in the pause for quick messages may keep its place in the pool.
        self._http = http or httpx.AsyncClient(timeout=None, limits=httpx.Limits(max_connections=None))
        self._digest: str | None = None

    async def generate(
        self, messages: list[ChatMessage], schema: dict[str, Any] | None, timeout_s: float
    ) -> LLMResult:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "options": self.options,
            "keep_alive": self.keep_alive,
        }
        if schema is not None:
            body["format"] = schema
        if self.think is not None:
            body["think"] = self.think
        started = time.perf_counter()
        try:
            resp = await self._http.post(f"{self.base_url}/api/chat", json=body, timeout=timeout_s)
        except httpx.TimeoutException:
            return LLMResult(model=self.model, error="timeout", latency_ms=_ms(started))
        except httpx.HTTPError as exc:
            return LLMResult(model=self.model, error=f"connection: {exc.__class__.__name__}", latency_ms=_ms(started))
        latency = _ms(started)
        if resp.status_code != 200:
            return LLMResult(model=self.model, error=f"http {resp.status_code}: {resp.text[:200]}", latency_ms=latency)
        data = resp.json()
        if self._digest is None:
            with contextlib.suppress(Exception):  # every trace names the exact model, also before the first health check
                await self.model_digest()
        return LLMResult(
            text=(data.get("message") or {}).get("content", ""),
            model=data.get("model", self.model),
            digest=self._digest,
            latency_ms=latency,
            tokens_in=int(data.get("prompt_eval_count") or 0),
            tokens_out=int(data.get("eval_count") or 0),
            extra={
                "eval_duration_ns": data.get("eval_duration"),
                "load_duration_ns": data.get("load_duration"),
                "total_duration_ns": data.get("total_duration"),
            },
        )

    async def model_digest(self) -> str | None:
        """Digest of the installed model, from /api/tags."""
        resp = await self._http.get(f"{self.base_url}/api/tags", timeout=10)
        resp.raise_for_status()
        for item in resp.json().get("models", []):
            if item.get("name") == self.model or item.get("model") == self.model:
                self._digest = item.get("digest")
                return self._digest
        return None

    async def health(self) -> dict[str, Any]:
        try:
            digest = await self.model_digest()
        except Exception as exc:
            return {"status": "down", "error": exc.__class__.__name__}
        if digest is None:
            return {"status": "down", "error": f"model {self.model} is not pulled"}
        return {"status": "ok", "model": self.model, "digest": digest}

    async def warm_up(self) -> None:
        """Load the model into GPU memory so the first customer does not wait. The options must be the
        same as in generate(): with others Ollama loads the model again on the first message."""
        await self._http.post(
            f"{self.base_url}/api/generate",
            json={"model": self.model, "prompt": "", "keep_alive": self.keep_alive, "options": self.options},
            timeout=120,
        )

    async def close(self) -> None:
        await self._http.aclose()


def _ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)
