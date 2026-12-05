import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.admin import router as admin_router
from app.api.routes.auth import router as auth_router
from app.api.routes.bookings import router as bookings_router
from app.api.routes.commerce import router as commerce_router
from app.api.routes.events import router as events_router
from app.api.routes.ws import router as ws_router
from app.core.config import settings
from app.core.database import engine, get_db
from app.core.observability import ObservabilityMiddleware, metrics_registry
from app.core.redis import get_redis, redis_client
from app.services.realtime import run_redis_pubsub_listener

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
(STATIC_DIR / "posters").mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    listener_task = asyncio.create_task(run_redis_pubsub_listener())
    try:
        yield
    finally:
        listener_task.cancel()
        try:
            await listener_task
        except asyncio.CancelledError:
            pass
        await redis_client.aclose()
        await engine.dispose()


app = FastAPI(
    title="Exclusium — Real-Time Seat & Event Booking API",
    version="2.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Server-Instance", "X-Process-Time-Ms"],
)
app.add_middleware(ObservabilityMiddleware)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

app.include_router(auth_router)
app.include_router(events_router)
app.include_router(bookings_router)
app.include_router(commerce_router)
app.include_router(admin_router)
app.include_router(ws_router)


@app.get("/metrics", tags=["Observability"], response_class=PlainTextResponse)
async def prometheus_metrics():
    return PlainTextResponse(
        content=metrics_registry.render_prometheus(),
        media_type="text/plain; version=0.0.4; charset=utf-8",
    )


@app.get("/health", tags=["System"])
async def health_check(
    db: AsyncSession = Depends(get_db),
    redis=Depends(get_redis),
):
    try:
        await db.execute(text("SELECT 1"))
        pong = await redis.ping()
        if not pong:
            raise RuntimeError("Redis ping failed")
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Health check failed: {exc}") from exc

    return {
        "status": "ok",
        "platform": "Exclusium",
        "version": "2.2.0",
        "instance": settings.INSTANCE_NAME,
        "postgres": "connected",
        "redis": "connected",
    }