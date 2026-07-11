"""Live activity bus — powers the real-time activity stream in the UI."""

from __future__ import annotations

import asyncio
import json
from collections import deque
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, AsyncIterator
from uuid import uuid4


@dataclass
class ActivityEvent:
    id: str = field(default_factory=lambda: str(uuid4())[:12])
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    type: str = "info"  # info | success | warning | error | agent | system
    source: str = "quantos"
    message: str = ""
    detail: str | None = None
    why: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_sse(self) -> str:
        return f"data: {json.dumps(asdict(self))}\n\n"


class ActivityBus:
    """In-process pub/sub for live UI activity. Subscribers receive SSE events."""

    def __init__(self, max_history: int = 200) -> None:
        self._history: deque[ActivityEvent] = deque(maxlen=max_history)
        self._subscribers: set[asyncio.Queue[ActivityEvent]] = set()
        self._lock = asyncio.Lock()

    async def publish(
        self,
        message: str,
        *,
        type: str = "info",
        source: str = "quantos",
        detail: str | None = None,
        why: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> ActivityEvent:
        event = ActivityEvent(
            type=type,
            source=source,
            message=message,
            detail=detail,
            why=why,
            metadata=metadata or {},
        )
        async with self._lock:
            self._history.appendleft(event)
            dead: list[asyncio.Queue[ActivityEvent]] = []
            for q in self._subscribers:
                try:
                    q.put_nowait(event)
                except asyncio.QueueFull:
                    dead.append(q)
            for q in dead:
                self._subscribers.discard(q)
        return event

    def recent(self, limit: int = 50) -> list[ActivityEvent]:
        return list(self._history)[:limit]

    async def subscribe(self) -> AsyncIterator[ActivityEvent]:
        queue: asyncio.Queue[ActivityEvent] = asyncio.Queue(maxsize=100)
        async with self._lock:
            self._subscribers.add(queue)
        try:
            for event in reversed(self.recent(10)):
                yield event
            while True:
                event = await queue.get()
                yield event
        finally:
            async with self._lock:
                self._subscribers.discard(queue)


_activity_bus: ActivityBus | None = None


def get_activity_bus() -> ActivityBus:
    global _activity_bus
    if _activity_bus is None:
        _activity_bus = ActivityBus()
    return _activity_bus
