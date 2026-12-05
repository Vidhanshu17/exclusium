import re
from decimal import Decimal

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_optional_current_user
from app.core.database import get_db
from app.core.redis import get_redis
from app.models import Event, Seat, SeatStatus, User
from app.models.exclusium import EventMetadata
from app.schemas.event import (
    CitySummaryResponse,
    EventCreateRequest,
    EventResponse,
    EventSeatsResponse,
    SeatResponse,
    ShowDetailResponse,
    ShowtimeItem,
)
from app.services.locks import get_event_holds_map

router = APIRouter(prefix="/events", tags=["Events & Discovery"])

POPULAR_CITIES = [
    "Mumbai",
    "Delhi-NCR",
    "Ghaziabad",
    "Bengaluru",
    "Hyderabad",
    "Chandigarh",
    "Ahmedabad",
    "Pune",
    "Chennai",
    "Kolkata",
    "Kochi",
]


def _slugify(title: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return cleaned or "event"


def _build_event_response(
    event: Event,
    meta: EventMetadata | None,
    available_seats: int,
    min_price: Decimal | float | None = None,
    max_price: Decimal | float | None = None,
) -> EventResponse:
    return EventResponse(
        id=event.id,
        title=event.title,
        description=event.description,
        venue=event.venue,
        start_time=event.start_time,
        total_seats=event.total_seats,
        available_seats=available_seats,
        slug=(meta.slug if meta and meta.slug else _slugify(event.title)),
        city=meta.city if meta else "Delhi-NCR",
        category=meta.category if meta else "Events",
        subcategory=meta.subcategory if meta else "Live",
        language=meta.language if meta else "Hindi, English",
        genre=meta.genre if meta else "Entertainment",
        format=meta.format if meta else "Live",
        certification=meta.certification if meta else "U",
        duration=meta.duration if meta else "2h 30m",
        rating=float(meta.rating) if meta else 9.0,
        votes_label=meta.votes_label if meta else "12.5K+ Votes",
        is_promoted=bool(meta.is_promoted) if meta else False,
        is_premiere=bool(meta.is_premiere) if meta else False,
        is_coming_soon=bool(meta.is_coming_soon) if meta else False,
        offer_tag=meta.offer_tag if meta else None,
        banner_theme=meta.banner_theme if meta else "coral",
        cast_info=meta.cast_info if meta else None,
        poster_url=meta.poster_url if meta else None,
        min_price=float(min_price) if min_price is not None else 800.0,
        max_price=float(max_price) if max_price is not None else 2500.0,
    )


@router.get("/cities", response_model=list[CitySummaryResponse])
async def list_cities(db: AsyncSession = Depends(get_db)):
    stmt = select(EventMetadata.city, func.count(EventMetadata.event_id)).group_by(
        EventMetadata.city
    )
    rows = (await db.execute(stmt)).all()
    counts = {city: int(cnt) for city, cnt in rows}

    result: list[CitySummaryResponse] = []
    seen = set()
    for city in POPULAR_CITIES:
        result.append(
            CitySummaryResponse(
                name=city,
                event_count=counts.get(city, 0),
                popular=True,
            )
        )
        seen.add(city)

    for city, cnt in sorted(counts.items()):
        if city not in seen:
            result.append(CitySummaryResponse(name=city, event_count=cnt, popular=False))

    return result


@router.get("/shows/{slug}", response_model=ShowDetailResponse)
async def get_show_by_slug(
    slug: str,
    city: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(
            Event,
            EventMetadata,
            func.count(Seat.id)
            .filter(Seat.status == SeatStatus.AVAILABLE)
            .label("available_seats"),
            func.min(Seat.price).label("min_price"),
            func.max(Seat.price).label("max_price"),
        )
        .join(EventMetadata, EventMetadata.event_id == Event.id)
        .outerjoin(Seat, Seat.event_id == Event.id)
        .where(EventMetadata.slug == slug)
        .group_by(Event.id, EventMetadata.event_id)
        .order_by(Event.start_time.asc())
    )
    rows = (await db.execute(stmt)).all()
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Show not found",
        )

    all_cities = sorted({meta.city for _, meta, _, _, _ in rows})
    filtered_rows = (
        [r for r in rows if r[1].city.lower() == city.lower()]
        if city and city.lower() != "all"
        else rows
    )
    active_rows = filtered_rows if filtered_rows else rows
    lead_event, lead_meta, _, _, _ = active_rows[0]
    poster_url = next((r[1].poster_url for r in rows if r[1].poster_url), None)

    showtimes = [
        ShowtimeItem(
            event_id=ev.id,
            venue=ev.venue,
            city=meta.city,
            start_time=ev.start_time,
            format=meta.format,
            language=meta.language,
            available_seats=int(avail),
            total_seats=ev.total_seats,
            min_price=float(min_p) if min_p is not None else 800.0,
            max_price=float(max_p) if max_p is not None else 2500.0,
        )
        for ev, meta, avail, min_p, max_p in active_rows
    ]

    return ShowDetailResponse(
        slug=lead_meta.slug,
        title=lead_event.title,
        description=lead_event.description,
        category=lead_meta.category,
        subcategory=lead_meta.subcategory,
        language=lead_meta.language,
        genre=lead_meta.genre,
        format=lead_meta.format,
        certification=lead_meta.certification,
        duration=lead_meta.duration,
        rating=float(lead_meta.rating),
        votes_label=lead_meta.votes_label,
        is_promoted=bool(lead_meta.is_promoted),
        is_premiere=bool(lead_meta.is_premiere),
        is_coming_soon=bool(lead_meta.is_coming_soon),
        offer_tag=lead_meta.offer_tag,
        banner_theme=lead_meta.banner_theme,
        cast_info=lead_meta.cast_info,
        poster_url=poster_url,
        cities=all_cities,
        showtimes=showtimes,
    )


