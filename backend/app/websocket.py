"""WebSocket endpoint for solver progress streaming."""

import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.config import settings

router = APIRouter()


async def redis_listener(problem_id: str, ws: WebSocket):
    """Subscribe to Redis channel and forward messages to WebSocket."""
    try:
        import redis.asyncio as redis
        r = redis.from_url(settings.redis_url)
        pubsub = r.pubsub()
        await pubsub.subscribe(f"progress:{problem_id}")
        while True:
            msg = await pubsub.get_message(ignore_subscribe_messages=True)
            if msg is None:
                await asyncio.sleep(0.1)
                continue
            if msg["type"] == "message":
                try:
                    data = json.loads(msg["data"])
                    await ws.send_json(data)
                    if data.get("type") in ("complete", "error"):
                        break
                except Exception:
                    pass
        await pubsub.unsubscribe(f"progress:{problem_id}")
        await pubsub.close()
        await r.close()
    except Exception:
        pass


@router.websocket("/ws/problems/{problem_id}/progress")
async def progress_websocket(websocket: WebSocket, problem_id: str):
    """Stream solver progress for a problem via Redis pub/sub."""
    await websocket.accept()
    try:
        await redis_listener(problem_id, websocket)
    except WebSocketDisconnect:
        pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass
