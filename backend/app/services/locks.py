from datetime import datetime, timedelta, timezone

import redis.asyncio as aioredis

from app.core.config import settings

# Atomic Lua script: only deletes the lock if the caller owns it
RELEASE_LOCK_LUA = """
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
"""


def hold_key(event_id: int, seat_id: int) -> str:
    return f"hold:{event_id}:{seat_id}"


async def acquire_seat_hold(
    redis: aioredis.Redis,
    event_id: int,
    seat_id: int,
    user_id: int,
    ttl_seconds: int | None = None,
) -> tuple[bool, datetime | None, int]:
    """
    Attempts to acquire an atomic Redis lock for a seat.
    Returns (acquired, expires_at, remaining_ttl_seconds).
    If the same user already holds the seat, returns their active hold cleanly.
    """
    ttl = ttl_seconds or settings.SEAT_HOLD_TTL_SECONDS
    key = hold_key(event_id, seat_id)

    acquired = await redis.set(key, str(user_id), nx=True, ex=ttl)
    if acquired:
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl)
        return True, expires_at, ttl

    # Lock already exists: check if it belongs to the same user
    pipe = redis.pipeline()
    pipe.get(key)
    pipe.pttl(key)
    owner_raw, pttl_ms = await pipe.execute()

    if owner_raw is not None and int(owner_raw) == user_id and pttl_ms > 0:
        remaining_sec = max(1, int(pttl_ms / 1000))
        expires_at = datetime.now(timezone.utc) + timedelta(milliseconds=pttl_ms)
        return True, expires_at, remaining_sec

    return False, None, 0


async def get_seat_hold(
    redis: aioredis.Redis,
    event_id: int,
    seat_id: int,
) -> tuple[int | None, datetime | None]:
    """Returns (owner_user_id, expires_at) for a single seat, or (None, None)."""
    key = hold_key(event_id, seat_id)
    pipe = redis.pipeline()
    pipe.get(key)
    pipe.pttl(key)
    owner_raw, pttl_ms = await pipe.execute()

    if owner_raw is None or pttl_ms <= 0:
        return None, None

    expires_at = datetime.now(timezone.utc) + timedelta(milliseconds=pttl_ms)
    return int(owner_raw), expires_at


async def release_seat_hold(
    redis: aioredis.Redis,
    event_id: int,
    seat_id: int,
    user_id: int,
) -> bool:
    """Safely deletes a seat hold only if owned by user_id."""
    key = hold_key(event_id, seat_id)
    deleted = await redis.eval(RELEASE_LOCK_LUA, 1, key, str(user_id))
    return bool(deleted)


async def get_event_holds_map(
    redis: aioredis.Redis,
    event_id: int,
    seat_ids: list[int],
) -> dict[int, tuple[int, datetime]]:
    """
    Fetches all active holds for an event's seats in one Redis pipeline round-trip.
    Returns {seat_id: (owner_user_id, expires_at)}.
    """
    if not seat_ids:
        return {}

    pipe = redis.pipeline()
    for seat_id in seat_ids:
        key = hold_key(event_id, seat_id)
        pipe.get(key)
        pipe.pttl(key)

    results = await pipe.execute()
    now = datetime.now(timezone.utc)
    holds: dict[int, tuple[int, datetime]] = {}

    for idx, seat_id in enumerate(seat_ids):
        owner_raw = results[idx * 2]
        pttl_ms = results[idx * 2 + 1]
        if owner_raw is not None and pttl_ms > 0:
            holds[seat_id] = (int(owner_raw), now + timedelta(milliseconds=pttl_ms))

    return holds