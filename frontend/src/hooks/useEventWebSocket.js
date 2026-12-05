import { useEffect, useRef, useState } from "react";
import { WS_URL } from "../lib/api";

export function useEventWebSocket(eventId, token, onSeatUpdate) {
  const [status, setStatus] = useState("connecting");
  const [serverInstance, setServerInstance] = useState(null);
  const callbackRef = useRef(onSeatUpdate);

  useEffect(() => {
    callbackRef.current = onSeatUpdate;
  }, [onSeatUpdate]);

  useEffect(() => {
    if (!eventId) return;

    let ws = null;
    let reconnectTimer = null;
    let pingTimer = null;
    let closedByUser = false;

    const connect = () => {
      setStatus("connecting");
      const query = token ? `?token=${encodeURIComponent(token)}` : "";
      ws = new WebSocket(`${WS_URL}/ws/events/${eventId}${query}`);

      ws.onopen = () => {
        setStatus("connected");
        pingTimer = setInterval(() => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send("ping");
          }
        }, 25000);
      };

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === "connected") {
            setServerInstance(msg.server_instance || "backend");
          } else if (msg.type === "seat_update") {
            if (msg.server_instance) {
              setServerInstance(msg.server_instance);
            }
            callbackRef.current?.(msg);
          }
        } catch {
          // Ignore non-JSON frames
        }
      };

      ws.onerror = () => {
        ws?.close();
      };

      ws.onclose = () => {
        setStatus("disconnected");
        if (pingTimer) clearInterval(pingTimer);
        if (!closedByUser) {
          reconnectTimer = setTimeout(connect, 2000);
        }
      };
    };

    connect();

    return () => {
      closedByUser = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (pingTimer) clearInterval(pingTimer);
      if (ws) ws.close();
    };
  }, [eventId, token]);

  return { status, serverInstance };
}