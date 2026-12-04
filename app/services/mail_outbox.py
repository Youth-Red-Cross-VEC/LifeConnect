"""Transactional intent, conditional claims and bounded SMTP recovery."""

import hashlib
import hmac
import logging
import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import get_settings
from app.core.database import Database
from app.models.blood_request import ResponseDetails
from app.models.mail_delivery import MailDelivery
from app.models.otp import OtpCode
from app.repositories.admin import AdminRepository
from app.repositories.blood_request import BloodRequestRepository
from app.services.audit_service import record_admin_action
from app.services.certificate_delivery import certificate_owner, deliver_certificate
from app.services.certificate_service import CertificateService, get_certificate_service
from app.services.email_service import EmailService, get_email_service
from app.services.erasure_service import lock_donor
from app.services.mail_outcome import RejectDelivery, RetryDelivery, delivery_id
from app.services.otp_service import _hash, store_otp
from app.utils.dates import utcnow

logger = logging.getLogger(__name__)


def operation_key(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


async def enqueue(
    session: AsyncSession,
    kind: str,
    operation: str,
    refs: dict[str, Any],
    *,
    group: str | None = None,
    job_id: str | None = None,
) -> str:
    from sqlalchemy.dialects.postgresql import insert as postgres
    from sqlalchemy.dialects.sqlite import insert as sqlite

    insert = postgres if session.get_bind().dialect.name == "postgresql" else sqlite
    operation = operation_key(operation)
    job_id = job_id or str(uuid.uuid4())
    await session.execute(
        insert(MailDelivery)
        .values(
            id=job_id,
            kind=kind,
            operation=operation,
            refs=refs,
            group_id=group,
        )
        .on_conflict_do_nothing(index_elements=["operation"])
    )
    result = await session.scalars(
        select(MailDelivery.id).where(MailDelivery.operation == operation)
    )
    return result.one()


def otp_for(job_id: str) -> str:
    # A random issuance ID is safe to store. Reconstruct the code only in memory.
    digest = hmac.digest(
        get_settings().SECRET_KEY.encode(), b"mail-otp-v1:" + job_id.encode(), hashlib.sha256
    )
    return str(100000 + int.from_bytes(digest, "big") % 900000)


async def queue_otp(session: AsyncSession, email: str, purpose: str) -> str:
    job_id = str(uuid.uuid4())
    record = await store_otp(session, email, otp_for(job_id), purpose, commit=False)
    return await enqueue(session, "otp", job_id, {"otp_id": record.id}, job_id=job_id)


def wake(
    tasks: BackgroundTasks,
    session: AsyncSession,
    job: str,
    *,
    mail: EmailService | None = None,
    cert: CertificateService | None = None,
) -> None:
    tasks.add_task(
        dispatch,
        async_sessionmaker(session.bind, expire_on_commit=False),
        job,
        mail=mail,
        cert=cert,
    )


async def _deliver(
    sessions: async_sessionmaker[AsyncSession],
    job: MailDelivery,
    mail: EmailService,
    cert: CertificateService | None,
) -> str:
    refs = job.refs
    async with sessions.begin() as session:
        if job.kind == "otp":
            row = await session.get(OtpCode, refs["otp_id"], with_for_update=True)
            code = otp_for(job.id)
            if (
                not row
                or row.expires_at <= utcnow()
                or row.attempts >= get_settings().OTP_MAX_ATTEMPTS
                or not hmac.compare_digest(row.code_hmac, _hash(code, row.purpose, row.email))
            ):
                return "cancelled"
            if row.purpose.endswith("_reset"):
                sent = await mail.send_otp_email(row.email, code, "Account holder")
            else:
                name = "New Admin" if row.purpose == "admin_invite" else "Donor"
                sent = await mail.send_otp_email(row.email, code, name, purpose=row.purpose)
            return "accepted" if sent else "uncertain"

        if job.kind in {"admins", "donor"}:
            request = await BloodRequestRepository(session).get_by_id(refs["request"])
            if not request or request.due_date <= utcnow():
                return "cancelled"
            if job.kind == "admins":
                if request.status != "Pending":
                    return "cancelled"
                admins = await AdminRepository(session).get_all_active(ids=refs["admins"])
                recipients = [a.email for a in admins if a.id in refs["admins"]]
                if not recipients:
                    return "cancelled"
                count = await mail.notify_admins_new_request(
                    recipients,
                    {
                        "patient_name": request.patient_name,
                        "blood_group": request.blood_group,
                        "hospital_name": request.hospital_name,
                        "units_required": request.units_required,
                        "due_date": str(request.due_date),
                    },
                )
            else:
                donor = await lock_donor(session, refs["donor"])
                if (
                    request.status not in {"Approved", "Ongoing"}
                    or not donor
                    or not donor.active_status
                    or not donor.is_available
                    or donor.blood_group != request.blood_group
                ):
                    return "cancelled"
                initials = " ".join(f"{part[0].upper()}." for part in request.patient_name.split())
                message = mail.build_blood_request_notification(
                    donor.email,
                    donor.name,
                    request.blood_group,
                    initials or "Patient",
                    request.hospital_name,
                    request.hospital.hospital_address if request.hospital else "",
                    request.contact_number if get_settings().NOTIFY_INCLUDE_CONTACT else None,
                    str(request.due_date),
                    request.attendant_name or "",
                    request.units_required,
                    request.request_reason or "",
                    request.patient_age,
                )
                count = await mail.send_many([message])
            return "accepted" if count == 1 else "uncertain"

        cert = cert or get_certificate_service()
        filename = refs.get("filename")
        if not filename:
            donor = await lock_donor(session, refs["donor"])
            request = await BloodRequestRepository(session).get_by_id(refs["request"])
            if not donor or not request:
                return "cancelled"
            filename = refs.get("reserved_filename")
            if not filename or not await certificate_owner(session, filename):
                donation_date = request.response.donation_date
                if donation_date is None:
                    return "failed"
                fields = {
                    "donor_name": donor.name,
                    "donation_date": donation_date.isoformat(),
                    "blood_group": donor.blood_group,
                    "location": request.hospital_name,
                }
                path = (
                    await cert.render_reserved(filename, **fields)
                    if filename
                    else await cert.generate_certificate(**fields)
                )
                filename = Path(path).name
                record_admin_action(
                    session,
                    refs["admin"],
                    "certificate.generate",
                    "certificate",
                    filename,
                    detail=f"donor_id={donor.id}",
                )
            await session.execute(
                update(MailDelivery)
                .where(MailDelivery.id == job.id)
                .values(refs={**refs, "filename": filename})
            )
    sent = await deliver_certificate(mail, cert, sessions, refs["donor"], refs["admin"], filename)
    return "accepted" if sent else "uncertain"


async def finish(session: AsyncSession, job: MailDelivery, state: str) -> None:
    if job.group_id:
        response = await session.get(ResponseDetails, job.group_id, with_for_update=True)
    job.state = state
    if state == "pending":
        job.due = utcnow() + timedelta(seconds=30 * 2 ** (job.attempts - 1))
    if state in {"accepted", "cancelled"}:
        job.refs = {}
    if state in {"uncertain", "failed"}:
        logger.warning("Mail delivery requires review id=%s state=%s", job.id, state)
    await session.flush()
    if job.group_id and response:
        states = set(
            await session.scalars(
                select(MailDelivery.state).where(MailDelivery.group_id == job.group_id)
            )
        )
        response.certificate_status = (
            "Sent"
            if states == {"accepted"}
            else (
                "Pending"
                if states & {"pending", "sending"}
                else "Unconfirmed" if "uncertain" in states else "Failed"
            )
        )


async def dispatch(
    sessions: async_sessionmaker[AsyncSession],
    job_id: str,
    *,
    mail: EmailService | None = None,
    cert: CertificateService | None = None,
) -> bool:
    now = utcnow()
    async with sessions.begin() as session:
        result = await session.execute(
            update(MailDelivery)
            .where(
                MailDelivery.id == job_id,
                MailDelivery.state == "pending",
                MailDelivery.due <= now,
            )
            .values(
                state="sending", attempts=MailDelivery.attempts + 1, due=now + timedelta(minutes=10)
            )
            .returning(MailDelivery.id)
        )
        if result.scalar_one_or_none() is None:
            return False
        job = await session.get_one(MailDelivery, job_id)
        session.expunge(job)
    token = delivery_id.set(job.id)
    try:
        state = await _deliver(sessions, job, mail or get_email_service(), cert)
    except RetryDelivery:
        state = "pending" if job.attempts < 5 else "failed"
    except RejectDelivery:
        state = "failed"
    except Exception:
        # Any unexpected failure after claim may have followed relay acceptance.
        state = "uncertain"
    finally:
        delivery_id.reset(token)
    async with sessions.begin() as session:
        current = await session.get_one(MailDelivery, job_id, with_for_update=True)
        if current.state != "sending" or current.attempts != job.attempts:
            return False
        await finish(session, current, state)
    return state == "accepted"


async def drain_mail(db: Database) -> bool:
    async with db.session_factory.begin() as session:
        expired = await session.scalars(
            select(MailDelivery)
            .where(
                MailDelivery.state == "sending",
                MailDelivery.due <= utcnow(),
            )
            .limit(100)
            .with_for_update(skip_locked=True)
        )
        for job in expired:
            await finish(session, job, "uncertain")
        jobs = list(
            await session.scalars(
                select(MailDelivery.id)
                .where(
                    MailDelivery.state == "pending",
                    MailDelivery.due <= utcnow(),
                )
                .order_by(MailDelivery.due, MailDelivery.id)
                .limit(100)
            )
        )
    for job_id in jobs:
        await dispatch(db.session_factory, job_id)
    return True
