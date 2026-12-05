import hashlib
import hmac
import json
from uuid import UUID

from app.core.config import settings


def _signing_secret() -> bytes:
    secret = (
        getattr(settings, "TICKET_HMAC_SECRET", None)
        or getattr(settings, "JWT_SECRET_KEY", None)
        or getattr(settings, "JWT_SECRET", None)
        or getattr(settings, "SECRET_KEY", None)
        or "exclusium-ticket-hmac-secret"
    )
    return str(secret).encode("utf-8")


def compute_request_hash(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def sign_ticket(
    booking_id: UUID | str,
    event_id: int,
    seat_id: int,
    user_id: int,
) -> tuple[str, str]:
    payload = f"EXCL:v1:{booking_id}:{event_id}:{seat_id}:{user_id}"
    sig = hmac.new(
        _signing_secret(),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return payload, sig


def verify_ticket_signature(payload: str, signature: str) -> tuple[bool, dict | None]:
    expected = hmac.new(
        _signing_secret(),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected, signature.strip().lower()):
        return False, None

    parts = payload.split(":")
    if len(parts) != 6 or parts[0] != "EXCL" or parts[1] != "v1":
        return False, None
    try:
        return True, {
            "booking_id": UUID(parts[2]),
            "event_id": int(parts[3]),
            "seat_id": int(parts[4]),
            "user_id": int(parts[5]),
        }
    except (ValueError, TypeError):
        return False, None