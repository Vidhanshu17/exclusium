from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class SeatHoldResponse(BaseModel):
    event_id: int
    seat_id: int
    seat_label: str
    status: str = "HELD"
    held_by_me: bool = True
    expires_at: datetime
    ttl_seconds: int


class SeatReleaseResponse(BaseModel):
    event_id: int
    seat_id: int
    status: str = "AVAILABLE"


class BookingConfirmRequest(BaseModel):
    event_id: int
    seat_id: int
    promo_code: str | None = None


class BatchBookingConfirmRequest(BaseModel):
    event_id: int
    seat_ids: list[int] = Field(min_length=1, max_length=6)
    promo_code: str | None = None


class BookingResponse(BaseModel):
    id: UUID
    event_id: int
    event_title: str
    venue: str
    start_time: datetime
    seat_id: int
    seat_label: str
    amount: float
    status: str
    created_at: datetime
    poster_url: str | None = None
    checked_in_at: datetime | None = None


class BatchBookingResponse(BaseModel):
    event_id: int
    total_amount: float
    discount_amount: float
    bookings: list[BookingResponse]


class SignedTicketResponse(BaseModel):
    booking_id: UUID
    event_title: str
    seat_label: str
    payload: str
    signature: str
    checked_in_at: datetime | None = None


class TicketVerifyRequest(BaseModel):
    payload: str = Field(min_length=10, max_length=255)
    signature: str = Field(min_length=32, max_length=128)


class TicketVerifyResponse(BaseModel):
    valid: bool
    booking_id: UUID
    event_id: int
    seat_id: int
    status: str
    checked_in_at: datetime
    message: str