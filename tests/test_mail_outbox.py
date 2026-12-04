"""Crash recovery and SMTP acceptance with synthetic accounts and disposable fixtures."""

import asyncio
import json
import os
import socket
import subprocess
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace
from urllib.request import urlopen
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.config import get_settings
from app.models.mail_delivery import MailDelivery
from app.models.otp import OtpCode
from app.services.certificate_service import CertificateService
from app.services.email_service import EmailService
from app.services.mail_outbox import dispatch, drain_mail, enqueue, queue_otp
from app.services.mail_outcome import RetryDelivery
from app.services.otp_service import PURPOSE_DONOR_ENROLLMENT
from app.tasks.reconcile_mail import reconcile
from app.utils.dates import utcnow
from tests.helpers import insert_admin, insert_donor, insert_request


async def test_populated_outbox_refuses_downgrade(postgres_security_engine):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    revision = import_module("migrations.versions.2026_12_01_0016_mail_outbox")

    def check(connection):
        with Operations.context(MigrationContext.configure(connection)):
            revision.upgrade()
            connection.execute(
                MailDelivery.__table__.insert().values(
                    id=str(uuid4()), operation="fixture", kind="otp", refs={}
                )
            )
            with pytest.raises(RuntimeError, match="outbox"):
                revision.downgrade()
            assert connection.scalar(select(MailDelivery.operation)) == "fixture"

    async with postgres_security_engine.begin() as connection:
        await connection.run_sync(check)


async def test_issuance_and_mail_intent_roll_back_together(test_session):
    await queue_otp(test_session, "synthetic@example.com", PURPOSE_DONOR_ENROLLMENT)
    await test_session.rollback()
    assert not await test_session.scalar(select(OtpCode.id))
    assert not await test_session.scalar(select(MailDelivery.id))


async def test_certificate_without_recorded_date_fails_before_smtp(
    test_engine, test_session, tmp_path
):
    await insert_donor(test_session)
    await insert_request(test_session, status="Closed")
    sessions = async_sessionmaker(test_engine, expire_on_commit=False)
    async with sessions.begin() as session:
        job = await enqueue(
            session,
            "certificate",
            "legacy-missing-date",
            {
                "donor": "DON-1",
                "request": "REQ-1",
                "admin": "ADM-fixture",
            },
        )
    service = CertificateService(output_dir=str(tmp_path / "certificates"))
    assert not await dispatch(sessions, job, mail=object(), cert=service)
    async with sessions() as session:
        assert (await session.get(MailDelivery, job)).state == "failed"
    assert await service.list_certificates() == []


async def test_restart_retry_limit_and_uncertain_reconciliation(test_engine):
    sessions = async_sessionmaker(test_engine, expire_on_commit=False)
    async with sessions.begin() as session:
        job = await queue_otp(session, "otp@example.com", PURPOSE_DONOR_ENROLLMENT)
    calls = 0

    class Offline:
        async def send_otp_email(self, *args, **kwargs):
            nonlocal calls
            calls += 1
            raise RetryDelivery

    for attempt in range(1, 6):
        assert not await dispatch(sessions, job, mail=Offline())
        async with sessions.begin() as session:
            row = await session.get(MailDelivery, job)
            assert row.attempts == calls == attempt
            if attempt < 5:
                assert row.state == "pending" and row.due > utcnow()
                row.due = utcnow()
            else:
                assert row.state == "failed"
    async with sessions.begin() as session:
        crash = await queue_otp(session, "otp@example.com", PURPOSE_DONOR_ENROLLMENT)
        row = await session.get(MailDelivery, crash)
        row.state, row.attempts, row.due = "sending", 1, utcnow()
    await drain_mail(SimpleNamespace(session_factory=sessions))
    assert not await dispatch(sessions, crash, mail=Offline())
    async with sessions.begin() as session:
        assert (await session.get(MailDelivery, crash)).state == "uncertain"
        await reconcile(session, crash, "accepted", str(uuid4()))
    assert not await dispatch(sessions, crash, mail=Offline())
    assert calls == 5


async def test_superseded_code_cancelled_before_submission(test_engine):
    sessions = async_sessionmaker(test_engine)
    async with sessions.begin() as session:
        old = await queue_otp(session, "otp@example.com", PURPOSE_DONOR_ENROLLMENT)
        await queue_otp(session, "otp@example.com", PURPOSE_DONOR_ENROLLMENT)
    assert not await dispatch(sessions, old, mail=object())
    async with sessions() as session:
        assert (await session.get(MailDelivery, old)).state == "cancelled"


