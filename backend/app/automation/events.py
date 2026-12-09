"""In-process + Redis pub/sub event bus for live job updates (SSE consumers)."""
from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from typing import Any, AsyncIterator

import redis.asyncio as aioredis

from app.core.config import get_settings

CHANNEL_PREFIX = "job-events:"


class EventBus:
    """Publishes job events locally and (optionally) over Redis for SSE fanout."""

    def __init__(self) -> None:
        self._local: dict[str, list[asyncio.Queue]] = defaultdict(list)
        self._redis: aioredis.Redis | None = None

    async def connect(self) -> None:
        try:
            self._redis = aioredis.from_url(get_settings().redis_url, decode_responses=True)
            await self._redis.ping()
        except Exception:
            self._redis = None  # local-only mode (single process)

    def subscribe_local(self, job_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=200)
        self._local[job_id].append(q)
        return q

    def unsubscribe_local(self, job_id: str, q: asyncio.Queue) -> None:
        if q in self._local.get(job_id, []):
            self._local[job_id].remove(q)

    async def publish(self, job_id: str, event: dict[str, Any]) -> None:
        payload = json.dumps(event, default=str)
        for q in list(self._local.get(job_id, [])):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass
        if self._redis is not None:
            try:
                await self._redis.publish(f"{CHANNEL_PREFIX}{job_id}", payload)
            except Exception:
                pass

    async def subscribe(self, job_id: str) -> AsyncIterator[dict[str, Any]]:
        """Yield events for a job from local queue and Redis pub/sub."""
        local_q = self.subscribe_local(job_id)
        pubsub = None
        if self._redis is not None:
            pubsub = self._redis.pubsub()
            await pubsub.subscribe(f"{CHANNEL_PREFIX}{job_id}")
        try:
            while True:
                tasks = [asyncio.create_task(local_q.get())]
                if pubsub is not None:
                    tasks.append(asyncio.create_task(pubsub.get_message(timeout=1.0)))
                done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for p in pending:
                    p.cancel()
                for d in done:
                    res = d.result()
                    if isinstance(res, dict) and res.get("type") == "message":
                        yield json.loads(res["data"])
                    elif isinstance(res, dict) and "status" in res:
                        yield res
        finally:
            self.unsubscribe_local(job_id, local_q)
            if pubsub is not None:
                await pubsub.unsubscribe(f"{CHANNEL_PREFIX}{job_id}")
                await pubsub.close()


bus = EventBus()
