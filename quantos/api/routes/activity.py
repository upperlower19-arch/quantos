"""Live activity stream API — SSE for the UI activity feed."""

import asyncio
import json

from dataclasses import asdict

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from quantos.system.activity import get_activity_bus

router = APIRouter()


@router.get("/recent")
async def recent_activity(limit: int = 30) -> list[dict]:
    bus = get_activity_bus()
    return [asdict(e) for e in bus.recent(limit)]


@router.get("/stream")
async def activity_stream() -> StreamingResponse:
    bus = get_activity_bus()

    async def generate():
        yield "event: connected\ndata: {}\n\n"
        try:
            async for event in bus.subscribe():
                yield event.to_sse()
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            return

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
