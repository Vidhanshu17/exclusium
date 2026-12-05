from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class EventResponse(BaseModel):
    id: int
    title: str
    description: str | None = None
    venue: str
    start_time: datetime
    total_seats: int
    available_seats: int

    slug: str = ""
    city: str = "Delhi-NCR"
    category: str = "Events"
    subcategory: str = "Live"
    language: str = "Hindi, English"
    genre: str = "Entertainment"
    format: str = "Live"
    certification: str = "U"
    duration: str = "2h 30m"
    rating: float = 9.0
    votes_label: str = "12.5K+ Votes"
    is_promoted: bool = False
    is_premiere: bool = False
    is_coming_soon: bool = False
    offer_tag: str | None = None
    banner_theme: str = "coral"
    cast_info: str | None = None
    poster_url: str | None = None
    min_price: float = 800.0
    max_price: float = 2500.0

    model_config = ConfigDict(from_attributes=True)


class EventCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=1000)
    venue: str = Field(min_length=3, max_length=200)
    city: str = Field(min_length=2, max_length=80)
    category: str = Field(default="Events", max_length=40)
    subcategory: str = Field(default="Live", max_length=60)
    language: str = Field(default="Hindi, English", max_length=120)
    genre: str = Field(default="Live Show", max_length=120)
    format: str = Field(default="Live", max_length=80)
    certification: str = Field(default="U", max_length=20)
    duration: str = Field(default="2h 30m", max_length=30)
    start_time: datetime
    vip_price: float = Field(default=2500.0, gt=0)
    ga_price: float = Field(default=1500.0, gt=0)
    balcony_price: float = Field(default=800.0, gt=0)
    banner_theme: str = Field(default="coral", max_length=30)
    cast_info: str | None = Field(default=None, max_length=255)
    offer_tag: str | None = Field(default=None, max_length=80)
    poster_url: str | None = Field(default=None, max_length=500)


class CitySummaryResponse(BaseModel):
    name: str
    event_count: int
    popular: bool = True


class ShowtimeItem(BaseModel):
    event_id: int
    venue: str
    city: str
    start_time: datetime
    format: str
    language: str
    available_seats: int
    total_seats: int
    min_price: float
    max_price: float


class ShowDetailResponse(BaseModel):
    slug: str
    title: str
    description: str | None = None
    category: str
    subcategory: str
    language: str
    genre: str
    format: str
    certification: str
    duration: str
    rating: float
    votes_label: str
    is_promoted: bool
    is_premiere: bool
    is_coming_soon: bool
    offer_tag: str | None = None
    banner_theme: str
    cast_info: str | None = None
    poster_url: str | None = None
    cities: list[str]
    showtimes: list[ShowtimeItem]


class SeatResponse(BaseModel):
    id: int
    event_id: int
    row_label: str
    seat_number: int
    label: str
    price: float
    status: str
    held_by_me: bool = False
    expires_at: datetime | None = None


class EventSeatsResponse(BaseModel):
    event: EventResponse
    seats: list[SeatResponse]