@router.get("", response_model=list[EventResponse])
async def list_events(
    city: str | None = Query(default=None),
    category: str | None = Query(default=None),
    subcategory: str | None = Query(default=None),
    language: str | None = Query(default=None),
    genre: str | None = Query(default=None),
    format: str | None = Query(default=None),
    q: str | None = Query(default=None),
    premiere: bool | None = Query(default=None),
    promoted: bool | None = Query(default=None),
    coming_soon: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(
            Event,
            EventMetadata,
            func.count(Seat.id)
            .filter(Seat.status == SeatStatus.AVAILABLE)
            .label("available_seats"),
            func.min(Seat.price).label("min_price"),
            func.max(Seat.price).label("max_price"),
        )
        .outerjoin(EventMetadata, EventMetadata.event_id == Event.id)
        .outerjoin(Seat, Seat.event_id == Event.id)
    )

    # All discovery filters executed directly in PostgreSQL
    if city and city.lower() != "all":
        stmt = stmt.where(
            or_(
                func.lower(EventMetadata.city) == city.lower(),
                func.lower(EventMetadata.category) == "stream",
            )
        )
    if category and category.lower() != "all":
        stmt = stmt.where(func.lower(EventMetadata.category) == category.lower())
    if subcategory:
        stmt = stmt.where(EventMetadata.subcategory.ilike(f"%{subcategory.strip()}%"))
    if language:
        stmt = stmt.where(EventMetadata.language.ilike(f"%{language.strip()}%"))
    if genre:
        stmt = stmt.where(EventMetadata.genre.ilike(f"%{genre.strip()}%"))
    if format:
        stmt = stmt.where(EventMetadata.format.ilike(f"%{format.strip()}%"))
    if premiere is not None:
        stmt = stmt.where(EventMetadata.is_premiere.is_(premiere))
    if promoted is not None:
        stmt = stmt.where(EventMetadata.is_promoted.is_(promoted))
    if coming_soon is not None:
        stmt = stmt.where(EventMetadata.is_coming_soon.is_(coming_soon))
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Event.title.ilike(pattern),
                Event.venue.ilike(pattern),
                EventMetadata.city.ilike(pattern),
                EventMetadata.genre.ilike(pattern),
                EventMetadata.category.ilike(pattern),
                EventMetadata.cast_info.ilike(pattern),
            )
        )

    stmt = (
        stmt.group_by(Event.id, EventMetadata.event_id)
        .order_by(Event.start_time.asc())
        .limit(limit)
        .offset(offset)
    )
    rows = (await db.execute(stmt)).all()

    return [
        _build_event_response(event, meta, int(avail), min_p, max_p)
        for event, meta, avail, min_p, max_p in rows
    ]


