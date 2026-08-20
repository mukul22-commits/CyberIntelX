"""Prometheus metrics for the API (Phase 03, blueprint §5.3).

Exposes HTTP latency/error metrics plus DB pool gauges on `/metrics`.
"""
import logging
import time

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest, REGISTRY

from backend.app.db.session import engine

logger = logging.getLogger(__name__)

HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total HTTP requests by method and status",
    ["method", "status"],
)
HTTP_REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
DB_POOL_SIZE = Gauge("db_pool_size", "SQLAlchemy pool size")
DB_POOL_CHECKEDOUT = Gauge("db_pool_checkedout_connections", "SQLAlchemy pool checked-out connections")
DB_POOL_CHECKEDIN = Gauge("db_pool_checkedin_connections", "SQLAlchemy pool checked-in connections")


def _update_db_pool_gauges() -> None:
    try:
        pool = engine.pool
        DB_POOL_SIZE.set(getattr(pool, "size", lambda: 0)())
        DB_POOL_CHECKEDOUT.set(getattr(pool, "checkedout_connections", lambda: 0)())
        DB_POOL_CHECKEDIN.set(getattr(pool, "checkedin_connections", lambda: 0)())
    except Exception:  # pragma: no cover - defensive; pool stats are best-effort
        logger.debug("Could not read DB pool gauges", exc_info=True)


class MetricsMiddleware:
    """Records request count and latency; refreshes DB pool gauges per request."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = scope.get("method", "").upper()
        path = scope.get("path", "")
        if path == "/metrics":
            await self.app(scope, receive, send)
            return

        start = time.perf_counter()

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status = str(message.get("status", 0))
                HTTP_REQUESTS_TOTAL.labels(method=method, status=status).inc()
                HTTP_REQUEST_DURATION.labels(method=method).observe(time.perf_counter() - start)
            await send(message)

        _update_db_pool_gauges()
        await self.app(scope, receive, send_wrapper)


def render_metrics() -> tuple[bytes, str]:
    _update_db_pool_gauges()
    return generate_latest(REGISTRY), CONTENT_TYPE_LATEST