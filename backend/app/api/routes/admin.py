from datetime import datetime
from decimal import Decimal

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.redis import get_redis
from app.models import User
from app.models.exclusium import Offer
from app.services.ratelimit import list_all_active_holds
from app.services.realtime import publish_seat_update

router = APIRouter(prefix="/admin", tags=["Admin Operations (RBAC)"])


async def require_admin(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> User:
    role = (
        await db.execute(
            text("SELECT role FROM users WHERE id = :uid"), {"uid": current_user.id}
        )
    ).scalar_one_or_none() or "USER"
    if str(role).upper() != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required for this operation",
        )
    return current_user


class AdminOfferCreate(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=3, max_length=255)
    discount_type: str = Field(default="FLAT")  # FLAT | PERCENT
    discount_value: float = Field(gt=0)
    min_amount: float = Field(default=0, ge=0)
    max_discount: float | None = None
    category_tag: str = Field(default="All")
    badge_color: str = Field(default="coral")
    usage_limit: int | None = Field(default=None, ge=1)
    expires_at: datetime | None = None
    one_per_user: bool = True


@router.get("/overview")
async def admin_overview(
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    _: User = Depends(require_admin),
):
    stats = (
        await db.execute(
            text(
                """
                SELECT
                    (SELECT COUNT(*) FROM users) AS total_users,
                    (SELECT COUNT(*) FROM events) AS total_events,
                    (SELECT COUNT(*) FROM bookings WHERE status::text = 'CONFIRMED') AS confirmed_bookings,
                    (SELECT COUNT(*) FROM bookings WHERE status::text = 'CANCELLED') AS cancelled_bookings,
                    (SELECT COALESCE(SUM(amount), 0) FROM bookings WHERE status::text = 'CONFIRMED') AS gross_revenue,
                    (SELECT COUNT(*) FROM gift_cards) AS gift_cards_issued
                """
            )
        )
    ).mappings().one()

    holds = await list_all_active_holds(redis)
    return {
        "instance": settings.INSTANCE_NAME,
        "total_users": int(stats["total_users"]),
        "total_events": int(stats["total_events"]),
        "confirmed_bookings": int(stats["confirmed_bookings"]),
        "cancelled_bookings": int(stats["cancelled_bookings"]),
        "gross_revenue": float(stats["gross_revenue"]),
        "gift_cards_issued": int(stats["gift_cards_issued"]),
        "active_redis_holds": len(holds),
    }


@router.get("/holds")
async def admin_list_holds(
    redis: aioredis.Redis = Depends(get_redis),
    _: User = Depends(require_admin),
):
    return await list_all_active_holds(redis)


@router.delete("/holds/{event_id}/{seat_id}")
async def admin_force_release_hold(
    event_id: int,
    seat_id: int,
    redis: aioredis.Redis = Depends(get_redis),
    _: User = Depends(require_admin),
):
    key = f"hold:{event_id}:{seat_id}"
    deleted = await redis.delete(key)
    if not deleted:
        raise HTTPException(status_code=404, detail="No active hold found for this seat")

    await publish_seat_update(
        redis=redis,
        event_id=event_id,
        seat_id=seat_id,
        status="AVAILABLE",
    )
    return {"released": True, "event_id": event_id, "seat_id": seat_id}


@router.get("/users")
async def admin_list_users(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    rows = (
        await db.execute(
            text(
                "SELECT id, full_name, email, role, created_at "
                "FROM users ORDER BY id DESC LIMIT :lim OFFSET :off"
            ),
            {"lim": limit, "off": offset},
        )
    ).mappings().all()
    return [dict(r) for r in rows]


@router.post("/offers", status_code=status.HTTP_201_CREATED)
async def admin_create_offer(
    payload: AdminOfferCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    code = payload.code.strip().upper()
    existing = (
        await db.execute(select(Offer).where(Offer.code == code))
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(status_code=409, detail=f"Offer code '{code}' already exists")

    offer = Offer(
        code=code,
        title=payload.title.strip(),
        description=payload.description.strip(),
        discount_type=payload.discount_type.upper(),
        discount_value=Decimal(str(payload.discount_value)),
        min_amount=Decimal(str(payload.min_amount)),
        max_discount=(
            Decimal(str(payload.max_discount)) if payload.max_discount is not None else None
        ),
        category_tag=payload.category_tag.strip(),
        badge_color=payload.badge_color.strip(),
        is_active=True,
        usage_limit=payload.usage_limit,
        expires_at=payload.expires_at,
        one_per_user=payload.one_per_user,
    )
    db.add(offer)
    await db.commit()
    await db.refresh(offer)
    return {"id": offer.id, "code": offer.code, "title": offer.title}


@router.post("/maintenance/purge-expired-idempotency")
async def admin_purge_expired_idempotency(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_admin),
):
    res = await db.execute(
        text("DELETE FROM idempotency_keys WHERE expires_at IS NOT NULL AND expires_at < NOW()")
    )
    await db.commit()
    return {"purged_rows": res.rowcount}