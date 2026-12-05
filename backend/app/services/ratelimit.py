import time
import uuid

import redis.asyncio as aioredis
from fastapi import Depends, HTTPException, Request, status

from app.core.redis import get_redis

MAX_ACTIVE_HOLDS_PER_USER_PER_EVENT = 6

SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, 0, now - window)
local current = redis.call('ZCARD', key)
if current >= limit then
    return 0
end
redis.call('ZADD', key, now, member)
redis.call('PEXPIRE', key, window)
return 1
"""


def _decode(val) -> str:
    return val.decode("utf-8") if isinstance(val, (bytes, bytearray)) else str(val)


async def check_sliding_window(
    redis: aioredis.Redis,
    bucket: str,
    limit: int,
    window_seconds: int,
) -> bool:
    now_ms = int(time.time() * 1000)
    window_ms = window_seconds * 1000
    member = f"{now_ms}:{uuid.uuid4().hex[:8]}"
    allowed = await redis.eval(
        SLIDING_WINDOW_LUA,
        1,
        f"rl:{bucket}",
        now_ms,
        window_ms,
        limit,
        member,
    )
    return bool(int(allowed))


def rate_limit(scope: str, limit: int, window_seconds: int = 60):
    async def _dependency(
        request: Request,
        redis: aioredis.Redis = Depends(get_redis),
    ):
        client_ip = (
            request.headers.get("x-forwarded-for", "").split(",")[0].strip()
            or (request.client.host if request.client else "unknown")
        )
        ok = await check_sliding_window(
            redis=redis,
            bucket=f"{scope}:{client_ip}",
            limit=limit,
            window_seconds=window_seconds,
        )
        if not ok:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded for {scope}. Please retry shortly.",
            )

    return _dependency


async def count_user_active_holds(
    redis: aioredis.Redis,
    event_id: int,
    user_id: int,
) -> int:
    pattern = f"hold:{event_id}:*"
    keys: list = []
    async for k in redis.scan_iter(match=pattern, count=200):
        keys.append(k)
    if not keys:
        return 0
    vals = await redis.mget(keys)
    uid_str = str(user_id)
    return sum(1 for v in vals if v is not None and _decode(v) == uid_str)


async def list_all_active_holds(redis: aioredis.Redis) -> list[dict]:
    keys: list = []
    async for k in redis.scan_iter(match="hold:*", count=500):
        keys.append(k)
    if not keys:
        return []

    pipe = redis.pipeline()
    for k in keys:
        pipe.get(k)
        pipe.ttl(k)
    results = await pipe.execute()

    holds: list[dict] = []
    for idx, raw_key in enumerate(keys):
        key_str = _decode(raw_key)
        parts = key_str.split(":")
        owner_raw = results[idx * 2]
        ttl_val = results[idx * 2 + 1]
        if owner_raw is None or len(parts) != 3:
            continue
        try:
            holds.append(
                {
                    "key": key_str,
                    "event_id": int(parts[1]),
                    "seat_id": int(parts[2]),
                    "user_id": int(_decode(owner_raw)),
                    "ttl_seconds": max(0, int(ttl_val)),
                }
            )
        except ValueError:
            continue

    holds.sort(key=lambda h: (h["event_id"], h["seat_id"]))
    return holds