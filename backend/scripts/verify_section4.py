import asyncio
import json
import uuid

import httpx
import redis.asyncio as aioredis
import websockets

from app.core.config import settings

BASE_HTTP = "http://nginx"
BASE_WS_NGINX = "ws://nginx"
WS_BACKEND_1 = "ws://backend-1:8000"
WS_BACKEND_2 = "ws://backend-2:8000"


async def recv_seat_event(ws, expected_seat_id: int, timeout: float = 5.0) -> dict:
    """Reads WebSocket messages until an update for expected_seat_id arrives."""
    while True:
        raw = await asyncio.wait_for(ws.recv(), timeout=timeout)
        msg = json.loads(raw)
        if msg.get("type") == "seat_update" and msg.get("seat_id") == expected_seat_id:
            return msg


async def main() -> None:
    async with httpx.AsyncClient(base_url=BASE_HTTP, timeout=10.0) as client:
        # 1. Verify Nginx load-balancing across backend-1 and backend-2
        seen_instances = set()
        for _ in range(10):
            resp = (await client.get("/health")).json()
            seen_instances.add(resp["instance"])
            if seen_instances == {"backend-1", "backend-2"}:
                break
        assert seen_instances == {"backend-1", "backend-2"}, (
            f"Expected both replicas behind Nginx, got: {seen_instances}"
        )
        print("[PASS] Nginx load-balanced /health across backend-1 and backend-2")

        # 2. Log in as Alice and Bob
        alice_token = (
            await client.post(
                "/auth/login",
                json={"email": "alice@example.com", "password": "password123"},
            )
        ).json()["access_token"]
        bob_token = (
            await client.post(
                "/auth/login",
                json={"email": "bob@example.com", "password": "password123"},
            )
        ).json()["access_token"]

        alice_headers = {"Authorization": f"Bearer {alice_token}"}

        # 3. Verify WebSocket upgrade through Nginx
        async with websockets.connect(f"{BASE_WS_NGINX}/ws/events/1?token={alice_token}") as ws_proxy:
            proxy_hello = json.loads(await asyncio.wait_for(ws_proxy.recv(), timeout=5))
            assert proxy_hello["type"] == "connected" and proxy_hello["authenticated"] is True
            print(f"[PASS] Nginx WebSocket proxy connected (routed to {proxy_hello['server_instance']})")

        # 4. Pick 2 AVAILABLE seats on Event 1
        seats = (await client.get("/events/1/seats", headers=alice_headers)).json()["seats"]
        available = [s for s in seats if s["status"] == "AVAILABLE"]
        assert len(available) >= 2, "Need at least 2 available seats on Event 1"
        seat_flow = available[0]
        seat_expiry = available[1]
        print(f"Using Seat {seat_flow['label']} (ID {seat_flow['id']}) for hold/release/book sync")
        print(f"Using Seat {seat_expiry['label']} (ID {seat_expiry['id']}) for TTL auto-expiry sync")

        # 5. Pin Alice to backend-1 and Bob to backend-2 to prove cross-replica Redis Pub/Sub
        ws_alice_url = f"{WS_BACKEND_1}/ws/events/1?token={alice_token}"
        ws_bob_url = f"{WS_BACKEND_2}/ws/events/1?token={bob_token}"

        async with (
            websockets.connect(ws_alice_url) as ws_alice,
            websockets.connect(ws_bob_url) as ws_bob,
        ):
            hello_alice = json.loads(await asyncio.wait_for(ws_alice.recv(), timeout=5))
            hello_bob = json.loads(await asyncio.wait_for(ws_bob.recv(), timeout=5))
            assert hello_alice["server_instance"] == "backend-1"
            assert hello_bob["server_instance"] == "backend-2"
            print(
                f"[PASS] WebSockets pinned across separate replicas -> "
                f"Alice on {hello_alice['server_instance']}, Bob on {hello_bob['server_instance']}"
            )

            # 6. Alice holds seat via Nginx -> Both replicas broadcast HELD instantaneously
            hold_resp = await client.post(
                f"/events/1/seats/{seat_flow['id']}/hold", headers=alice_headers
            )
            assert hold_resp.status_code == 200, hold_resp.text

            a_hold, b_hold = await asyncio.gather(
                recv_seat_event(ws_alice, seat_flow["id"]),
                recv_seat_event(ws_bob, seat_flow["id"]),
            )
            assert a_hold["status"] == "HELD" and a_hold["held_by_me"] is True
            assert b_hold["status"] == "HELD" and b_hold["held_by_me"] is False
            print(
                f"[PASS] Cross-replica HELD broadcast: Alice ({a_hold['server_instance']}) "
                f"saw held_by_me=True, Bob ({b_hold['server_instance']}) saw held_by_me=False"
            )

            # 7. Alice releases hold -> Both replicas broadcast AVAILABLE
            rel_resp = await client.delete(
                f"/events/1/seats/{seat_flow['id']}/hold", headers=alice_headers
            )
            assert rel_resp.status_code == 200, rel_resp.text

            a_rel, b_rel = await asyncio.gather(
                recv_seat_event(ws_alice, seat_flow["id"]),
                recv_seat_event(ws_bob, seat_flow["id"]),
            )
            assert a_rel["status"] == "AVAILABLE" and b_rel["status"] == "AVAILABLE"
            print("[PASS] Cross-replica AVAILABLE broadcast on manual release")

            # 8. Alice holds again and confirms -> Both replicas broadcast BOOKED
            await client.post(f"/events/1/seats/{seat_flow['id']}/hold", headers=alice_headers)
            await asyncio.gather(
                recv_seat_event(ws_alice, seat_flow["id"]),
                recv_seat_event(ws_bob, seat_flow["id"]),
            )

            confirm_resp = await client.post(
                "/bookings/confirm",
                headers={**alice_headers, "Idempotency-Key": str(uuid.uuid4())},
                json={"event_id": 1, "seat_id": seat_flow["id"]},
            )
            assert confirm_resp.status_code == 201, confirm_resp.text

            a_book, b_book = await asyncio.gather(
                recv_seat_event(ws_alice, seat_flow["id"]),
                recv_seat_event(ws_bob, seat_flow["id"]),
            )
            assert a_book["status"] == "BOOKED" and b_book["status"] == "BOOKED"
            print("[PASS] Cross-replica BOOKED broadcast on checkout confirmation")

            # 9. Automatic Redis TTL expiry broadcast (3-second hold test)
            redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)
            try:
                await redis.set(f"hold:1:{seat_expiry['id']}", "1", ex=3)
                print("Waiting 3s for Redis keyspace expiry notification...")
                a_exp, b_exp = await asyncio.gather(
                    recv_seat_event(ws_alice, seat_expiry["id"], timeout=8.0),
                    recv_seat_event(ws_bob, seat_expiry["id"], timeout=8.0),
                )
                assert a_exp["status"] == "AVAILABLE" and b_exp["status"] == "AVAILABLE"
                print("[PASS] Automatic Redis TTL expiry broadcast AVAILABLE to both replicas!")
            finally:
                await redis.aclose()

    print("\nALL SECTION 4 CHECKS PASSED!")


if __name__ == "__main__":
    asyncio.run(main())