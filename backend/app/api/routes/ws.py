from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.config import settings
from app.core.security import decode_access_token
from app.services.realtime import connection_manager

router = APIRouter(tags=["Real-Time WebSockets"])


@router.websocket("/ws/events/{event_id}")
async def event_seat_updates_ws(
    websocket: WebSocket,
    event_id: int,
    token: str | None = Query(default=None),
):
    # Note: Do NOT hold a DB session open inside a WebSocket handler
    user_id = decode_access_token(token) if token else None
    await connection_manager.connect(event_id, websocket, user_id=user_id)

    try:
        await websocket.send_json(
            {
                "type": "connected",
                "event_id": event_id,
                "authenticated": user_id is not None,
                "server_instance": settings.INSTANCE_NAME,
            }
        )

        while True:
            text_msg = await websocket.receive_text()
            if text_msg.strip().lower() == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        connection_manager.disconnect(event_id, websocket)