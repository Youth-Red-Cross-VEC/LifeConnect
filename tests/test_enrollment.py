"""Mailbox ownership is required before registration can disclose account availability."""
from httpx import ASGITransport, AsyncClient
from app.main import app
from app.services.email_service import EmailService
from tests.helpers import insert_admin, insert_donor, registration_payload
from unittest.mock import AsyncMock
from datetime import timedelta
from sqlalchemy import update
from app.models.otp import OtpCode
from app.utils.dates import utcnow

REGISTER = "/api/v1/donors/register"


async def test_registration_code_protects_membership_and_enables_login(client, test_session, monkeypatch):
    await insert_donor(test_session)
    await insert_admin(test_session, 1)
    sent = {}

    async def capture(self, email, otp, name, purpose):
        assert purpose == "donor_enrollment"
        sent[email] = otp
        return True

    monkeypatch.setattr(EmailService, "send_otp_email", capture)
    replies = []
    addresses = ("donor1@example.com", "admin1@example.com", "new@example.com")
    for index, email in enumerate(addresses, 1):
        transport = ASGITransport(app=app, client=(f"192.0.2.{index}", 4000))
        async with AsyncClient(transport=transport, base_url="http://test") as visitor:
            body = registration_payload(email)
            request = await visitor.post(f"{REGISTER}/code", json={"email": email})
            assert request.status_code == 200
            replies.append(request.json())
            missing = await visitor.post(REGISTER, json=body)
            assert missing.status_code == 422
            assert body["password"] not in missing.text
            invalid = await visitor.post(REGISTER, json={**body, "enrollment_code": f"{(int(sent[email]) + 1) % 1000000:06d}"})
            assert invalid.status_code == 400
            assert invalid.json()["detail"] == "Invalid or expired registration code"
    assert replies[0] == replies[1] == replies[2]
    email = "new@example.com"
    body = {**registration_payload(email), "enrollment_code": sent[email]}
    assert (await client.post(REGISTER, json=body)).status_code == 201
    assert (await client.post(REGISTER, json=body)).status_code == 400
    login = await client.post("/api/v1/auth/donor/login", json={"email": email, "password": body["password"]})
    assert login.status_code == 200


async def test_duplicate_registration_requires_valid_mailbox_code(client, test_session, monkeypatch):
    await insert_donor(test_session)
    send = AsyncMock(return_value=True)
    monkeypatch.setattr(EmailService, "send_otp_email", send)
    assert (await client.post(f"{REGISTER}/code", json={"email": "donor1@example.com"})).status_code == 200
    code = send.call_args.args[1]
    result = await client.post(REGISTER, json={**registration_payload("donor1@example.com"), "enrollment_code": code})
    assert result.status_code == 409
    assert result.json() == {"detail": "Unable to register with these details"}
    assert (await client.post("/api/v1/auth/donor/login", json={
        "email": "donor1@example.com", "password": "Secret123",
    })).status_code == 200


async def test_enrollment_provider_failure_can_be_retried(client, monkeypatch):
    send = AsyncMock(side_effect=[False, True])
    monkeypatch.setattr(EmailService, "send_otp_email", send)
    body = {"email": "new@example.com"}
    failed = await client.post(f"{REGISTER}/code", json=body)
    assert failed.status_code == 502
    assert failed.json() == {"detail": "Could not send the verification email. Please retry."}
    assert (await client.post(f"{REGISTER}/code", json=body)).status_code == 200
    code = send.call_args.args[1]
    assert (await client.post(REGISTER, json={**registration_payload(body["email"]), "enrollment_code": code})).status_code == 201


async def test_enrollment_resend_invalidates_previous_code_and_expiry_is_enforced(client, test_session, monkeypatch):
    send = AsyncMock(return_value=True)
    monkeypatch.setattr(EmailService, "send_otp_email", send)
    codes = iter(["123456", "654321"])
    monkeypatch.setattr("app.api.v1.donors.generate_otp", lambda: next(codes))
    for _ in range(2):
        assert (await client.post(f"{REGISTER}/code", json={"email": "new@example.com"})).status_code == 200
    body = registration_payload("new@example.com")
    assert (await client.post(REGISTER, json={**body, "enrollment_code": "123456"})).status_code == 400
    await test_session.execute(update(OtpCode).values(expires_at=utcnow() - timedelta(seconds=1)))
    await test_session.commit()
    assert (await client.post(REGISTER, json={**body, "enrollment_code": "654321"})).status_code == 400
