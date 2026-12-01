"""Scheduler must be opt-in per process and jobs must not double-run."""

import asyncio
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import Settings
from app.core.scheduler import start_scheduler_if_enabled
from app.models.blood_request import BloodRequestDetails
from app.tasks import scheduled_jobs
from app.tasks.scheduled_jobs import try_job_lock
from tests.helpers import insert_request

BASE = dict(
    DATABASE_URL="sqlite+aiosqlite://", SECRET_KEY="k" * 40, GOOGLE_MAPS_API_KEY="x",
    MAIL_SERVER="x", MAIL_USERNAME="x", MAIL_PASSWORD="x", MAIL_FROM="a@example.com",
)


def test_scheduler_disabled_by_default():
    assert Settings(**BASE).SCHEDULER_ENABLED is False


@pytest.mark.asyncio
async def test_scheduler_not_started_when_disabled():
    assert start_scheduler_if_enabled(Settings(**BASE), object()) is None


@pytest.mark.asyncio
async def test_scheduler_not_started_when_this_process_opts_out():
    settings = Settings(**BASE, SCHEDULER_ENABLED=True, RUN_SCHEDULER=False)
    assert start_scheduler_if_enabled(settings, object()) is None


@pytest.mark.asyncio
async def test_scheduler_started_when_enabled():
    from app.core import scheduler as sched_mod

    started = start_scheduler_if_enabled(Settings(**BASE, SCHEDULER_ENABLED=True), object())
    try:
        assert started is not None
        jobs = set(started.get_jobs())
        assert {"expire_blood_requests", "activate_donor_status"} <= jobs
        assert "increment_donor_ages" not in jobs
    finally:
        started.shutdown()
        sched_mod.scheduler = None


@pytest.mark.asyncio
async def test_scheduler_emits_safe_job_outcomes(caplog):
    from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED
    from app.core import scheduler as sched_mod

    caplog.set_level("INFO")
    observed = asyncio.Event()
    received = []

    def collect(event):
        received.append(event)
        if len(received) == 3:
            observed.set()

    async def succeeds():
        return True

    async def fails():
        raise RuntimeError("synthetic-private-email@example.com")

    async def skips_lock():
        return False

    started = start_scheduler_if_enabled(Settings(**BASE, SCHEDULER_ENABLED=True), object())
    assert started is not None
    try:
        started.scheduler.add_listener(collect, EVENT_JOB_ERROR | EVENT_JOB_EXECUTED)
        for job in (succeeds, fails, skips_lock):
            started.scheduler.add_job(job, id=job.__name__)
        await asyncio.wait_for(observed.wait(), timeout=5)
    finally:
        started.shutdown()
        sched_mod.scheduler = None

    results = {record.job_id: record.outcome for record in caplog.records
               if record.getMessage() == "Scheduled job outcome" and record.scheduled_at}
    assert results == {"succeeds": "succeeded", "fails": "failed", "skips_lock": "skipped_lock"}
    assert "synthetic-private-email" not in caplog.text


@pytest.mark.asyncio
async def test_disabled_dedicated_worker_exits_and_disposes_database(monkeypatch):
    from app import scheduler_worker

    close = AsyncMock()
    monkeypatch.setattr(scheduler_worker, "get_settings", lambda: Settings(**BASE))
    monkeypatch.setattr(scheduler_worker, "init_db", lambda **kwargs: SimpleNamespace(close=close))
    with pytest.raises(SystemExit, match="Dedicated scheduler requires"):
        await scheduler_worker.main()
    close.assert_awaited_once()


@pytest.mark.skipif(os.name != "posix", reason="requires POSIX SIGTERM handling")
def test_dedicated_worker_shuts_down_cleanly_on_sigterm(tmp_path):
    log = tmp_path / "scheduler.log"
    env = {**os.environ, **BASE, "APP_ENV": "development", "SCHEDULER_ENABLED": "true",
           "RUN_SCHEDULER": "true", "SCHEDULER_TIMEZONE": "Asia/Kolkata"}
    with log.open("wb") as output, subprocess.Popen(
        [sys.executable, "-m", "app.scheduler_worker"], env=env, stdout=output, stderr=subprocess.STDOUT,
    ) as worker:
        try:
            # The process imports the full worker stack, including on emulated Linux.
            deadline = time.monotonic() + 120
            while worker.poll() is None and time.monotonic() < deadline:
                if "Scheduler started" in log.read_text(encoding="utf-8"):
                    break
                time.sleep(0.1)
            assert "Scheduler started" in log.read_text(encoding="utf-8"), f"Worker exit status: {worker.poll()}"
            worker.terminate()
            assert worker.wait(timeout=15) == 0
        finally:
            if worker.poll() is None:
                worker.kill()
    assert "Scheduler shutdown" in log.read_text(encoding="utf-8")
    assert "Database connections closed" in log.read_text(encoding="utf-8")


@pytest.mark.asyncio
async def test_job_lock_is_noop_on_sqlite(test_session):
    assert await try_job_lock(test_session, "expire_blood_requests") is True
    assert await try_job_lock(test_session, "expire_blood_requests") is True


async def test_expiration_does_not_expire_a_future_utc_deadline(test_engine, monkeypatch):
    # Midnight in Kolkata falls within the previous UTC calendar day.
    now = datetime(2001, 1, 1, 18, 30)
    monkeypatch.setattr(scheduled_jobs, "utcnow", lambda: now)
    sessions = async_sessionmaker(test_engine, expire_on_commit=False)
    async with sessions() as session:
        for n, seconds in enumerate((-1, 0, 1), start=1):
            req = await insert_request(session, n, status="Pending")
            req.due_date = now + timedelta(seconds=seconds)
        await session.commit()

    await scheduled_jobs.expire_blood_requests(SimpleNamespace(session=sessions.begin))
    async with sessions() as session:
        result = await session.execute(
            select(BloodRequestDetails.id, BloodRequestDetails.status)
        )
        assert dict(result.all()) == {"REQ-1": "Expired", "REQ-2": "Expired", "REQ-3": "Pending"}


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.environ.get("MIGRATION_TEST_DATABASE_URL"),
    reason="needs a throwaway Postgres (MIGRATION_TEST_DATABASE_URL)",
)
async def test_second_instance_cannot_take_the_same_job_lock():
    engine = create_async_engine(os.environ["MIGRATION_TEST_DATABASE_URL"])
    factory = async_sessionmaker(engine, class_=AsyncSession)
    try:
        async with factory() as first, factory() as second:
            assert await try_job_lock(first, "expire_blood_requests") is True
            assert await try_job_lock(second, "expire_blood_requests") is False
            assert await try_job_lock(second, "activate_donor_status") is True  # different job
            await first.commit()  # releases the transaction-level lock
            assert await try_job_lock(second, "expire_blood_requests") is True
    finally:
        await engine.dispose()