async def test_mailpit_outbox_workflows(test_engine, test_session, tmp_path):
    binary = os.getenv("LC_TEST_MAILPIT")
    if not binary:
        pytest.skip("Set LC_TEST_MAILPIT to a local Mailpit executable")
    with socket.socket() as smtp, socket.socket() as http:
        smtp.bind(("127.0.0.1", 0))
        http.bind(("127.0.0.1", 0))
        port, ui = smtp.getsockname()[1], http.getsockname()[1]
    env = {k: v for k, v in os.environ.items() if not k.startswith("MP_")}
    env.update(
        MP_DATABASE=str(tmp_path / "mail.db"),
        MP_SMTP_BIND_ADDR=f"127.0.0.1:{port}",
        MP_UI_BIND_ADDR=f"127.0.0.1:{ui}",
        MP_DISABLE_VERSION_CHECK="true",
        MP_SMTP_ALLOWED_RECIPIENTS=r"(?i)@example\.com$",
    )
    process = subprocess.Popen(
        [Path(binary).resolve()],
        env=env,
        cwd=tmp_path,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        for _ in range(100):
            assert process.poll() is None
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    break
            except OSError:
                await asyncio.sleep(0.05)
        mail = EmailService(
            get_settings().model_copy(
                update={
                    "MAIL_SERVER": "127.0.0.1",
                    "MAIL_PORT": port,
                    "MAIL_FROM": "app@example.com",
                    "MAIL_USERNAME": None,
                    "MAIL_PASSWORD": None,
                    "MAIL_USE_TLS": False,
                }
            )
        )
        cert = CertificateService(output_dir=str(tmp_path / "certificates"))
        sessions = async_sessionmaker(test_engine, expire_on_commit=False)
        await insert_donor(test_session)
        await insert_admin(test_session)
        request = await insert_request(test_session)
        from app.models.blood_request import ResponseDetails

        response = await test_session.get(ResponseDetails, request.response_id)
        response.donation_date = utcnow().date()
        await test_session.commit()
        async with sessions.begin() as session:
            jobs = [await queue_otp(session, "otp@example.com", PURPOSE_DONOR_ENROLLMENT)]
            jobs.append(
                await enqueue(
                    session, "donor", "notification", {"request": "REQ-1", "donor": "DON-1"}
                )
            )
            jobs.append(
                await enqueue(
                    session,
                    "certificate",
                    "close",
                    {
                        "request": "REQ-1",
                        "donor": "DON-1",
                        "admin": "ADM-1",
                    },
                    group="RESP-1",
                )
            )
        for job in jobs:
            assert await dispatch(sessions, job, mail=mail, cert=cert)
            assert not await dispatch(sessions, job, mail=mail, cert=cert)
        with urlopen(f"http://127.0.0.1:{ui}/api/v1/messages", timeout=3) as reply:
            inbox = json.load(reply)
        assert inbox["total"] == 3
        assert {msg["MessageID"].strip("<>") for msg in inbox["messages"]} == {
            f"{job}@mail.lifeconnect.invalid" for job in jobs
        }
        assert sum(msg["Attachments"] for msg in inbox["messages"]) == 1
    finally:
        process.terminate()
        process.wait(timeout=10)


async def test_postgres_workers_claim_once(postgres_security_engine, monkeypatch):
    engine = postgres_security_engine
    async with engine.begin() as conn:
        await conn.run_sync(MailDelivery.__table__.create)
    sessions = async_sessionmaker(engine)
    async with sessions.begin() as session:
        job = await enqueue(session, "admins", "one-event", {})
        assert await enqueue(session, "admins", "one-event", {}) == job
    started, release = asyncio.Event(), asyncio.Event()
    submissions = []

    async def deliver(*args):
        submissions.append(job)
        started.set()
        await release.wait()
        return "accepted"

    monkeypatch.setattr("app.services.mail_outbox._deliver", deliver)
    first = asyncio.create_task(dispatch(sessions, job))
    try:
        await asyncio.wait_for(started.wait(), timeout=5)
        assert not await dispatch(sessions, job)
    finally:
        release.set()
        assert await first
    assert submissions == [job]
