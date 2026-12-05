from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, Header, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.redis import get_redis
from app.models import Booking, BookingStatus, Event, IdempotencyKey, Seat, SeatStatus, User
from app.models.exclusium import EventMetadata, OfferRedemption
from app.schemas.booking import (
    BatchBookingConfirmRequest,
    BatchBookingResponse,
    BookingConfirmRequest,
    BookingResponse,
    SeatHoldResponse,
    SeatReleaseResponse,
    SignedTicketResponse,
    TicketVerifyRequest,
    TicketVerifyResponse,
)
from app.services.discounts import evaluate_promo_or_giftcard
from app.services.locks import acquire_seat_hold, get_seat_hold, release_seat_hold
from app.services.ratelimit import (
    MAX_ACTIVE_HOLDS_PER_USER_PER_EVENT,
    count_user_active_holds,
)
from app.services.realtime import publish_seat_update
from app.services.tickets import (
    compute_request_hash,
    sign_ticket,
    verify_ticket_signature,
)

router = APIRouter(tags=["Holds & Bookings"])


async def _lookup_idempotency(
    db: AsyncSession,
    idempotency_key: str,
    user_id: int,
    expected_hash: str,
) -> JSONResponse | None:
    row = (
        await db.execute(
            text(
                "SELECT response_code, response_body, request_hash "
                "FROM idempotency_keys "
                "WHERE key = :k AND user_id = :uid"
            ),
            {"k": idempotency_key, "uid": user_id},
        )
    ).mappings().one_or_none()
    if row is None:
        return None
    saved_hash = row["request_hash"]
    if saved_hash is not None and saved_hash != expected_hash:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Idempotency-Key was already used with a different request payload",
        )
    return JSONResponse(
        status_code=row["response_code"],
        content=row["response_body"],
    )


async def _save_idempotency_metadata(
    db: AsyncSession,
    idempotency_key: str,
    user_id: int,
    request_hash: str,
) -> None:
    expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
    await db.execute(
        text(
            "UPDATE idempotency_keys "
            "SET request_hash = :rh, expires_at = :exp "
            "WHERE key = :k AND user_id = :uid"
        ),
        {
            "rh": request_hash,
            "exp": expires_at,
            "k": idempotency_key,
            "uid": user_id,
        },
    )


@router.post(
    "/events/{event_id}/seats/{seat_id}/hold",
    response_model=SeatHoldResponse,
)
async def hold_seat(
    event_id: int,
    seat_id: int,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    # Acquire atomic NX lock FIRST so losing threads reject in <1ms without scanning Redis
    acquired, expires_at, ttl_seconds = await acquire_seat_hold(
        redis=redis,
        event_id=event_id,
        seat_id=seat_id,
        user_id=current_user.id,
    )
    if not acquired or expires_at is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seat is currently held by another user",
        )

    try:
        result = await db.execute(
            select(Seat).where(Seat.id == seat_id, Seat.event_id == event_id)
        )
        seat = result.scalar_one_or_none()
        if seat is None:
            await release_seat_hold(redis, event_id, seat_id, current_user.id)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Seat not found for this event",
            )

        if seat.status == SeatStatus.BOOKED:
            await release_seat_hold(redis, event_id, seat_id, current_user.id)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Seat is already booked",
            )

        # Anti-scalper cap: max 6 concurrent holds per user per event (includes this newly acquired lock)
        active_count = await count_user_active_holds(redis, event_id, current_user.id)
        if active_count > MAX_ACTIVE_HOLDS_PER_USER_PER_EVENT:
            await release_seat_hold(redis, event_id, seat_id, current_user.id)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Hold limit reached: maximum {MAX_ACTIVE_HOLDS_PER_USER_PER_EVENT} active seat holds per event",
            )
    except HTTPException:
        raise
    except Exception:
        await release_seat_hold(redis, event_id, seat_id, current_user.id)
        raise

    await publish_seat_update(
        redis=redis,
        event_id=event_id,
        seat_id=seat_id,
        status="HELD",
        held_by_user_id=current_user.id,
        expires_at=expires_at,
    )

    return SeatHoldResponse(
        event_id=event_id,
        seat_id=seat_id,
        seat_label=f"{seat.row_label}{seat.seat_number}",
        status="HELD",
        held_by_me=True,
        expires_at=expires_at,
        ttl_seconds=ttl_seconds,
    )


