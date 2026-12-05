import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models import Event

Base = Event.__bases__[0]


class EventMetadata(Base):
    __tablename__ = "event_metadata"

    event_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    slug: Mapped[str] = mapped_column(String(160), index=True, default="")
    city: Mapped[str] = mapped_column(String(80), index=True, default="Delhi-NCR")
    category: Mapped[str] = mapped_column(String(40), index=True, default="Events")
    subcategory: Mapped[str] = mapped_column(String(60), default="Live")
    language: Mapped[str] = mapped_column(String(120), default="Hindi, English")
    genre: Mapped[str] = mapped_column(String(120), default="Entertainment")
    format: Mapped[str] = mapped_column(String(80), default="Live")
    certification: Mapped[str] = mapped_column(String(20), default="U")
    duration: Mapped[str] = mapped_column(String(30), default="2h 30m")
    rating: Mapped[float] = mapped_column(Float, default=9.0)
    votes_label: Mapped[str] = mapped_column(String(40), default="12.5K+ Votes")
    is_promoted: Mapped[bool] = mapped_column(Boolean, default=False)
    is_premiere: Mapped[bool] = mapped_column(Boolean, default=False)
    is_coming_soon: Mapped[bool] = mapped_column(Boolean, default=False)
    offer_tag: Mapped[str | None] = mapped_column(String(80), nullable=True)
    banner_theme: Mapped[str] = mapped_column(String(30), default="coral")
    cast_info: Mapped[str | None] = mapped_column(String(255), nullable=True)
    poster_url: Mapped[str | None] = mapped_column(String(500), nullable=True)


class Offer(Base):
    __tablename__ = "offers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(String(255))
    discount_type: Mapped[str] = mapped_column(String(20), default="FLAT")
    discount_value: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    min_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    max_discount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    category_tag: Mapped[str] = mapped_column(String(40), default="All")
    badge_color: Mapped[str] = mapped_column(String(20), default="coral")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    usage_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    times_used: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    one_per_user: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")


class OfferRedemption(Base):
    __tablename__ = "offer_redemptions"
    __table_args__ = (
        UniqueConstraint("offer_id", "user_id", name="uq_offer_redemption_user"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    offer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("offers.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    redeemed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class GiftCard(Base):
    __tablename__ = "gift_cards"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    buyer_user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    recipient_name: Mapped[str] = mapped_column(String(120))
    recipient_email: Mapped[str] = mapped_column(String(255))
    message: Mapped[str | None] = mapped_column(String(255), nullable=True)
    card_type: Mapped[str] = mapped_column(String(20), default="E_GIFT")
    theme: Mapped[str] = mapped_column(String(60), default="Entertaining Gifts")
    template_title: Mapped[str] = mapped_column(String(120))
    initial_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    remaining_balance: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )