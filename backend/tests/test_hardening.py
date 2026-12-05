import os
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest

BASE_URL = os.getenv("TEST_BASE_URL", "http://127.0.0.1:8000")


def _register_and_login(client: httpx.Client, prefix: str = "user") -> tuple[str, dict]:
    email = f"{prefix}_{uuid.uuid4().hex[:10]}@example.com"
    password = "password123"
    r = client.post(
        "/auth/register",
        json={"full_name": f"Test {prefix}", "email": email, "password": password},
    )
    assert r.status_code in (200, 201), r.text
    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return token, {"Authorization": f"Bearer {token}"}


def _create_isolated_event(client: httpx.Client, headers: dict) -> tuple[int, list[dict]]:
    start = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    r = client.post(
        "/events",
        headers=headers,
        json={
            "title": f"Hardening Test Show {uuid.uuid4().hex[:6]}",
            "venue": "Test Arena",
            "city": "Ghaziabad",
            "category": "Events",
            "start_time": start,
            "vip_price": 2000,
            "ga_price": 1200,
            "balcony_price": 600,
        },
    )
    assert r.status_code == 201, r.text
    ev_id = r.json()["id"]
    seats_res = client.get(f"/events/{ev_id}/seats", headers=headers)
    assert seats_res.status_code == 200
    return ev_id, seats_res.json()["seats"]


def test_observability_headers_and_prometheus_metrics():
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        custom_id = f"trace-{uuid.uuid4().hex[:8]}"
        res = client.get("/health", headers={"X-Request-ID": custom_id})
        assert res.status_code == 200
        assert res.headers.get("x-request-id") == custom_id
        assert "x-server-instance" in res.headers
        assert "x-process-time-ms" in res.headers

        metrics = client.get("/metrics")
        assert metrics.status_code == 200
        assert "exclusium_http_requests_total" in metrics.text


def test_anti_scalper_max_6_holds_and_idempotency_payload_mismatch():
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        _, headers = _register_and_login(client, "scalper")
        ev_id, seats = _create_isolated_event(client, headers)

        # Hold 6 seats -> all succeed
        for i in range(6):
            r = client.post(f"/events/{ev_id}/seats/{seats[i]['id']}/hold", headers=headers)
            assert r.status_code == 200, r.text

        # 7th hold must be blocked with 429 Too Many Requests
        r7 = client.post(f"/events/{ev_id}/seats/{seats[6]['id']}/hold", headers=headers)
        assert r7.status_code == 429, r7.text

        # Confirm seat 0 with an idempotency key
        idem_key = f"idem-{uuid.uuid4().hex}"
        c1 = client.post(
            "/bookings/confirm",
            headers={**headers, "Idempotency-Key": idem_key},
            json={"event_id": ev_id, "seat_id": seats[0]["id"]},
        )
        assert c1.status_code == 201, c1.text

        # Reusing the SAME key with a DIFFERENT seat_id must fail with 422
        c_mismatch = client.post(
            "/bookings/confirm",
            headers={**headers, "Idempotency-Key": idem_key},
            json={"event_id": ev_id, "seat_id": seats[1]["id"]},
        )
        assert c_mismatch.status_code == 422, c_mismatch.text


def test_atomic_batch_checkout_cancel_rebook_and_hmac_checkin():
    with httpx.Client(base_url=BASE_URL, timeout=10.0) as client:
        _, h_alice = _register_and_login(client, "batch_a")
        _, h_bob = _register_and_login(client, "batch_b")
        ev_id, seats = _create_isolated_event(client, h_alice)

        s0, s1 = seats[0]["id"], seats[1]["id"]
        assert client.post(f"/events/{ev_id}/seats/{s0}/hold", headers=h_alice).status_code == 200
        assert client.post(f"/events/{ev_id}/seats/{s1}/hold", headers=h_alice).status_code == 200

        # Atomic batch checkout for 2 seats in one ACID transaction
        batch_key = f"batch-{uuid.uuid4().hex}"
        batch = client.post(
            "/bookings/confirm-batch",
            headers={**h_alice, "Idempotency-Key": batch_key},
            json={"event_id": ev_id, "seat_ids": [s1, s0]},
        )
        assert batch.status_code == 201, batch.text
        bookings = batch.json()["bookings"]
        assert len(bookings) == 2

        b0_id = bookings[0]["id"]
        b1_id = bookings[1]["id"]
        cancelled_seat_id = bookings[0]["seat_id"]

        # Cancel b0 -> releases seat back to AVAILABLE
        cancel = client.post(f"/bookings/{b0_id}/cancel", headers=h_alice)
        assert cancel.status_code == 200, cancel.text
        assert cancel.json()["status"] == "CANCELLED"

        # Partial unique index allows Bob to re-book that exact same seat!
        assert (
            client.post(f"/events/{ev_id}/seats/{cancelled_seat_id}/hold", headers=h_bob).status_code
            == 200
        )
        rebook = client.post(
            "/bookings/confirm",
            headers={**h_bob, "Idempotency-Key": f"rebook-{uuid.uuid4().hex}"},
            json={"event_id": ev_id, "seat_id": cancelled_seat_id},
        )
        assert rebook.status_code == 201, rebook.text

        # HMAC Ticket Signing & One-Time Check-In for b1
        ticket = client.get(f"/bookings/{b1_id}/ticket", headers=h_alice)
        assert ticket.status_code == 200, ticket.text
        t_data = ticket.json()

        # Tampered signature rejected
        bad = client.post(
            "/bookings/verify-ticket",
            headers=h_alice,
            json={"payload": t_data["payload"], "signature": "0" * 64},
        )
        assert bad.status_code == 400

        # First scan succeeds
        ok = client.post(
            "/bookings/verify-ticket",
            headers=h_alice,
            json={"payload": t_data["payload"], "signature": t_data["signature"]},
        )
        assert ok.status_code == 200, ok.text
        assert ok.json()["status"] == "CHECKED_IN"

        # Duplicate screenshot scan rejected with 409
        dup = client.post(
            "/bookings/verify-ticket",
            headers=h_alice,
            json={"payload": t_data["payload"], "signature": t_data["signature"]},
        )
        assert dup.status_code == 409