@router.delete(
    "/events/{event_id}/seats/{seat_id}/hold",
    response_model=SeatReleaseResponse,
)
async def release_hold(
    event_id: int,
    seat_id: int,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Seat).where(Seat.id == seat_id, Seat.event_id == event_id)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seat not found for this event",
        )

    released = await release_seat_hold(
        redis=redis,
        event_id=event_id,
        seat_id=seat_id,
        user_id=current_user.id,
    )
    if not released:
        owner_id, _ = await get_seat_hold(redis, event_id, seat_id)
        if owner_id is not None and owner_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot release a seat held by another user",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active hold found for this seat",
        )

    await publish_seat_update(
        redis=redis,
        event_id=event_id,
        seat_id=seat_id,
        status="AVAILABLE",
    )

    return SeatReleaseResponse(
        event_id=event_id,
        seat_id=seat_id,
        status="AVAILABLE",
    )


@router.post(
    "/bookings/confirm",
    response_model=BookingResponse,
    status_code=status.HTTP_201_CREATED,
)
async def confirm_booking(
    payload: BookingConfirmRequest,
    idempotency_key: str = Header(
        ..., alias="Idempotency-Key", min_length=1, max_length=128
    ),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    req_hash = compute_request_hash(
        {
            "event_id": payload.event_id,
            "seat_id": payload.seat_id,
            "promo_code": (payload.promo_code or "").strip().upper(),
        }
    )

    replay = await _lookup_idempotency(db, idempotency_key, current_user.id, req_hash)
    if replay is not None:
        return replay

    owner_id, _ = await get_seat_hold(redis, payload.event_id, payload.seat_id)
    if owner_id is None:
        replay_after_race = await _lookup_idempotency(
            db, idempotency_key, current_user.id, req_hash
        )
        if replay_after_race is not None:
            return replay_after_race
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Your seat hold has expired or was not acquired. Please hold the seat first.",
        )
    if owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seat is currently held by another user",
        )

    seat_result = await db.execute(
        select(Seat)
        .where(Seat.id == payload.seat_id, Seat.event_id == payload.event_id)
        .with_for_update()
    )
    seat = seat_result.scalar_one_or_none()
    if seat is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Seat not found for this event",
        )

    replay_after_lock = await _lookup_idempotency(
        db, idempotency_key, current_user.id, req_hash
    )
    if replay_after_lock is not None:
        return replay_after_lock

    if seat.status == SeatStatus.BOOKED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seat is already booked",
        )

    final_amount = Decimal(str(seat.price))
    gift_card_to_deduct = None
    offer_to_redeem = None
    discount_amount = Decimal("0.00")

    if payload.promo_code and payload.promo_code.strip():
        valid, code_type, discount_amount, final_amount, msg, gc_obj, offer_obj = (
            await evaluate_promo_or_giftcard(
                db=db,
                raw_code=payload.promo_code,
                order_amount=final_amount,
                user_id=current_user.id,
                lock_for_redeem=True,
            )
        )
        if not valid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=msg,
            )
        if code_type == "GIFT_CARD" and gc_obj is not None:
            gift_card_to_deduct = gc_obj
        elif code_type == "OFFER" and offer_obj is not None:
            offer_to_redeem = offer_obj

    event = (await db.execute(select(Event).where(Event.id == payload.event_id))).scalar_one()
    poster_url = (
        await db.execute(
            select(EventMetadata.poster_url).where(EventMetadata.event_id == event.id)
        )
    ).scalar_one_or_none()

    seat.status = SeatStatus.BOOKED
    if gift_card_to_deduct is not None:
        gift_card_to_deduct.remaining_balance = max(
            Decimal("0.00"), gift_card_to_deduct.remaining_balance - discount_amount
        )
    if offer_to_redeem is not None:
        offer_to_redeem.times_used = int(offer_to_redeem.times_used or 0) + 1
        if offer_to_redeem.one_per_user:
            db.add(OfferRedemption(offer_id=offer_to_redeem.id, user_id=current_user.id))

    booking = Booking(
        user_id=current_user.id,
        event_id=payload.event_id,
        seat_id=seat.id,
        amount=final_amount,
        status=BookingStatus.CONFIRMED,
    )
    db.add(booking)

    try:
        await db.flush()
        await db.refresh(booking)

        response_model = BookingResponse(
            id=booking.id,
            event_id=event.id,
            event_title=event.title,
            venue=event.venue,
            start_time=event.start_time,
            seat_id=seat.id,
            seat_label=f"{seat.row_label}{seat.seat_number}",
            amount=float(booking.amount),
            status=booking.status.value,
            created_at=booking.created_at,
            poster_url=poster_url,
            checked_in_at=None,
        )
        response_body = response_model.model_dump(mode="json")

        db.add(
            IdempotencyKey(
                key=idempotency_key,
                user_id=current_user.id,
                response_code=status.HTTP_201_CREATED,
                response_body=response_body,
            )
        )
        await db.flush()
        await _save_idempotency_metadata(db, idempotency_key, current_user.id, req_hash)
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        replay_on_err = await _lookup_idempotency(
            db, idempotency_key, current_user.id, req_hash
        )
        if replay_on_err is not None:
            return replay_on_err
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Seat could not be booked due to a concurrent update",
        ) from exc

    await release_seat_hold(redis, payload.event_id, payload.seat_id, current_user.id)
    await publish_seat_update(
        redis=redis,
        event_id=payload.event_id,
        seat_id=payload.seat_id,
        status="BOOKED",
    )

    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content=response_body,
    )


