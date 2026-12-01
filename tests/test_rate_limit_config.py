"""P2-43: configurable rate-limit storage and default limits."""

import pytest
from fastapi import FastAPI, Request
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.config import Settings, get_settings
from app.core.rate_limiter import build_limiter, limiter
from tests.test_config_validation import BASE, DEPLOYED, GOOD_KEY

PRODUCTION = {**BASE, **DEPLOYED, "SECRET_KEY": GOOD_KEY}


def test_storage_uri_defaults_to_memory_and_is_configurable(monkeypatch):
    assert Settings.model_fields["RATE_LIMIT_STORAGE_URI"].default == "memory://"
    monkeypatch.setenv("RATE_LIMIT_STORAGE_URI", "memory://custom")
    assert Settings().RATE_LIMIT_STORAGE_URI == "memory://custom"


def test_app_limiter_has_default_limit_from_settings():
    configured = [str(item.limit) for item in limiter._default_limits[0]]
    assert configured == [f"{get_settings().RATE_LIMIT_PER_MINUTE} per 1 minute"]


@pytest.mark.parametrize("bad_uri", ["memory://", "memory://custom", "", "unknown://localhost"])
def test_production_refuses_per_process_rate_limit_storage(bad_uri):
    with pytest.raises(ValidationError, match="RATE_LIMIT_STORAGE_URI"):
        Settings(_env_file=None, **{**PRODUCTION, "RATE_LIMIT_STORAGE_URI": bad_uri})


def test_production_accepts_a_shared_rate_limit_store():
    settings = Settings(_env_file=None, **PRODUCTION)
    assert settings.RATE_LIMIT_STORAGE_URI == DEPLOYED["RATE_LIMIT_STORAGE_URI"]


@pytest.mark.asyncio
async def test_default_limit_applies_to_undecorated_routes():
    lim = build_limiter(2, "memory://")
    app = FastAPI()
    app.state.limiter = lim
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    @app.get("/ping")
    async def ping(request: Request):
        return {"ok": True}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        codes = [(await c.get("/ping")).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


@pytest.mark.parametrize("policy", ["bad policy", "0/minute", ""])
def test_invalid_account_window_fails_startup(policy):
    with pytest.raises(ValidationError):
        Settings(ACCOUNT_AUTH_RATE_LIMIT=policy)


def test_staging_requires_shared_redis():
    staging = {**PRODUCTION, "APP_ENV": "staging", "DEBUG": False, "ALLOWED_ORIGINS": []}
    with pytest.raises(ValidationError, match="RATE_LIMIT_STORAGE_URI"):
        Settings(_env_file=None, **{**staging, "RATE_LIMIT_STORAGE_URI": "memory://"})
