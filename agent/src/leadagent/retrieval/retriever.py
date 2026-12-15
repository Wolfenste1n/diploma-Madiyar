"""Search in the live knowledge base."""

from __future__ import annotations

import logging
from collections import OrderedDict

from leadagent.retrieval.embed import Embedder
from leadagent.retrieval.store import Chunk, KnowledgeStore

log = logging.getLogger(__name__)


class Retriever:
    def __init__(self, embedder: Embedder, store: KnowledgeStore, alias: str, *, top_k: int = 3,
                 min_score: float = 0.35, cache_size: int = 256) -> None:
        self.embedder = embedder
        self.store = store
        self.alias = alias
        self.top_k = top_k
        self.min_score = min_score
        self._cache: OrderedDict[str, list[float]] = OrderedDict()
        self._cache_size = cache_size

    async def _vector(self, query: str) -> list[float]:
        key = query.strip().lower()
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        vec = (await self.embedder.embed([query]))[0]
        self._cache[key] = vec
        if len(self._cache) > self._cache_size:
            self._cache.popitem(last=False)
        return vec

    async def search(self, query: str, top_k: int | None = None) -> list[Chunk]:
        if not query.strip():
            return []
        if await self.store.alias_target(self.alias) is None:
            log.warning("knowledge base alias %s does not exist yet", self.alias)
            return []
        vec = await self._vector(query)
        chunks = await self.store.search(self.alias, vec, top_k or self.top_k)
        return [c for c in chunks if c.score >= self.min_score]

    def clear_cache(self) -> None:
        self._cache.clear()

    async def health(self) -> dict[str, object]:
        try:
            target = await self.store.alias_target(self.alias)
        except Exception as exc:
            return {"status": "down", "error": exc.__class__.__name__}
        if target is None:
            return {"status": "empty", "alias": self.alias}
        return {"status": "ok", "alias": self.alias, "collection": target,
                "chunks": await self.store.count(target)}