@router.post("", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
async def create_event(
    payload: EventCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    role_val = (
        await db.execute(
            text("SELECT role FROM users WHERE id = :uid"), {"uid": current_user.id}
        )
    ).scalar_one_or_none() or "USER"
    is_admin = str(role_val).upper() == "ADMIN"

    event = Event(
        title=payload.title.strip(),
        description=payload.description.strip()
        or f"Hosted by {current_user.full_name} on Exclusium.",
        venue=payload.venue.strip(),
        start_time=payload.start_time,
        total_seats=60,
    )
    db.add(event)
    await db.flush()

    meta = EventMetadata(
        event_id=event.id,
        slug=_slugify(payload.title),
        city=payload.city.strip(),
        category=payload.category.strip(),
        subcategory=payload.subcategory.strip(),
        language=payload.language.strip(),
        genre=payload.genre.strip(),
        format=payload.format.strip(),
        certification=payload.certification.strip(),
        duration=payload.duration.strip(),
        rating=9.2,
        votes_label="New Listing",
        is_promoted=is_admin,  # Only ADMIN listings get promoted placement
        is_premiere=payload.category.strip().lower() == "stream",
        is_coming_soon=False,
        offer_tag=payload.offer_tag,
        banner_theme=payload.banner_theme.strip(),
        cast_info=payload.cast_info,
        poster_url=payload.poster_url.strip() if payload.poster_url else None,
    )
    db.add(meta)

    row_prices = {
        "A": Decimal(str(payload.vip_price)),
        "B": Decimal(str(payload.vip_price)),
        "C": Decimal(str(payload.ga_price)),
        "D": Decimal(str(payload.ga_price)),
        "E": Decimal(str(payload.balcony_price)),
        "F": Decimal(str(payload.balcony_price)),
    }
    seats = [
        Seat(
            event_id=event.id,
            row_label=row,
            seat_number=num,
            price=price,
            status=SeatStatus.AVAILABLE,
        )
        for row, price in row_prices.items()
        for num in range(1, 11)
    ]
    db.add_all(seats)
    await db.commit()
    await db.refresh(event)

    return _build_event_response(
        event=event,
        meta=meta,
        available_seats=60,
        min_price=min(row_prices.values()),
        max_price=max(row_prices.values()),
    )


@router.get("/{event_id}", response_model=EventResponse)
async def get_event(event_id: int, db: AsyncSession = Depends(get_db)):
    stmt = (
        select(
            Event,
            EventMetadata,
            func.count(Seat.id)
            .filter(Seat.status == SeatStatus.AVAILABLE)
            .label("available_seats"),
            func.min(Seat.price).label("min_price"),
            func.max(Seat.price).label("max_price"),
        )
        .outerjoin(EventMetadata, EventMetadata.event_id == Event.id)
        .outerjoin(Seat, Seat.event_id == Event.id)
        .where(Event.id == event_id)
        .group_by(Event.id, EventMetadata.event_id)
    )
    row = (await db.execute(stmt)).one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    event, meta, available_seats, min_p, max_p = row
    return _build_event_response(event, meta, int(available_seats), min_p, max_p)


@router.get("/{event_id}/seats", response_model=EventSeatsResponse)
async def get_event_seats(
    event_id: int,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User | None = Depends(get_optional_current_user),
):
    row = (
        await db.execute(
            select(Event, EventMetadata)
            .outerjoin(EventMetadata, EventMetadata.event_id == Event.id)
            .where(Event.id == event_id)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found",
        )

    event, meta = row
    seats_result = await db.execute(
        select(Seat)
        .where(Seat.event_id == event_id)
        .order_by(Seat.row_label.asc(), Seat.seat_number.asc())
    )
    seats = seats_result.scalars().all()

    active_holds = await get_event_holds_map(redis, event_id, [s.id for s in seats])

    seat_list: list[SeatResponse] = []
    available_count = 0

    for seat in seats:
        if seat.status == SeatStatus.BOOKED:
            seat_status = "BOOKED"
            held_by_me = False
            expires_at = None
        elif seat.id in active_holds:
            owner_id, hold_expires = active_holds[seat.id]
            seat_status = "HELD"
            held_by_me = current_user is not None and owner_id == current_user.id
            expires_at = hold_expires
        else:
            seat_status = "AVAILABLE"
            held_by_me = False
            expires_at = None
            available_count += 1

        seat_list.append(
            SeatResponse(
                id=seat.id,
                event_id=seat.event_id,
                row_label=seat.row_label,
                seat_number=seat.seat_number,
                label=f"{seat.row_label}{seat.seat_number}",
                price=float(seat.price),
                status=seat_status,
                held_by_me=held_by_me,
                expires_at=expires_at,
            )
        )

    prices = [s.price for s in seats]
    event_data = _build_event_response(
        event=event,
        meta=meta,
        available_seats=available_count,
        min_price=min(prices) if prices else 800.0,
        max_price=max(prices) if prices else 2500.0,
    )

    return EventSeatsResponse(event=event_data, seats=seat_list)