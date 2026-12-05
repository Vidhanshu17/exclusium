import secrets
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_optional_current_user
from app.core.database import get_db
from app.models import User
from app.models.exclusium import GiftCard, Offer
from app.schemas.commerce import (
    GiftCardPurchaseRequest,
    GiftCardResponse,
    GiftCardTemplateResponse,
    OfferResponse,
    PromoValidateRequest,
    PromoValidateResponse,
)
from app.services.discounts import evaluate_promo_or_giftcard
from app.services.ratelimit import rate_limit

router = APIRouter(tags=["Offers & Gift Cards"])

GIFT_CARD_TEMPLATES: list[GiftCardTemplateResponse] = [
    GiftCardTemplateResponse(
        id="best-partner",
        title="Best Partner!",
        subtitle="Movie nights, stadium dates & front-row vibes",
        theme="Made with Love",
        card_type="E_GIFT",
        accent="coral",
        emoji="💑",
    ),
    GiftCardTemplateResponse(
        id="best-bestie",
        title="Best Bestie!",
        subtitle="Concerts, comedy clubs & spontaneous weekend drops",
        theme="Made with Love",
        card_type="E_GIFT",
        accent="purple",
        emoji="🎸",
    ),
    GiftCardTemplateResponse(
        id="support-system",
        title="My Support System!",
        subtitle="Treat the squad to IMAX & live gigs",
        theme="Made with Love",
        card_type="E_GIFT",
        accent="gold",
        emoji="🙌",
    ),
    GiftCardTemplateResponse(
        id="forever-fun",
        title="Forever My Fun!",
        subtitle="Non-stop shows, plays & weekend adventures",
        theme="Entertaining Gifts",
        card_type="E_GIFT",
        accent="teal",
        emoji="🎢",
    ),
    GiftCardTemplateResponse(
        id="happy-place",
        title="You're My Happy Place!",
        subtitle="Redeemable across every Exclusium venue",
        theme="Made with Love",
        card_type="E_GIFT",
        accent="coral",
        emoji="✨",
    ),
    GiftCardTemplateResponse(
        id="birthday-drop",
        title="You're Older!",
        subtitle="Birthday pass for movies, comedy & concerts",
        theme="Celebrations",
        card_type="E_GIFT",
        accent="gold",
        emoji="🎂",
    ),
    GiftCardTemplateResponse(
        id="vip-box-pass",
        title="VIP Collector Box",
        subtitle="Embossed comic-edition physical pass delivered in 48h",
        theme="Entertaining Gifts",
        card_type="PHYSICAL",
        accent="midnight",
        emoji="🎁",
    ),
    GiftCardTemplateResponse(
        id="festival-edition",
        title="Festival Season Pass",
        subtitle="Physical holographic card for music & sports fans",
        theme="Celebrations",
        card_type="PHYSICAL",
        accent="emerald",
        emoji="🎟️",
    ),
]


def _generate_gift_code() -> str:
    p1 = secrets.token_hex(2).upper()
    p2 = secrets.token_hex(2).upper()
    return f"EXCL-{p1}-{p2}"


@router.get("/offers", response_model=list[OfferResponse])
async def list_offers(db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(Offer).where(Offer.is_active.is_(True)).order_by(Offer.id.asc())
    )
    offers = res.scalars().all()
    return [
        OfferResponse(
            id=o.id,
            code=o.code,
            title=o.title,
            description=o.description,
            discount_type=o.discount_type,
            discount_value=float(o.discount_value),
            min_amount=float(o.min_amount),
            max_discount=float(o.max_discount) if o.max_discount is not None else None,
            category_tag=o.category_tag,
            badge_color=o.badge_color,
        )
        for o in offers
    ]


@router.post(
    "/offers/validate",
    response_model=PromoValidateResponse,
    dependencies=[Depends(rate_limit("offers_validate", limit=20, window_seconds=60))],
)
async def validate_promo_code(
    payload: PromoValidateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user),
):
    valid, code_type, discount, final_amt, msg, _, _ = await evaluate_promo_or_giftcard(
        db=db,
        raw_code=payload.code,
        order_amount=Decimal(str(payload.amount)),
        user_id=current_user.id if current_user else None,
        lock_for_redeem=False,
    )
    return PromoValidateResponse(
        valid=valid,
        code=payload.code.strip().upper(),
        code_type=code_type,
        discount_amount=float(discount),
        final_amount=float(final_amt),
        message=msg,
    )


@router.get("/gift-cards/templates", response_model=list[GiftCardTemplateResponse])
async def list_gift_card_templates():
    return GIFT_CARD_TEMPLATES


@router.post(
    "/gift-cards/purchase",
    response_model=GiftCardResponse,
    status_code=status.HTTP_201_CREATED,
)
async def purchase_gift_card(
    payload: GiftCardPurchaseRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tpl = next((t for t in GIFT_CARD_TEMPLATES if t.id == payload.template_id), None)
    if tpl is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Gift card template not found",
        )

    amt = Decimal(str(payload.amount)).quantize(Decimal("0.01"))
    gc = GiftCard(
        code=_generate_gift_code(),
        buyer_user_id=current_user.id,
        recipient_name=payload.recipient_name.strip(),
        recipient_email=payload.recipient_email.lower(),
        message=payload.message.strip() if payload.message else None,
        card_type=payload.card_type.upper(),
        theme=tpl.theme,
        template_title=tpl.title,
        initial_amount=amt,
        remaining_balance=amt,
    )
    db.add(gc)
    await db.commit()
    await db.refresh(gc)

    return GiftCardResponse(
        id=gc.id,
        code=gc.code,
        recipient_name=gc.recipient_name,
        recipient_email=gc.recipient_email,
        message=gc.message,
        card_type=gc.card_type,
        theme=gc.theme,
        template_title=gc.template_title,
        initial_amount=float(gc.initial_amount),
        remaining_balance=float(gc.remaining_balance),
        created_at=gc.created_at,
    )


@router.get("/gift-cards/me", response_model=list[GiftCardResponse])
async def list_my_gift_cards(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    res = await db.execute(
        select(GiftCard)
        .where(GiftCard.buyer_user_id == current_user.id)
        .order_by(GiftCard.created_at.desc())
    )
    cards = res.scalars().all()
    return [
        GiftCardResponse(
            id=gc.id,
            code=gc.code,
            recipient_name=gc.recipient_name,
            recipient_email=gc.recipient_email,
            message=gc.message,
            card_type=gc.card_type,
            theme=gc.theme,
            template_title=gc.template_title,
            initial_amount=float(gc.initial_amount),
            remaining_balance=float(gc.remaining_balance),
            created_at=gc.created_at,
        )
        for gc in cards
    ]