from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.rate_limit import RateLimitMiddleware


async def limited_endpoint(request: Request):
    return JSONResponse({"ok": True})


def make_client():
    app = Starlette(routes=[Route("/api/v1/codes/bulk", limited_endpoint, methods=["POST"])])
    app.add_middleware(RateLimitMiddleware)
    return TestClient(app)


def test_rate_limit_policies_cover_public_and_admin_routes():
    policy = RateLimitMiddleware._policy
    assert policy("GET", "/api/v1/codes/rotate") == (60, 60, "rotate")
    assert policy("POST", "/api/v1/codes") == (5, 3600, "submit")
    assert policy("POST", "/api/v1/codes/bulk") == (3, 3600, "bulk-submit")
    assert policy("POST", "/api/v1/codes/7/reports") == (5, 3600, "report")
    assert policy("POST", "/api/v1/codes/7/copy") == (60, 60, "copy")
    assert policy("GET", "/api/v1/admin/stats") == (60, 60, "admin")
    assert policy("GET", "/health") is None


def test_rate_limiter_returns_429_and_retry_after_header():
    with make_client() as client:
        responses = [client.post("/api/v1/codes/bulk") for _ in range(4)]

    assert [response.status_code for response in responses] == [200, 200, 200, 429]
    assert int(responses[-1].headers["Retry-After"]) > 0
    assert responses[-1].json()["detail"] == "Too many requests. Please try again later."



def test_production_requires_redis_configuration(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("REDIS_URL", raising=False)
    import pytest

    with pytest.raises(RuntimeError, match="REDIS_URL is required"):
        RateLimitMiddleware(Starlette())
