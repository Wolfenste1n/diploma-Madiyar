"""Job queue between channel adapters and the worker.

The Redis queue is "at least once": a job is moved to a processing list while
it runs and removed only after `ack`. Jobs left in the processing list after a
crash are put back on start-up. The worker skips messages that are already
processed, so a repeated job does not produce a second reply.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import uuid
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Any, Protocol

QUEUE_KEY = "leadagent:jobs"
PROCESSING_KEY = "leadagent:jobs:processing"
LOCK_PREFIX = "leadagent:lock:"


class Job(dict[str, Any]):
    """A job is a small JSON object, for example {"kind": "inbound", "message_id": "..."}."""


class JobQueue(Protocol):
    async def put(self, job: dict[str, Any]) -> None: ...

    async def get(self, timeout: float = 5.0) -> tuple[dict[str, Any], str] | None: ...

    async def ack(self, token: str) -> None: ...

    async def recover(self) -> int: ...

    def lock(self, key: str, ttl_s: int = 120) -> contextlib.AbstractAsyncContextManager[None]: ...

    async def ping(self) -> bool: ...

    async def close(self) -> None: ...


class MemoryQueue:
    """In-process queue for tests, the demo and single-process runs."""

    def __init__(self) -> None:
        self._q: asyncio.Queue[str] = asyncio.Queue()
        self._locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def put(self, job: dict[str, Any]) -> None:
        await self._q.put(json.dumps(job))

    async def get(self, timeout: float = 5.0) -> tuple[dict[str, Any], str] | None:
        try:
            raw = await asyncio.wait_for(self._q.get(), timeout)
        except TimeoutError:
            return None
        return json.loads(raw), raw

    async def ack(self, token: str) -> None:
        return None

    async def recover(self) -> int:
        return 0

    @contextlib.asynccontextmanager
    async def lock(self, key: str, ttl_s: int = 120) -> AsyncIterator[None]:
        async with self._locks[key]:
            yield

    def qsize(self) -> int:
        return self._q.qsize()

    async def ping(self) -> bool:
        return True

    async def close(self) -> None:
        return None


class RedisQueue:
    def __init__(self, redis: Any) -> None:
        self.redis = redis

    @classmethod
    def from_url(cls, url: str) -> RedisQueue:
        from redis.asyncio import Redis

        return cls(Redis.from_url(url, decode_responses=True))

    async def put(self, job: dict[str, Any]) -> None:
        payload = dict(job)
        payload.setdefault("job_id", uuid.uuid4().hex)
        await self.redis.lpush(QUEUE_KEY, json.dumps(payload))

    async def get(self, timeout: float = 5.0) -> tuple[dict[str, Any], str] | None:
        raw = await self.redis.blmove(QUEUE_KEY, PROCESSING_KEY, timeout, "RIGHT", "LEFT")
        if raw is None:
            return None
        return json.loads(raw), raw

    async def ack(self, token: str) -> None:
        await self.redis.lrem(PROCESSING_KEY, 1, token)

    async def recover(self) -> int:
        """Called once when the worker starts: jobs and locks left by a killed worker are released."""
        async for name in self.redis.scan_iter(match=LOCK_PREFIX + "*"):
            await self.redis.delete(name)
        moved = 0
        while True:
            raw = await self.redis.lmove(PROCESSING_KEY, QUEUE_KEY, "RIGHT", "RIGHT")
            if raw is None:
                return moved
            moved += 1

    @contextlib.asynccontextmanager
    async def lock(self, key: str, ttl_s: int = 120) -> AsyncIterator[None]:
        name = LOCK_PREFIX + key
        token = uuid.uuid4().hex
        while not await self.redis.set(name, token, nx=True, ex=ttl_s):
            await asyncio.sleep(0.1)
        try:
            yield
        finally:
            if await self.redis.get(name) == token:
                await self.redis.delete(name)

    async def ping(self) -> bool:
        try:
            return bool(await self.redis.ping())
        except Exception:
            return False

    async def close(self) -> None:
        await self.redis.aclose()


def make_queue(redis_url: str | None) -> JobQueue:
    if not redis_url:
        return MemoryQueue()
    return RedisQueue.from_url(redis_url)
