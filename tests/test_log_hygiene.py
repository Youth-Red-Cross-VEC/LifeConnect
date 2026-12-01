"""Logs must not carry full recipient addresses or exception text that may embed PII."""

import json
import logging
import re
import sys
from types import SimpleNamespace

import pytest
from httpx import AsyncClient
from structlog.contextvars import bound_contextvars

from app.config import get_settings
from app.core.database import Database
from app.core import logging as app_logging
from app.core.logging import mask_email
from app.services import email_service as email_module
from app.services.email_service import EmailService
from tests.helpers import insert_donor


def test_mask_email():
    assert mask_email("jane.doe@example.com") == "j***@example.com"
    assert mask_email("not-an-email") == "***"


@pytest.mark.asyncio
async def test_email_logs_mask_recipient(monkeypatch, caplog):
    async def ok(*a, **k):
        return {}, "accepted"

    async def boom(*a, **k):
        raise OSError("rejected jane.doe@example.com")

    svc = EmailService(get_settings())
    caplog.set_level(logging.INFO)

    monkeypatch.setattr(email_module.aiosmtplib, "send", ok)
    assert await svc.send_email("jane.doe@example.com", "s", "<p>x</p>")
    monkeypatch.setattr(email_module.aiosmtplib, "send", boom)
    assert not await svc.send_email("jane.doe@example.com", "s", "<p>x</p>")

    assert "jane.doe@example.com" not in caplog.text
    assert "example.com" not in caplog.text
    assert "Email delivery failed" in caplog.text


@pytest.mark.asyncio
async def test_login_error_log_omits_exception_text(client: AsyncClient, test_session, monkeypatch, caplog):
    await insert_donor(test_session)

    async def boom(*a, **k):
        raise RuntimeError("leak: donor1@example.com 9000000001")

    # The router verifies passwords through the async (threadpool) wrapper.
    monkeypatch.setattr(sys.modules["app.api.auth.router"], "verify_password_async", boom)
    caplog.set_level(logging.INFO)
    r = await client.post("/api/v1/auth/donor/login", json={"email": "donor1@example.com", "password": "x"})
    assert r.status_code == 500
    bad = [
        r.getMessage() for r in caplog.records
        if r.name.startswith("app.") and ("leak:" in r.getMessage() or "9000000001" in r.getMessage())
    ]
    assert not bad, bad


def test_engine_hides_statement_parameters():
    database = Database("postgresql://u:p@localhost/db")
    assert database.engine.sync_engine.hide_parameters is True


def test_deployed_formatter_keeps_safe_metadata_and_omits_tracebacks(monkeypatch):
    configured = {}
    monkeypatch.setattr(app_logging, "get_settings", lambda: SimpleNamespace(APP_ENV="production"))
    monkeypatch.setattr(app_logging.structlog, "configure", lambda **kwargs: None)
    monkeypatch.setattr(logging, "basicConfig", lambda **kwargs: configured.update(kwargs))
    monkeypatch.setattr(logging.getLogger("uvicorn"), "handlers", [])
    monkeypatch.setattr(logging.getLogger("slowapi"), "level", logging.getLogger("slowapi").level)
    app_logging.setup_logging()

    try:
        raise RuntimeError("synthetic-password-and-otp")
    except RuntimeError:
        record = logging.LogRecord("app.core.middleware", logging.ERROR, __file__, 1,
                                   "Safe failure", (), sys.exc_info())
    record.duration_ms = 10.5
    record.status = 500
    record.unsafe_field = "synthetic-recipient@example.com"
    with bound_contextvars(request_id="a" * 32):
        rendered = configured["handlers"][0].formatter.format(record)
    fields = json.loads(rendered)
    assert fields["request_id"] == "a" * 32
    assert fields["event"] == "Safe failure" and fields["status"] == 500
    assert fields["duration_ms"] == 10.5 and fields["level"] == "error"
    assert "synthetic-" not in rendered and "Traceback" not in rendered


@pytest.mark.asyncio
async def test_request_logs_use_generated_ids_and_safe_metadata(client, caplog):
    marker = "synthetic-recipient@example.com"
    caplog.set_level(logging.INFO, logger="app.core.middleware")
    found = await client.get("/api/v1/health", headers={"X-Request-ID": marker})
    rejected = await client.get("/api/v1/health", params={"marker": marker})
    missing = await client.get(f"/unmatched/{marker}")
    assert (found.status_code, rejected.status_code, missing.status_code) == (200, 422, 404)
    ids = [response.headers["x-request-id"] for response in (found, rejected, missing)]
    assert all(re.fullmatch(r"[0-9a-f]{32}", request_id) for request_id in ids) and len(set(ids)) == 3
    logged = [record for record in caplog.records if record.getMessage() == "HTTP request"]
    assert [(record.request_id, record.route, record.status) for record in logged] == [
        (ids[0], "/health", 200), (ids[1], "/health", 422), (ids[2], "unmatched", 404),
    ]
    assert logged[0].operation == logged[1].operation and logged[0].operation.startswith("health_check")
    assert all(record.duration_ms >= 0 and marker not in str(vars(record)) for record in logged)
