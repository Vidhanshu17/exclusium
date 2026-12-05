import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import httpx

from tests.conftest import count_bookings_for_seat, delete_redis_hold, delete_users_by_ids


def test_auth_register_login_and_protected_route(base_url: str):
    email = f"auth_{uuid.uuid4().hex[:8]}@example.com"
    created_user_id: int | None = None

    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        try:
            # 1. Register succeeds
            reg = client.post(
                "/auth/register",
                json={"email": email, "full_name": "Auth Tester", "password": "secret123"},
            )
            assert reg.status_code == 201, reg.text
            created_user_id = reg.json()["id"]

            # 2. Duplicate registration returns 409 Conflict
            dup = client.post(
                "/auth/register",
                json={"email": email, "full_name": "Auth Tester", "password": "secret123"},
            )
            assert dup.status_code == 409

            # 3. Wrong password returns 401 Unauthorized
            bad_login = client.post(
                "/auth/login",
                json={"email": email, "password": "wrongpassword"},
            )
            assert bad_login.status_code == 401

            # 4. Valid login returns JWT
            ok_login = client.post(
                "/auth/login",
                json={"email": email, "password": "secret123"},
            )
            assert ok_login.status_code == 200
            token = ok_login.json()["access_token"]

            # 5. Protected route rejects missing/invalid JWT and accepts valid JWT
            assert client.get("/auth/me").status_code == 401
            assert (
                client.get("/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code
                == 401
            )
            me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
            assert me.status_code == 200
            assert me.json()["email"] == email
        finally:
            if created_user_id is not None:
                delete_users_by_ids([created_user_id])


def test_hold_ownership_and_release(base_url: str, isolated_event: dict, make_users):
    user_a, user_b = make_users(2)
    event_id = isolated_event["event_id"]
    seat_id = isolated_event["seats"]["A1"]

    headers_a = {"Authorization": f"Bearer {user_a['token']}"}
    headers_b = {"Authorization": f"Bearer {user_b['token']}"}

    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        # User A acquires hold
        r_hold = client.post(f"/events/{event_id}/seats/{seat_id}/hold", headers=headers_a)
        assert r_hold.status_code == 200

        # User B is blocked from holding, releasing, or confirming A's seat
        assert client.post(f"/events/{event_id}/seats/{seat_id}/hold", headers=headers_b).status_code == 409
        assert client.delete(f"/events/{event_id}/seats/{seat_id}/hold", headers=headers_b).status_code == 403
        assert (
            client.post(
                "/bookings/confirm",
                headers={**headers_b, "Idempotency-Key": str(uuid.uuid4())},
                json={"event_id": event_id, "seat_id": seat_id},
            ).status_code
            == 409
        )

        # User A releases hold -> User B can now acquire it
        assert client.delete(f"/events/{event_id}/seats/{seat_id}/hold", headers=headers_a).status_code == 200
        assert client.post(f"/events/{event_id}/seats/{seat_id}/hold", headers=headers_b).status_code == 200


def test_confirm_rejected_without_hold_or_after_ttl_expiry(
    base_url: str, isolated_event: dict, make_users
):
    (user,) = make_users(1)
    event_id = isolated_event["event_id"]
    seat_id = isolated_event["seats"]["A2"]
    headers = {"Authorization": f"Bearer {user['token']}"}

    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        # Confirm without ever holding -> 409
        no_hold = client.post(
            "/bookings/confirm",
            headers={**headers, "Idempotency-Key": str(uuid.uuid4())},
            json={"event_id": event_id, "seat_id": seat_id},
        )
        assert no_hold.status_code == 409

        # Hold seat, simulate TTL expiry by deleting Redis key, then try to confirm -> 409
        assert client.post(f"/events/{event_id}/seats/{seat_id}/hold", headers=headers).status_code == 200
        delete_redis_hold(event_id, seat_id)

        expired = client.post(
            "/bookings/confirm",
            headers={**headers, "Idempotency-Key": str(uuid.uuid4())},
            json={"event_id": event_id, "seat_id": seat_id},
        )
        assert expired.status_code == 409
        assert count_bookings_for_seat(seat_id) == 0


def test_idempotency_concurrent_double_click_replay(
    base_url: str, isolated_event: dict, make_users
):
    """
    Simulates a user furiously clicking 'Confirm & Pay' 10 times at the exact same millisecond
    with the same Idempotency-Key. Every response must return the exact same 201 booking ID.
    """
    (user,) = make_users(1)
    event_id = isolated_event["event_id"]
    seat_id = isolated_event["seats"]["A3"]
    headers = {"Authorization": f"Bearer {user['token']}"}

    with httpx.Client(base_url=base_url, timeout=10.0) as client:
        assert client.post(f"/events/{event_id}/seats/{seat_id}/hold", headers=headers).status_code == 200

    idem_key = str(uuid.uuid4())
    num_clicks = 10
    barrier = threading.Barrier(num_clicks)

    def _fire_confirm():
        with httpx.Client(base_url=base_url, timeout=15.0) as client:
            barrier.wait(timeout=10)
            resp = client.post(
                "/bookings/confirm",
                headers={**headers, "Idempotency-Key": idem_key},
                json={"event_id": event_id, "seat_id": seat_id},
            )
            return resp.status_code, resp.json()

    with ThreadPoolExecutor(max_workers=num_clicks) as executor:
        futures = [executor.submit(_fire_confirm) for _ in range(num_clicks)]
        results = [f.result() for f in futures]

    status_codes = [code for code, _ in results]
    booking_ids = {body.get("id") for _, body in results}

    assert all(code == 201 for code in status_codes), f"Unexpected codes: {status_codes}"
    assert len(booking_ids) == 1, f"Expected 1 unique booking ID, got: {booking_ids}"
    assert count_bookings_for_seat(seat_id) == 1