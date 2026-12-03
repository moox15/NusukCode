import os
import threading
import time
import uuid
from collections import defaultdict, deque
from ipaddress import ip_address

from redis.asyncio import Redis
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse


_redis_url = os.getenv("REDIS_URL", "").strip()
_shared_redis: Redis | None = Redis.from_url(_redis_url, decode_responses=True) if _redis_url else None


async def close_redis_client() -> None:
    if _shared_redis is not None:
        await _shared_redis.aclose()


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Use shared Redis limits and the visitor IP forwarded by the hosting proxy."""

    def __init__(self, app):
        super().__init__(app)
        self._hits: dict[tuple[str, str], deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        redis_url = os.getenv("REDIS_URL", "").strip()
        if os.getenv("APP_ENV", "development").lower() == "production" and not redis_url:
            raise RuntimeError("REDIS_URL is required when APP_ENV=production.")
        self._redis = _shared_redis

    @staticmethod
    def _client_ip(request: Request) -> str:
        # Vercel supplies the original visitor address in x-real-ip.
        candidates = [
            request.headers.get("x-real-ip", ""),
            request.headers.get("x-forwarded-for", "").split(",")[0].strip(),
            request.client.host if request.client else "",
        ]
        for candidate in candidates:
            try:
                return str(ip_address(candidate.strip()))
            except ValueError:
                continue
        return "unknown"

    @staticmethod
    def _policy(method: str, path: str) -> tuple[int, int, str] | None:
        # Limits are per visitor IP, not per Vercel function/proxy instance.
        if method == "GET" and path == "/api/v1/codes/rotate":
            return (120, 60, "rotate")
        if method == "POST" and path == "/api/v1/codes":
            return (20, 3600, "submit")
        if method == "POST" and path == "/api/v1/codes/bulk":
            return (10, 3600, "bulk-submit")
        if method == "POST" and path.endswith("/reports") and path.startswith("/api/v1/codes/"):
            return (10, 3600, "report")
        if method == "POST" and path.endswith("/copy") and path.startswith("/api/v1/codes/"):
            return (120, 60, "copy")
        if path.startswith("/api/v1/admin"):
            return (60, 60, "admin")
        return None

    async def _allow_redis(self, key: str, limit: int, window_seconds: int) -> tuple[bool, int]:
        now_ms = int(time.time() * 1000)
        window_ms = window_seconds * 1000
        member = f"{now_ms}:{uuid.uuid4().hex}"
        script = """
        local key = KEYS[1]
        local now = tonumber(ARGV[1])
        local window = tonumber(ARGV[2])
        local max_hits = tonumber(ARGV[3])
        local member = ARGV[4]
        redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
        local count = redis.call('ZCARD', key)
        if count >= max_hits then
            local first = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
            local retry = math.max(1, math.ceil((tonumber(first[2]) + window - now) / 1000))
            return {0, retry}
        end
        redis.call('ZADD', key, now, member)
        redis.call('PEXPIRE', key, window)
        return {1, 0}
        """
        result = await self._redis.eval(script, 1, key, now_ms, window_ms, limit, member)
        return bool(int(result[0])), int(result[1])

    def _allow_local(self, key: tuple[str, str], limit: int, window_seconds: int) -> tuple[bool, int]:
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            cutoff = now - window_seconds
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if len(hits) >= limit:
                return False, max(1, int(window_seconds - (now - hits[0])))
            hits.append(now)
            if len(self._hits) > 5000:
                stale_before = now - 3600
                for old_key in list(self._hits.keys()):
                    queue = self._hits[old_key]
                    while queue and queue[0] <= stale_before:
                        queue.popleft()
                    if not queue:
                        self._hits.pop(old_key, None)
        return True, 0

    async def dispatch(self, request: Request, call_next):
        policy = self._policy(request.method, request.url.path)
        if policy is None:
            return await call_next(request)

        limit, window_seconds, bucket = policy
        client_ip = self._client_ip(request)
        if self._redis is not None:
            key = f"nusukcode:ratelimit:{bucket}:{client_ip}"
            try:
                allowed, retry_after = await self._allow_redis(key, limit, window_seconds)
            except Exception:
                return JSONResponse(
                    status_code=503,
                    content={"detail": "Service temporarily unavailable. Please try again shortly."},
                )
        else:
            allowed, retry_after = self._allow_local((client_ip, bucket), limit, window_seconds)

        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "You've reached the request limit. Please try again later."},
                headers={"Retry-After": str(retry_after)},
            )
        return await call_next(request)

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()
