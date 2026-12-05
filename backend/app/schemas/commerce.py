from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class OfferResponse(BaseModel):
    id: int
    code: str
    title: str
    description: str
    discount_type: str
    discount_value: float
    min_amount: float
    max_discount: float | None = None
    category_tag: str
    badge_color: str

    model_config = ConfigDict(from_attributes=True)


class PromoValidateRequest(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    amount: float = Field(gt=0)


class PromoValidateResponse(BaseModel):
    valid: bool
    code: str
    code_type: str  # OFFER | GIFT_CARD | INVALID
    discount_amount: float
    final_amount: float
    message: str


class GiftCardTemplateResponse(BaseModel):
    id: str
    title: str
    subtitle: str
    theme: str
    card_type: str  # E_GIFT | PHYSICAL
    accent: str
    emoji: str


class GiftCardPurchaseRequest(BaseModel):
    template_id: str
    card_type: str = Field(default="E_GIFT")
    amount: float = Field(ge=250, le=25000)
    recipient_name: str = Field(min_length=2, max_length=120)
    recipient_email: EmailStr
    message: str | None = Field(default=None, max_length=255)


class GiftCardResponse(BaseModel):
    id: UUID
    code: str
    recipient_name: str
    recipient_email: str
    message: str | None = None
    card_type: str
    theme: str
    template_title: str
    initial_amount: float
    remaining_balance: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)