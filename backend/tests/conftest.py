import asyncio
import os
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
import redis.asyncio as aioredis
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.models import Booking, Event, Seat, SeatStatus, User

BASE_URL = os.getenv("TEST_BASE_URL", "http://nginx")


def _new_engine():
    return create_async_engine(settings.DATABASE_URL, poolclass=NullPool)


def count_bookings_for_seat(seat_id: int) -> int:
    async def _count() -> int:
        engine = _new_engine()
        Session = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        try:
            async with Session() as db:
                res = await db.execute(
                    select(func.count(Booking.id)).where(Booking.seat_id == seat_id)
                )
                return int(res.scalar_one())
        finally:
            await engine.dispose()

    return asyncio.run(_count())


def delete_redis_hold(event_id: int, seat_id: int) -> None:
    async def _del() -> None:
        r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        try:
            await r.delete(f"hold:{event_id}:{seat_id}")
        finally:
            await r.aclose()

    asyncio.run(_del())


def delete_users_by_ids(user_ids: list[int]) -> None:
    if not user_ids:
        return

    async def _cleanup() -> None:
        engine = _new_engine()
        Session = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        try:
            async with Session() as db:
                await db.execute(delete(User).where(User.id.in_(user_ids)))
                await db.commit()
        finally:
            await engine.dispose()

    asyncio.run(_cleanup())


@pytest.fixture
def base_url() -> str:
    return BASE_URL


@pytest.fixture
def isolated_event():
    """Creates a dedicated test event with seats A1..A5 and cleans up completely on teardown."""

    async def _create():
        engine = _new_engine()
        Session = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        try:
            async with Session() as db:
                event = Event(
                    title=f"Pytest Event {uuid.uuid4().hex[:8]}",
                    description="Automated test event",
                    venue="Test Arena",
                    start_time=datetime.now(timezone.utc) + timedelta(days=5),
                    total_seats=5,
                )
                db.add(event)
                await db.flush()

                seats = [
                    Seat(
                        event_id=event.id,
                        row_label="A",
                        seat_number=num,
                        price=Decimal("1000.00"),
                        status=SeatStatus.AVAILABLE,
                    )
                    for num in range(1, 6)
                ]
                db.add_all(seats)
                await db.commit()

                seats_map = {f"{s.row_label}{s.seat_number}": s.id for s in seats}
                return event.id, seats_map
        finally:
            await engine.dispose()

    async def _teardown(event_id: int, seat_ids: list[int]):
        engine = _new_engine()
        Session = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
        r = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        try:
            if seat_ids:
                await r.delete(*[f"hold:{event_id}:{sid}" for sid in seat_ids])
            async with Session() as db:
                await db.execute(delete(Event).where(Event.id == event_id))
                await db.commit()
        finally:
            await r.aclose()
            await engine.dispose()

    event_id, seats_map = asyncio.run(_create())
    yield {"event_id": event_id, "seats": seats_map}
    asyncio.run(_teardown(event_id, list(seats_map.values())))


@pytest.fixture
def make_users():
    """
    Factory fixture that creates N test users in PostgreSQL with pre-minted JWTs
    and deletes all of them automatically after the test completes.
    """
    created_ids: list[int] = []
    shared_hash = hash_password("stresspass123")

    def _factory(count: int) -> list[dict]:
        async def _insert() -> list[dict]:
            engine = _new_engine()
            Session = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
            run_tag = uuid.uuid4().hex[:8]
            try:
                async with Session() as db:
                    users = [
                        User(
                            email=f"pytest_{run_tag}_{i}@example.com",
                            full_name=f"Test User {i}",
                            password_hash=shared_hash,
                        )
                        for i in range(count)
                    ]
                    db.add_all(users)
                    await db.commit()
                    for u in users:
                        await db.refresh(u)

                    return [
                        {
                            "id": u.id,
                            "email": u.email,
                            "token": create_access_token(u.id),
                        }
                        for u in users
                    ]
            finally:
                await engine.dispose()

        batch = asyncio.run(_insert())
        created_ids.extend(u["id"] for u in batch)
        return batch

    yield _factory
    delete_users_by_ids(created_ids)