"""Text embeddings.

OllamaEmbedder calls bge-m3 through Ollama. With `on_cpu=True` the embedding
model runs on the CPU (num_gpu=0), so the 4 GB GPU stays free for the chat
model. A short query takes a fraction of a second on a 6-core CPU.

HashEmbedder is a deterministic stand-in for tests; it needs no model.
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Any, Protocol

import httpx


class Embedder(Protocol):
    dim: int

    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class EmbeddingError(RuntimeError):
    pass


class OllamaEmbedder:
    def __init__(self, base_url: str, model: str = "bge-m3", *, on_cpu: bool = True, dim: int = 1024,
                 timeout_s: float = 60.0, batch_size: int = 16, keep_alive: str = "24h",
                 http: httpx.AsyncClient | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.on_cpu = on_cpu
        self.dim = dim
        self.timeout_s = timeout_s
        self.batch_size = batch_size
        self.keep_alive = keep_alive
        self._http = http or httpx.AsyncClient(timeout=None)

    async def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i:i + self.batch_size]
            body: dict[str, Any] = {"model": self.model, "input": batch, "keep_alive": self.keep_alive}
            if self.on_cpu:
                body["options"] = {"num_gpu": 0}
            try:
                resp = await self._http.post(f"{self.base_url}/api/embed", json=body, timeout=self.timeout_s)
            except httpx.HTTPError as exc:
                raise EmbeddingError(f"embedding request failed: {exc.__class__.__name__}") from exc
            if resp.status_code != 200:
                raise EmbeddingError(f"embedding http {resp.status_code}: {resp.text[:200]}")
            got = resp.json().get("embeddings") or []
            if len(got) != len(batch):
                raise EmbeddingError(f"expected {len(batch)} vectors, got {len(got)}")
            vectors.extend(got)
        if vectors and len(vectors[0]) != self.dim:
            self.dim = len(vectors[0])
        return vectors

    async def close(self) -> None:
        await self._http.aclose()


class HashEmbedder:
    """Bag of character trigrams hashed into a fixed vector. Deterministic, no model needed."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def _vector(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for word in re.findall(r"\w+", text.lower()):
            padded = f"#{word}#"
            grams = [padded[i:i + 3] for i in range(max(1, len(padded) - 2))]
            for g in grams + [word]:
                h = int(hashlib.md5(g.encode(), usedforsecurity=False).hexdigest(), 16)
                vec[h % self.dim] += 1.0 if (h >> 8) % 2 else -1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]
