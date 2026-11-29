"""P3-57: expired one-time codes and refresh sessions are purged by a scheduled job."""

from contextlib import asynccontextmanager
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.scheduler import Scheduler
from app.models.otp import OtpCode, OtpFailureWindow
from app.models.refresh_session import RefreshSession
from app.tasks import scheduled_jobs


class _FakeDb:
    def __init__(self, session):
        self._session = session

    @asynccontextmanager
    async def session(self):
        yield self._session
        await self._session.commit()


@pytest.mark.asyncio
async def test_job_removes_only_expired_rows(test_session):
    now = datetime.utcnow()
    test_session.add_all([
        OtpCode(purpose="admin_invite", email="old@example.com", code_hmac="h", expires_at=now - timedelta(minutes=1)),
        OtpCode(purpose="admin_invite", email="new@example.com", code_hmac="h", expires_at=now + timedelta(minutes=5)),
        RefreshSession(jti="old", user_id="DON-1", role="donor", expires_at=now - timedelta(days=1)),
        RefreshSession(jti="live", user_id="DON-1", role="donor", expires_at=now + timedelta(days=1)),
    ])
    await test_session.commit()

    await scheduled_jobs.purge_expired_auth_records(_FakeDb(test_session))

    assert [o.email for o in (await test_session.execute(select(OtpCode))).scalars()] == ["new@example.com"]
    assert [r.jti for r in (await test_session.execute(select(RefreshSession))).scalars()] == ["live"]


def test_job_is_registered():
    sched = Scheduler()
    scheduled_jobs.setup_scheduled_jobs(sched, object())
    assert "purge_expired_auth_records" in sched.get_jobs()

async def test_purge_preserves_replay_evidence_and_expiry_boundary(test_session, monkeypatch):
    now = datetime(2026, 11, 26, 12)
    monkeypatch.setattr(scheduled_jobs, "utcnow", lambda: now)
    test_session.add_all([
        RefreshSession(jti="revoked-live", user_id="DON-1", role="donor",
                       revoked_at=now, replaced_by="successor", expires_at=now + timedelta(minutes=10)),
        RefreshSession(jti="boundary", user_id="DON-1", role="donor", expires_at=now),
        OtpCode(purpose="admin_invite", email="boundary@example.com", code_hmac="h", expires_at=now),
    ])
    await test_session.commit()
    for _ in range(2):
        await scheduled_jobs.purge_expired_auth_records(_FakeDb(test_session))
    assert list(await test_session.scalars(select(RefreshSession.jti))) == ["revoked-live"]
    assert list(await test_session.scalars(select(OtpCode))) == []


async def test_purge_preserves_active_otp_failure_budget(test_session, monkeypatch):
    now = datetime(2026, 11, 26, 12)
    monkeypatch.setattr(scheduled_jobs, "utcnow", lambda: now)
    cutoff = now - timedelta(hours=1)
    test_session.add_all([
        OtpFailureWindow(purpose="admin_reset", email="otp@example.test", attempts=3,
                         window_started_at=cutoff - timedelta(seconds=1)),
        OtpFailureWindow(purpose="donor_enrollment", email="otp@example.test", attempts=4,
                         window_started_at=cutoff),
        OtpFailureWindow(purpose="donor_reset", email="otp@example.test", attempts=5,
                         window_started_at=cutoff + timedelta(seconds=1)),
    ])
    await test_session.commit()

    for _ in range(2):
        await scheduled_jobs.purge_expired_auth_records(_FakeDb(test_session))

    windows = list(await test_session.scalars(select(OtpFailureWindow)))
    assert [(window.purpose, window.attempts, window.window_started_at) for window in windows] == [
        ("donor_reset", 5, cutoff + timedelta(seconds=1)),
    ]
