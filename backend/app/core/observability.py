import contextvars
import json
import logging
import sys
import time
import uuid
from collections import defaultdict

from app.core.config import settings

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar(
    "request_id", default="-"
)

_logger = logging.getLogger("exclusium.access")
if not _logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    _logger.addHandler(handler)
    _logger.setLevel(logging.INFO)
    _logger.propagate = False


class MetricsRegistry:
    def __init__(self) -> None:
        self.requests_total: dict[tuple[str, str, int], int] = defaultdict(int)
        self.conflicts_total: dict[str, int] = defaultdict(int)
        self.latency_ms_sum: dict[str, float] = defaultdict(float)
        self.latency_ms_count: dict[str, int] = defaultdict(int)

    def record(self, method: str, path: str, status_code: int, latency_ms: float) -> None:
        norm_path = self._normalize_path(path)
        self.requests_total[(method, norm_path, status_code)] += 1
        self.latency_ms_sum[norm_path] += latency_ms
        self.latency_ms_count[norm_path] += 1
        if status_code == 409:
            self.conflicts_total[norm_path] += 1

    @staticmethod
    def _normalize_path(path: str) -> str:
        parts = path.split("/")
        cleaned = []
        for p in parts:
            if p.isdigit():
                cleaned.append("{id}")
            elif len(p) == 36 and p.count("-") == 4:
                cleaned.append("{uuid}")
            else:
                cleaned.append(p)
        return "/".join(cleaned) or "/"

    def render_prometheus(self) -> str:
        inst = settings.INSTANCE_NAME
        lines = [
            "# HELP exclusium_http_requests_total Total HTTP requests handled by this replica.",
            "# TYPE exclusium_http_requests_total counter",
        ]
        for (method, path, code), count in sorted(self.requests_total.items()):
            lines.append(
                f'exclusium_http_requests_total{{instance="{inst}",method="{method}",path="{path}",status="{code}"}} {count}'
            )

        lines.extend(
            [
                "# HELP exclusium_http_conflicts_total Total 409 Conflict responses (concurrency contention).",
                "# TYPE exclusium_http_conflicts_total counter",
            ]
        )
        for path, count in sorted(self.conflicts_total.items()):
            lines.append(
                f'exclusium_http_conflicts_total{{instance="{inst}",path="{path}"}} {count}'
            )

        lines.extend(
            [
                "# HELP exclusium_http_request_duration_ms_sum Cumulative HTTP latency in ms.",
                "# TYPE exclusium_http_request_duration_ms_sum counter",
            ]
        )
        for path, total_ms in sorted(self.latency_ms_sum.items()):
            lines.append(
                f'exclusium_http_request_duration_ms_sum{{instance="{inst}",path="{path}"}} {total_ms:.2f}'
            )

        lines.extend(
            [
                "# HELP exclusium_http_request_duration_ms_count Total HTTP requests timed.",
                "# TYPE exclusium_http_request_duration_ms_count counter",
            ]
        )
        for path, cnt in sorted(self.latency_ms_count.items()):
            lines.append(
                f'exclusium_http_request_duration_ms_count{{instance="{inst}",path="{path}"}} {cnt}'
            )

        return "\n".join(lines) + "\n"


metrics_registry = MetricsRegistry()


class ObservabilityMiddleware:
    """Pure ASGI middleware — preserves WebSockets and streaming responses."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        inbound_headers = {
            k.decode("latin-1").lower(): v.decode("latin-1")
            for k, v in scope.get("headers", [])
        }
        req_id = inbound_headers.get("x-request-id") or uuid.uuid4().hex
        token = request_id_ctx.set(req_id)
        start = time.perf_counter()
        status_code = 500
        method = scope.get("method", "GET")
        path = scope.get("path", "/")

        async def send_wrapper(message):
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                headers = list(message.get("headers", []))
                headers.append((b"x-request-id", req_id.encode("latin-1")))
                headers.append(
                    (b"x-server-instance", settings.INSTANCE_NAME.encode("latin-1"))
                )
                headers.append(
                    (b"x-process-time-ms", f"{elapsed_ms:.2f}".encode("latin-1"))
                )
                message = {**message, "headers": headers}
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
            if path != "/metrics":
                metrics_registry.record(method, path, status_code, elapsed_ms)
                _logger.info(
                    json.dumps(
                        {
                            "event": "http_request",
                            "request_id": req_id,
                            "instance": settings.INSTANCE_NAME,
                            "method": method,
                            "path": path,
                            "status": status_code,
                            "latency_ms": elapsed_ms,
                        }
                    )
                )
            request_id_ctx.reset(token)