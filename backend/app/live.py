import asyncio
import json

from fastapi import APIRouter, Query, WebSocket

from app.hub import hub
from app.matches import fetch_balls
from app.simulator import MATCH_ID

router = APIRouter()


@router.websocket("/ws")
async def live(ws: WebSocket, matchId: str, since: int | None = Query(None, ge=0)):
    await ws.accept()
    if matchId != MATCH_ID:
        await ws.close(code=1008, reason="Unknown match")
        return

    # Join BEFORE reading the database, so no ball can slip through the gap.
    queue = hub.join(matchId)

    async def send():
        last = 0
        if since is not None:
            last = since
            for ball in await asyncio.to_thread(fetch_balls, matchId, since):
                await ws.send_text(json.dumps(ball))
                last = ball["seq"]
        while (item := await queue.get()) is not None:
            seq, text = item
            if seq is None or seq > last:  # skip balls already replayed
                await ws.send_text(text)
        await ws.close(code=1013)

    async def receive():
        while (await ws.receive())["type"] != "websocket.disconnect":
            pass

    tasks = [asyncio.create_task(send()), asyncio.create_task(receive())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        hub.leave(matchId, queue)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
