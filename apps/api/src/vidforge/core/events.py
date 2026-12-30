from __future__ import annotations

import asyncio
import json
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Any

import redis.asyncio as redis

from vidforge.core.config import get_settings


class ProjectEventBus:
    """Publishes real-time generation progress to SSE clients via Redis with in-memory fallback."""

    def __init__(self) -> None:
        self._local_queues: dict[str, set[asyncio.Queue[dict[str, Any]]]] = defaultdict(set)
        self._redis: redis.Redis | None = None

    async def _get_redis(self) -> redis.Redis | None:
        if self._redis is not None:
            return self._redis
        try:
            client = redis.from_url(get_settings().redis_url, decode_responses=True)
            await client.ping()
            self._redis = client
            return self._redis
        except Exception:
            return None

    async def publish(self, project_id: str, event: dict[str, Any]) -> None:
        payload = {"project_id": project_id, **event}
        for queue in list(self._local_queues.get(project_id, set())):
            queue.put_nowait(payload)

        client = await self._get_redis()
        if client is not None:
            try:
                await client.publish(f"vidforge:project:{project_id}", json.dumps(payload))
            except Exception:
                pass

    async def subscribe(self, project_id: str) -> AsyncIterator[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._local_queues[project_id].add(queue)
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield event
                except TimeoutError:
                    yield {"type": "heartbeat", "project_id": project_id}
        finally:
            self._local_queues[project_id].discard(queue)


event_bus = ProjectEventBus()
