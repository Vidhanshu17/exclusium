import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx

from tests.conftest import count_bookings_for_seat


def test_50_concurrent_threads_race_for_seat_a1(
    base_url: str, isolated_event: dict, make_users
):
    """
    Headline BookMyShow / Ticketmaster stress test:
    50 distinct users attempt to hold and book Seat A1 at the exact same millisecond
    across our multi-replica FastAPI + Nginx stack.
    Expected: Exactly 1 succeeds (200 hold -> 201 booking), 49 receive 409 Conflict,
    and PostgreSQL contains exactly 1 booking row for Seat A1.
    """
    num_threads = 50
    users = make_users(num_threads)
    event_id = isolated_event["event_id"]
    seat_id = isolated_event["seats"]["A1"]

    barrier = threading.Barrier(num_threads)

    def _attempt_booking(user: dict) -> tuple[int, int | None]:
        headers = {"Authorization": f"Bearer {user['token']}"}
        with httpx.Client(base_url=base_url, timeout=20.0) as client:
            barrier.wait(timeout=15)
            hold_resp = client.post(
                f"/events/{event_id}/seats/{seat_id}/hold",
                headers=headers,
            )
            if hold_resp.status_code != 200:
                return hold_resp.status_code, None

            confirm_resp = client.post(
                "/bookings/confirm",
                headers={**headers, "Idempotency-Key": str(uuid.uuid4())},
                json={"event_id": event_id, "seat_id": seat_id},
            )
            return hold_resp.status_code, confirm_resp.status_code

    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        futures = [executor.submit(_attempt_booking, u) for u in users]
        results = [f.result() for f in futures]

    hold_successes = [r for r in results if r[0] == 200]
    hold_conflicts = [r for r in results if r[0] == 409]
    confirm_successes = [r for r in results if r[1] == 201]

    assert len(hold_successes) == 1, f"Expected 1 hold winner, got {len(hold_successes)}: {results}"
    assert len(hold_conflicts) == 49, f"Expected 49 hold 409 conflicts, got {len(hold_conflicts)}"
    assert len(confirm_successes) == 1, f"Expected 1 confirmed booking, got {len(confirm_successes)}"
    assert count_bookings_for_seat(seat_id) == 1


def test_50_concurrent_threads_postgres_row_lock_protection(
    base_url: str, isolated_event: dict, make_users
):
    """
    Proves the SECOND locking layer (PostgreSQL SELECT ... FOR UPDATE + UNIQUE seat_id):
    1 user holds Seat A2, then 50 concurrent threads fire /bookings/confirm simultaneously
    with 50 DIFFERENT Idempotency-Keys. All 50 pass the Redis hold check and slam PostgreSQL
    at once. Exactly 1 must get 201 Created and 49 must get 409 Conflict.
    """
    num_threads = 50
    (user,) = make_users(1)
    event_id = isolated_event["event_id"]
    seat_id = isolated_event["seats"]["A2"]
    auth_header = {"Authorization": f"Bearer {user['token']}"}

    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        hold_resp = client.post(
            f"/events/{event_id}/seats/{seat_id}/hold",
            headers=auth_header,
        )
        assert hold_resp.status_code == 200

    barrier = threading.Barrier(num_threads)

    def _attempt_confirm() -> int:
        with httpx.Client(base_url=base_url, timeout=20.0) as client:
            barrier.wait(timeout=15)
            resp = client.post(
                "/bookings/confirm",
                headers={**auth_header, "Idempotency-Key": str(uuid.uuid4())},
                json={"event_id": event_id, "seat_id": seat_id},
            )
            return resp.status_code

    with ThreadPoolExecutor(max_workers=num_threads) as executor:
        futures = [executor.submit(_attempt_confirm) for _ in range(num_threads)]
        status_codes = [f.result() for f in futures]

    assert status_codes.count(201) == 1, f"Expected 1 booking (201), got: {status_codes}"
    assert status_codes.count(409) == 49, f"Expected 49 conflicts (409), got: {status_codes}"
    assert count_bookings_for_seat(seat_id) == 1