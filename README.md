# Exclusium — Real-Time High-Concurrency Seat & Event Booking Platform

A full-stack BookMyShow-style event and movie ticketing platform built in a **Vibrant Neo-Brutalist** design, engineered to solve the **high-concurrency seat-booking problem**: guaranteeing zero double-bookings when dozens of users click the same seat at the exact same millisecond, paired with sub-second real-time seat-map sync across horizontally scaled FastAPI replicas.

## Architecture Highlights

- **Two-Layer Zero-Double-Booking Protection:**
  - **Layer 1 (Redis Atomic Distributed Lock):** `SET hold:{event_id}:{seat_id} {user_id} NX EX 600` rejects contention in memory before hitting PostgreSQL, attaches automatic 10-minute TTL expiry for abandoned checkouts, releases safely via an ownership-checking Lua script, and enforces an anti-scalper cap of **6 active holds per user per event** (`429 Too Many Requests`).
  - **Layer 2 (PostgreSQL Row-Level Pessimistic Locking):** Confirmation runs inside an ACID transaction using `SELECT ... FOR UPDATE` alongside a PostgreSQL **partial unique index** (`uq_bookings_confirmed_seat ON bookings(seat_id) WHERE status = 'CONFIRMED'`), preventing double-bookings while letting cancelled seats return cleanly to inventory.
- **Deadlock-Safe Atomic Multi-Seat Checkout:** `POST /bookings/confirm-batch` acquires PostgreSQL row locks in strictly ascending `seat_id` order to eliminate deadlocks when users check out multiple seats simultaneously, pro-rating promo and gift-card discounts atomically.
- **Hardened Idempotent Checkout:** Requires an `Idempotency-Key` header stored with a **SHA-256 request payload hash** and TTL expiration inside the booking transaction—safe retries replay the exact `201 Created` receipt while mismatched payloads return `422 Unprocessable Entity`.
- **Multi-Replica Real-Time WebSocket Sync:** Two FastAPI replicas (`backend-1`, `backend-2`) behind an Nginx reverse proxy broadcast `HELD`, `BOOKED`, and `AVAILABLE` state transitions over WebSockets backed by **Redis Pub/Sub** and **Redis Keyspace Expiration Notifications** (`--notify-keyspace-events Ex`).
- **Full Ticketing Lifecycle & Security:** ACID booking cancellation (`POST /bookings/{id}/cancel`), **HMAC-SHA256 signed digital tickets** with atomic one-time gate check-in (`GET /bookings/{id}/ticket`, `POST /bookings/verify-ticket`), Redis Lua sliding-window rate limiting on `/offers/validate`, per-user offer redemption tracking, and RBAC `ADMIN` operations (`/admin/*`).
- **Pure ASGI Observability:** Zero-overhead ASGI middleware injects `X-Request-ID`, `X-Server-Instance`, and `X-Process-Time-Ms` headers, emits structured JSON access logs, and exposes Prometheus-format metrics at `GET /metrics` (tracking RPS, latency, and `409 Conflict` spikes).
- **Proven with 9 Automated Tests:** Covers 50-thread `ThreadPoolExecutor(50)` + `threading.Barrier(50)` concurrency races (asserting 1 winner, 49 `409 Conflict`s, and 1 DB row), idempotency replay & payload mismatch, anti-scalper hold caps, atomic batch checkout, cancellation + re-booking, and HMAC ticket check-in.

## Platform Features

- **City-First Multi-Category Discovery:** City selector modal with geolocation detection, global search, and SQL-filtered/paginated browsing across **Movies, Stream, Events, Plays, Sports, and Activities**.
- **Venue & Showtime Picker + Live Seat Map:** Multi-venue showtime selection leading into tiered (`VIP`, `GA`, `Balcony`) WebSocket-synced seat maps with live countdown timers and local high-res posters served from `/static/posters/`.
- **Offers, Gift Cards & List Your Show:** Redeemable promo codes, purchasable E-Gift / Physical Gift Cards (`EXCL-XXXX-XXXX`) with ACID balance deduction, and a self-serve **List Your Show** studio that spins up a live 60-seat venue instantly.

## Tech Stack

- **Backend:** Python 3.12, FastAPI (REST + WebSockets), SQLAlchemy 2.0 (`asyncpg`), Alembic, PostgreSQL 16, Redis 7, JWT (`PyJWT` + `bcrypt`), Nginx, Docker Compose, Pytest
- **Frontend:** React 18 (Vite), Tailwind CSS, React Router

## Quick Start (Local)

### 1. Start Backend Stack (PostgreSQL, Redis, 2x FastAPI Replicas, Nginx)
~~~bash
cp .env.example .env
docker compose up -d --build
docker compose exec backend-1 alembic upgrade head
docker compose exec backend-1 python -m scripts.seed
docker compose exec backend-1 python -m scripts.seed_exclusium
docker compose exec backend-1 python -m scripts.fetch_posters
~~~

- **Swagger UI:** `http://localhost:8001/docs`
- **Health Check:** `http://localhost:8001/health`
- **Prometheus Metrics:** `http://localhost:8001/metrics`

### 2. Run the 9-Test Concurrency, Functional & Hardening Suite
~~~bash
docker compose exec backend-1 pytest -v
~~~

### 3. Start the React Frontend
~~~bash
cd frontend
cp .env.example .env
npm install
npm run dev
~~~

Open `http://localhost:5173` in two side-by-side browser windows (normal + incognito) logged into different accounts to watch live cross-replica seat updates.

## Key API Endpoints

| Domain | Endpoints |
| :--- | :--- |
| **Auth** | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| **Discovery & Shows** | `GET /events` (SQL filtered + paginated), `GET /events/cities`, `GET /events/shows/{slug}`, `POST /events` |
| **Seat Holds & WebSockets** | `GET /events/{id}/seats`, `POST /events/{id}/seats/{seat_id}/hold`, `DELETE .../hold`, `WS /ws/events/{id}` |
| **Bookings & Tickets** | `POST /bookings/confirm`, `POST /bookings/confirm-batch`, `POST /bookings/{id}/cancel`, `GET /bookings/{id}/ticket`, `POST /bookings/verify-ticket`, `GET /bookings/me` |
| **Offers & Gift Cards** | `GET /offers`, `POST /offers/validate`, `GET /gift-cards/templates`, `POST /gift-cards/purchase`, `GET /gift-cards/me` |
| **Admin (RBAC) & Metrics** | `GET /admin/overview`, `GET /admin/holds`, `DELETE /admin/holds/{event_id}/{seat_id}`, `GET /admin/users`, `POST /admin/offers`, `GET /metrics` |