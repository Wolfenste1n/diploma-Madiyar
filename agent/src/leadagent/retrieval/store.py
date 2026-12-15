"""Vector store on Qdrant with versioned collections and an alias for the live one."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from qdrant_client import AsyncQdrantClient, models


@dataclass
class Chunk:
    id: str
    text: str
    score: float
    payload: dict[str, Any]


class KnowledgeStore:
    def __init__(self, client: AsyncQdrantClient) -> None:
        self.client = client

    @classmethod
    def connect(cls, url: str | None = None, path: str | None = None) -> KnowledgeStore:
        if url:
            return cls(AsyncQdrantClient(url=url, timeout=30))
        if path:
            return cls(AsyncQdrantClient(path=path))
        return cls(AsyncQdrantClient(location=":memory:"))

    async def create_collection(self, name: str, dim: int) -> None:
        await self.client.create_collection(
            collection_name=name,
            vectors_config=models.VectorParams(size=dim, distance=models.Distance.COSINE),
        )

    async def upsert(self, name: str, items: list[tuple[str, list[float], dict[str, Any]]]) -> None:
        points = [
            models.PointStruct(id=str(uuid.uuid5(uuid.NAMESPACE_URL, doc_id)), vector=vec,
                               payload={**payload, "doc_id": doc_id})
            for doc_id, vec, payload in items
        ]
        for i in range(0, len(points), 256):
            await self.client.upsert(collection_name=name, points=points[i:i + 256], wait=True)

    async def alias_target(self, alias: str) -> str | None:
        resp = await self.client.get_aliases()
        for item in resp.aliases:
            if item.alias_name == alias:
                return str(item.collection_name)
        return None

    async def switch_alias(self, alias: str, collection: str) -> None:
        ops: list[Any] = []
        if await self.alias_target(alias) is not None:
            ops.append(models.DeleteAliasOperation(delete_alias=models.DeleteAlias(alias_name=alias)))
        ops.append(models.CreateAliasOperation(
            create_alias=models.CreateAlias(collection_name=collection, alias_name=alias)))
        await self.client.update_collection_aliases(change_aliases_operations=ops)

    async def collections(self, prefix: str = "") -> list[str]:
        resp = await self.client.get_collections()
        return sorted(c.name for c in resp.collections if c.name.startswith(prefix))

    async def delete_collection(self, name: str) -> None:
        await self.client.delete_collection(collection_name=name)

    async def count(self, name: str) -> int:
        return int((await self.client.count(collection_name=name, exact=True)).count)

    async def search(self, name: str, vector: list[float], top_k: int) -> list[Chunk]:
        resp = await self.client.query_points(collection_name=name, query=vector, limit=top_k, with_payload=True)
        out = []
        for p in resp.points:
            payload = dict(p.payload or {})
            out.append(Chunk(id=str(payload.get("doc_id", p.id)), text=str(payload.get("text", "")),
                             score=float(p.score), payload=payload))
        return out

    async def close(self) -> None:
        await self.client.close()
