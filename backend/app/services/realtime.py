import asyncio
import json
import logging
from datetime import datetime
from typing import Any

import redis.asyncio as aioredis
from fastapi import WebSocket
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models import Seat, SeatStatus

logger = logging.getLogger(__name__)

SEAT_CHANNEL_PREFIX = "seat_updates:event:"


def event_channel(event_id: int) -> str:
    return f"{SEAT_CHANNEL_PREFIX}{event_id}"


class ConnectionManager:
    """Tracks WebSocket connections on THIS FastAPI replica, grouped by event_id."""

    def __init__(self) -> None:
        # event_id -> {WebSocket: user_id | None}
        self._connections: dict[int, dict[WebSocket, int | None]] = {}

    async def connect(
        self,
        event_id: int,
        websocket: WebSocket,
        user_id: int | None = None,
    ) -> None:
        await websocket.accept()
        self._connections.setdefault(event_id, {})[websocket] = user_id

    def disconnect(self, event_id: int, websocket: WebSocket) -> None:
        event_sockets = self._connections.get(event_id)
        if not event_sockets:
            return
        event_sockets.pop(websocket, None)
        if not event_sockets:
            self._connections.pop(event_id, None)

    async def broadcast_local(
        self,
        event_id: int,
        seat_id: int,
        status: str,
        held_by_user_id: int | None = None,
        expires_at: str | None = None,
    ) -> None:
        event_sockets = self._connections.get(event_id)
        if not event_sockets:
            return

        stale_sockets: list[WebSocket] = []

        for ws, conn_user_id in list(event_sockets.items()):
            payload = {
                "type": "seat_update",
                "event_id": event_id,
                "seat_id": seat_id,
                "status": status,
                "held_by_me": (
                    status == "HELD"
                    and conn_user_id is not None
                    and held_by_user_id is not None
                    and conn_user_id == held_by_user_id
                ),
                "expires_at": expires_at,
                "server_instance": settings.INSTANCE_NAME,
            }
            try:
                await ws.send_json(payload)
            except Exception:
                stale_sockets.append(ws)

        for ws in stale_sockets:
            self.disconnect(event_id, ws)


connection_manager = ConnectionManager()


async def publish_seat_update(
    redis: aioredis.Redis,
    event_id: int,
    seat_id: int,
    status: str,
    held_by_user_id: int | None = None,
    expires_at: datetime | None = None,
) -> None:
    """Publishes a seat state change to Redis Pub/Sub so ALL replicas receive it."""
    message: dict[str, Any] = {
        "event_id": event_id,
        "seat_id": seat_id,
        "status": status,
        "held_by_user_id": held_by_user_id,
        "expires_at": expires_at.isoformat() if expires_at else None,
    }
    await redis.publish(event_channel(event_id), json.dumps(message))


async def _handle_expired_hold_key(expired_key: str) -> None:
    """Handles Redis keyspace expiration for keys shaped like hold:{event_id}:{seat_id}."""
    if not expired_key.startswith("hold:"):
        return

    parts = expired_key.split(":")
    if len(parts) != 3:
        return

    try:
        event_id = int(parts[1])
        seat_id = int(parts[2])
    except ValueError:
        return

    # Verify in PostgreSQL that the seat was not already booked before broadcasting AVAILABLE
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Seat.status).where(Seat.id == seat_id, Seat.event_id == event_id)
        )
        seat_status = result.scalar_one_or_none()
        if seat_status == SeatStatus.BOOKED:
            return

    await connection_manager.broadcast_local(
        event_id=event_id,
        seat_id=seat_id,
        status="AVAILABLE",
        held_by_user_id=None,
        expires_at=None,
    )


async def run_redis_pubsub_listener() -> None:
    """
    Background task started in FastAPI lifespan.
    Listens to:
      1. seat_updates:event:* (explicit hold/release/book broadcasts across replicas)
      2. __keyevent@<db>__:expired (automatic TTL expiry of 10-minute seat holds)
    """
    while True:
        listener_redis = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
        pubsub = listener_redis.pubsub()

        try:
            db_index = listener_redis.connection_pool.connection_kwargs.get("db", 0)
            expired_channel = f"__keyevent@{db_index}__:expired"

            await pubsub.psubscribe(f"{SEAT_CHANNEL_PREFIX}*")
            await pubsub.subscribe(expired_channel)

            async for msg in pubsub.listen():
                msg_type = msg.get("type")
                if msg_type not in ("message", "pmessage"):
                    continue

                channel = msg.get("channel", "")
                data = msg.get("data")
                if not isinstance(data, str):
                    continue

                if channel == expired_channel:
                    await _handle_expired_hold_key(data)
                elif channel.startswith(SEAT_CHANNEL_PREFIX):
                    try:
                        event_data = json.loads(data)
                        await connection_manager.broadcast_local(
                            event_id=int(event_data["event_id"]),
                            seat_id=int(event_data["seat_id"]),
                            status=str(event_data["status"]),
                            held_by_user_id=event_data.get("held_by_user_id"),
                            expires_at=event_data.get("expires_at"),
                        )
                    except (ValueError, KeyError, TypeError) as exc:
                        logger.warning("Malformed Pub/Sub seat message: %s", exc)

        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Redis Pub/Sub listener reconnecting after error: %s", exc)
            await asyncio.sleep(2)
        finally:
            try:
                await pubsub.aclose()
                await listener_redis.aclose()
            except Exception:
                pass