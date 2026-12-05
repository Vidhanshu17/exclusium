from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.exclusium import GiftCard, Offer, OfferRedemption


async def evaluate_promo_or_giftcard(
    db: AsyncSession,
    raw_code: str,
    order_amount: Decimal,
    user_id: int | None = None,
    lock_for_redeem: bool = False,
) -> tuple[bool, str, Decimal, Decimal, str, GiftCard | None, Offer | None]:
    """
    Validates an Offer promo code or GiftCard code against order_amount.
    Enforces expiry, global usage_limit, and per-user redemption caps.
    """
    code = raw_code.strip().upper()
    if not code:
        return False, "INVALID", Decimal("0.00"), order_amount, "Enter a code to apply", None, None

    # 1. Check Offers table
    offer_stmt = select(Offer).where(Offer.code == code, Offer.is_active.is_(True))
    if lock_for_redeem:
        offer_stmt = offer_stmt.with_for_update()
    offer = (await db.execute(offer_stmt)).scalar_one_or_none()

    if offer is not None:
        now = datetime.now(timezone.utc)
        if offer.expires_at is not None and offer.expires_at <= now:
            return (
                False,
                "OFFER",
                Decimal("0.00"),
                order_amount,
                f"Offer {code} has expired.",
                None,
                None,
            )

        if offer.usage_limit is not None and offer.times_used >= offer.usage_limit:
            return (
                False,
                "OFFER",
                Decimal("0.00"),
                order_amount,
                f"Offer {code} has reached its maximum redemption limit.",
                None,
                None,
            )

        if offer.one_per_user and user_id is not None:
            prior = (
                await db.execute(
                    select(OfferRedemption.id).where(
                        OfferRedemption.offer_id == offer.id,
                        OfferRedemption.user_id == user_id,
                    )
                )
            ).scalar_one_or_none()
            if prior is not None:
                return (
                    False,
                    "OFFER",
                    Decimal("0.00"),
                    order_amount,
                    f"You have already redeemed offer {code}.",
                    None,
                    None,
                )

        if order_amount < offer.min_amount:
            return (
                False,
                "OFFER",
                Decimal("0.00"),
                order_amount,
                f"Minimum ticket value ₹{int(offer.min_amount)} required for {code}",
                None,
                None,
            )

        if offer.discount_type.upper() == "PERCENT":
            discount = (order_amount * offer.discount_value / Decimal("100")).quantize(
                Decimal("0.01")
            )
            if offer.max_discount is not None and discount > offer.max_discount:
                discount = offer.max_discount
        else:
            discount = offer.discount_value

        discount = min(discount, order_amount)
        final_amount = max(Decimal("0.00"), order_amount - discount)
        return (
            True,
            "OFFER",
            discount,
            final_amount,
            f"Offer {code} applied! You save ₹{int(discount)}.",
            None,
            offer,
        )

    # 2. Check Gift Cards table
    gc_stmt = select(GiftCard).where(GiftCard.code == code)
    if lock_for_redeem:
        gc_stmt = gc_stmt.with_for_update()
    gc = (await db.execute(gc_stmt)).scalar_one_or_none()

    if gc is not None:
        if gc.remaining_balance <= Decimal("0.00"):
            return (
                False,
                "GIFT_CARD",
                Decimal("0.00"),
                order_amount,
                "This gift card has ₹0 remaining balance.",
                None,
                None,
            )
        discount = min(gc.remaining_balance, order_amount)
        final_amount = max(Decimal("0.00"), order_amount - discount)
        return (
            True,
            "GIFT_CARD",
            discount,
            final_amount,
            f"Gift Card {code} applied! ₹{int(discount)} deducted from card balance.",
            gc,
            None,
        )

    return (
        False,
        "INVALID",
        Decimal("0.00"),
        order_amount,
        f"Code '{code}' is not valid or has expired.",
        None,
        None,
    )