@router.post(
    "/bookings/confirm-batch",
    response_model=BatchBookingResponse,
    status_code=status.HTTP_201_CREATED,
)
async def confirm_batch_booking(
    payload: BatchBookingConfirmRequest,
    idempotency_key: str = Header(
        ..., alias="Idempotency-Key", min_length=1, max_length=128
    ),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    sorted_seat_ids = sorted(set(payload.seat_ids))
    req_hash = compute_request_hash(
        {
            "event_id": payload.event_id,
            "seat_ids": sorted_seat_ids,
            "promo_code": (payload.promo_code or "").strip().upper(),
        }
    )

    replay = await _lookup_idempotency(db, idempotency_key, current_user.id, req_hash)
    if replay is not None:
        return replay

    for sid in sorted_seat_ids:
        owner_id, _ = await get_seat_hold(redis, payload.event_id, sid)
        if owner_id is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Hold expired or missing for seat_id={sid}. Hold all seats before checkout.",
            )
        if owner_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Seat {sid} is currently held by another user",
            )

    seats = (
        await db.execute(
            select(Seat)
            .where(Seat.event_id == payload.event_id, Seat.id.in_(sorted_seat_ids))
            .order_by(Seat.id.asc())
            .with_for_update()
        )
    ).scalars().all()

    if len(seats) != len(sorted_seat_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more requested seats do not belong to this event",
        )

    for seat in seats:
        if seat.status == SeatStatus.BOOKED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Seat {seat.row_label}{seat.seat_number} is already booked",
            )

    gross_total = sum((Decimal(str(s.price)) for s in seats), Decimal("0.00"))
    discount_amount = Decimal("0.00")
    net_total = gross_total
    gift_card_to_deduct = None
    offer_to_redeem = None

    if payload.promo_code and payload.promo_code.strip():
        valid, code_type, discount_amount, net_total, msg, gc_obj, offer_obj = (
            await evaluate_promo_or_giftcard(
                db=db,
                raw_code=payload.promo_code,
                order_amount=gross_total,
                user_id=current_user.id,
                lock_for_redeem=True,
            )
        )
        if not valid:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
        if code_type == "GIFT_CARD" and gc_obj is not None:
            gift_card_to_deduct = gc_obj
        elif code_type == "OFFER" and offer_obj is not None:
            offer_to_redeem = offer_obj

    event = (await db.execute(select(Event).where(Event.id == payload.event_id))).scalar_one()
    poster_url = (
        await db.execute(
            select(EventMetadata.poster_url).where(EventMetadata.event_id == event.id)
        )
    ).scalar_one_or_none()

    remaining_discount = discount_amount
    created_bookings: list[tuple[Booking, Seat]] = []

    for idx, seat in enumerate(seats):
        seat_price = Decimal(str(seat.price))
        if idx == len(seats) - 1:
            seat_disc = min(seat_price, remaining_discount)
        else:
            share = (
                (discount_amount * seat_price / gross_total).quantize(Decimal("0.01"))
                if gross_total > 0
                else Decimal("0.00")
            )
            seat_disc = min(seat_price, remaining_discount, share)
        remaining_discount -= seat_disc

        seat.status = SeatStatus.BOOKED
        b = Booking(
            user_id=current_user.id,
            event_id=payload.event_id,
            seat_id=seat.id,
            amount=max(Decimal("0.00"), seat_price - seat_disc),
            status=BookingStatus.CONFIRMED,
        )
        db.add(b)
        created_bookings.append((b, seat))

    if gift_card_to_deduct is not None:
        gift_card_to_deduct.remaining_balance = max(
            Decimal("0.00"), gift_card_to_deduct.remaining_balance - discount_amount
        )
    if offer_to_redeem is not None:
        offer_to_redeem.times_used = int(offer_to_redeem.times_used or 0) + 1
        if offer_to_redeem.one_per_user:
            db.add(OfferRedemption(offer_id=offer_to_redeem.id, user_id=current_user.id))

    try:
        await db.flush()
        booking_items: list[BookingResponse] = []
        for b, seat in created_bookings:
            await db.refresh(b)
            booking_items.append(
                BookingResponse(
                    id=b.id,
                    event_id=event.id,
                    event_title=event.title,
                    venue=event.venue,
                    start_time=event.start_time,
                    seat_id=seat.id,
                    seat_label=f"{seat.row_label}{seat.seat_number}",
                    amount=float(b.amount),
                    status=b.status.value,
                    created_at=b.created_at,
                    poster_url=poster_url,
                    checked_in_at=None,
                )
            )

        batch_response = BatchBookingResponse(
            event_id=event.id,
            total_amount=float(net_total),
            discount_amount=float(discount_amount),
            bookings=booking_items,
        )
        response_body = batch_response.model_dump(mode="json")

        db.add(
            IdempotencyKey(
                key=idempotency_key,
                user_id=current_user.id,
                response_code=status.HTTP_201_CREATED,
                response_body=response_body,
            )
        )
        await db.flush()
        await _save_idempotency_metadata(db, idempotency_key, current_user.id, req_hash)
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        replay_on_err = await _lookup_idempotency(
            db, idempotency_key, current_user.id, req_hash
        )
        if replay_on_err is not None:
            return replay_on_err
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="One or more seats could not be booked due to a concurrent update",
        ) from exc

    for sid in sorted_seat_ids:
        await release_seat_hold(redis, payload.event_id, sid, current_user.id)
        await publish_seat_update(
            redis=redis,
            event_id=payload.event_id,
            seat_id=sid,
            status="BOOKED",
        )

    return JSONResponse(status_code=status.HTTP_201_CREATED, content=response_body)


@router.post("/bookings/{booking_id}/cancel", response_model=BookingResponse)
async def cancel_booking(
    booking_id: UUID,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
):
    """ACID booking cancellation: locks Booking without outer joins, releases seat back to AVAILABLE."""
    booking = (
        await db.execute(
            select(Booking)
            .where(Booking.id == booking_id)
            .with_for_update()
        )
    ).scalar_one_or_none()

    if booking is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )

    role_val = (
        await db.execute(
            text("SELECT role FROM users WHERE id = :uid"), {"uid": current_user.id}
        )
    ).scalar_one_or_none() or "USER"
    if booking.user_id != current_user.id and str(role_val).upper() != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to cancel this booking",
        )

    if str(booking.status.value).upper() == "CANCELLED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Booking is already cancelled",
        )

    checked_in_at = (
        await db.execute(
            text("SELECT checked_in_at FROM bookings WHERE id = :bid"),
            {"bid": booking_id},
        )
    ).scalar_one_or_none()
    if checked_in_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot cancel a ticket that has already been checked in",
        )

    seat = (
        await db.execute(
            select(Seat).where(Seat.id == booking.seat_id).with_for_update()
        )
    ).scalar_one()
    event = (
        await db.execute(select(Event).where(Event.id == booking.event_id))
    ).scalar_one()

    booking.status = BookingStatus.CANCELLED
    seat.status = SeatStatus.AVAILABLE
    await db.commit()
    await db.refresh(booking)

    await publish_seat_update(
        redis=redis,
        event_id=booking.event_id,
        seat_id=booking.seat_id,
        status="AVAILABLE",
    )

    poster_url = (
        await db.execute(
            select(EventMetadata.poster_url).where(
                EventMetadata.event_id == booking.event_id
            )
        )
    ).scalar_one_or_none()

    return BookingResponse(
        id=booking.id,
        event_id=booking.event_id,
        event_title=event.title,
        venue=event.venue,
        start_time=event.start_time,
        seat_id=booking.seat_id,
        seat_label=f"{seat.row_label}{seat.seat_number}",
        amount=float(booking.amount),
        status=booking.status.value,
        created_at=booking.created_at,
        poster_url=poster_url,
        checked_in_at=None,
    )


