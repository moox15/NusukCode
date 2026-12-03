import threading
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Lightweight per-process limiter for the MVP.
    Use a shared Redis-backed limiter before running multiple workers/instances.
    """

    def __init__(self, app):
        super().__init__(app)
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    @staticmethod
    def _policy(method: str, path: str) -> tuple[int, int, str] | None:
        if method == "GET" and path == "/api/v1/codes/rotate":
            return (60, 60, "rotate")
        if method == "POST" and path == "/api/v1/codes":
            return (5, 3600, "submit")
        if method == "POST" and path == "/api/v1/codes/bulk":
            return (3, 3600, "bulk-submit")
        if method == "POST" and path.endswith("/reports") and path.startswith("/api/v1/codes/"):
            return (5, 3600, "report")
        if method == "POST" and path.endswith("/copy") and path.startswith("/api/v1/codes/"):
            return (60, 60, "copy")
        if path.startswith("/api/v1/admin"):
            return (60, 60, "admin")
        return None

    async def dispatch(self, request: Request, call_next):
        policy = self._policy(request.method, request.url.path)
        if policy is None:
            return await call_next(request)

        limit, window_seconds, bucket = policy
        # Use the socket peer address. Do not trust arbitrary X-Forwarded-For headers.
        client_ip = request.client.host if request.client else "unknown"
        bucket_key = (client_ip, bucket)
        now = time.monotonic()

        with self._lock:
            hits = self._hits[bucket_key]
            cutoff = now - window_seconds
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if len(hits) >= limit:
                retry_after = max(1, int(window_seconds - (now - hits[0])))
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. Please try again later."},
                    headers={"Retry-After": str(retry_after)},
                )
            hits.append(now)

            # Opportunistically discard idle buckets to keep memory bounded.
            if len(self._hits) > 5000:
                stale_before = now - 3600
                for key in list(self._hits.keys()):
                    queue = self._hits[key]
                    while queue and queue[0] <= stale_before:
                        queue.popleft()
                    if not queue:
                        self._hits.pop(key, None)

        return await call_next(request)