@router.get("/bookings/{booking_id}/ticket", response_model=SignedTicketResponse)
async def get_signed_ticket(
    booking_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    booking = (
        await db.execute(
            select(Booking)
            .options(joinedload(Booking.event), joinedload(Booking.seat))
            .where(Booking.id == booking_id)
        )
    ).scalar_one_or_none()
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found")

    role_val = (
        await db.execute(
            text("SELECT role FROM users WHERE id = :uid"), {"uid": current_user.id}
        )
    ).scalar_one_or_none() or "USER"
    if booking.user_id != current_user.id and str(role_val).upper() != "ADMIN":
        raise HTTPException(status_code=403, detail="Not authorized to view this ticket")

    if str(booking.status.value).upper() != "CONFIRMED":
        raise HTTPException(status_code=409, detail="Ticket is not active")

    checked_in_at = (
        await db.execute(
            text("SELECT checked_in_at FROM bookings WHERE id = :bid"),
            {"bid": booking_id},
        )
    ).scalar_one_or_none()

    payload_str, sig = sign_ticket(
        booking_id=booking.id,
        event_id=booking.event_id,
        seat_id=booking.seat_id,
        user_id=booking.user_id,
    )
    return SignedTicketResponse(
        booking_id=booking.id,
        event_title=booking.event.title,
        seat_label=f"{booking.seat.row_label}{booking.seat.seat_number}",
        payload=payload_str,
        signature=sig,
        checked_in_at=checked_in_at,
    )


@router.post("/bookings/verify-ticket", response_model=TicketVerifyResponse)
async def verify_and_checkin_ticket(
    req: TicketVerifyRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ok, parsed = verify_ticket_signature(req.payload, req.signature)
    if not ok or parsed is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or tampered ticket signature",
        )

    row = (
        await db.execute(
            text(
                "SELECT id, user_id, event_id, seat_id, status::text AS status, checked_in_at "
                "FROM bookings WHERE id = :bid FOR UPDATE"
            ),
            {"bid": parsed["booking_id"]},
        )
    ).mappings().one_or_none()

    if row is None:
        raise HTTPException(status_code=404, detail="Ticket booking not found")

    if (
        row["event_id"] != parsed["event_id"]
        or row["seat_id"] != parsed["seat_id"]
        or row["user_id"] != parsed["user_id"]
    ):
        raise HTTPException(status_code=400, detail="Ticket payload mismatch")

    if str(row["status"]).upper() != "CONFIRMED":
        raise HTTPException(status_code=409, detail="Ticket has been cancelled")

    if row["checked_in_at"] is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Duplicate scan rejected: ticket already checked in at {row['checked_in_at']}",
        )

    now = datetime.now(timezone.utc)
    await db.execute(
        text("UPDATE bookings SET checked_in_at = :ts WHERE id = :bid"),
        {"ts": now, "bid": parsed["booking_id"]},
    )
    await db.commit()

    return TicketVerifyResponse(
        valid=True,
        booking_id=parsed["booking_id"],
        event_id=row["event_id"],
        seat_id=row["seat_id"],
        status="CHECKED_IN",
        checked_in_at=now,
        message="Ticket verified and checked in successfully",
    )


@router.get("/bookings/me", response_model=list[BookingResponse])
async def get_my_bookings(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Booking)
        .options(joinedload(Booking.event), joinedload(Booking.seat))
        .where(Booking.user_id == current_user.id)
        .order_by(Booking.created_at.desc())
    )
    bookings = result.scalars().all()

    event_ids = list({b.event_id for b in bookings})
    poster_map: dict[int, str | None] = {}
    if event_ids:
        meta_rows = (
            await db.execute(
                select(EventMetadata.event_id, EventMetadata.poster_url).where(
                    EventMetadata.event_id.in_(event_ids)
                )
            )
        ).all()
        poster_map = {eid: url for eid, url in meta_rows}

    checkin_map: dict[UUID, datetime | None] = {}
    if bookings:
        c_rows = (
            await db.execute(
                text(
                    "SELECT id, checked_in_at FROM bookings WHERE user_id = :uid"
                ),
                {"uid": current_user.id},
            )
        ).all()
        checkin_map = {bid: ts for bid, ts in c_rows}

    return [
        BookingResponse(
            id=b.id,
            event_id=b.event_id,
            event_title=b.event.title,
            venue=b.event.venue,
            start_time=b.event.start_time,
            seat_id=b.seat_id,
            seat_label=f"{b.seat.row_label}{b.seat.seat_number}",
            amount=float(b.amount),
            status=b.status.value,
            created_at=b.created_at,
            poster_url=poster_map.get(b.event_id),
            checked_in_at=checkin_map.get(b.id),
        )
        for b in bookings
    ]