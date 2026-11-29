"""Browser and scheduler coverage for a request through to the donor's dashboard."""

import re
from datetime import timedelta
from importlib import import_module
from types import SimpleNamespace
from unittest.mock import AsyncMock

from playwright.async_api import expect
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.models.blood_request import ResponseDetails
from app.services.certificate_service import CertificateService
from app.services.email_service import EmailService
from app.tasks.scheduled_jobs import expire_blood_requests
from app.utils.dates import utcnow
from tests.browser_donor_reset import ORIGIN, browser_route
from tests.browser_phase4_admin import browser_page, sign_in
from tests.helpers import insert_donor, insert_request


async def test_expired_request_closure_reaches_donor_donation_summary(
    client, test_session, test_engine, tmp_path, monkeypatch,
):
    await sign_in(client, test_session)
    donor = await insert_donor(test_session)
    wrong_group = await insert_donor(test_session, 2, blood_group="A+")
    donor_id, donor_email, wrong_group_id = donor.id, donor.email, wrong_group.id
    overdue = await insert_request(test_session, 1, status="Pending")
    future = await insert_request(test_session, 2, status="Pending")
    response_id = overdue.response_id
    now = utcnow()
    overdue.patient_name = "Elapsed deadline"
    overdue.due_date = now - timedelta(minutes=1)
    future.patient_name = "Future deadline"
    future.due_date = now + timedelta(days=2)
    await test_session.commit()

    notifications = AsyncMock()
    monkeypatch.setattr(EmailService, "send_many", notifications)
    certificates = CertificateService(output_dir=str(tmp_path / "certificates"))
    requests_api = import_module("app.api.v1.blood_requests")
    monkeypatch.setattr(requests_api, "get_certificate_service", lambda: certificates)

    accepted_files = []

    async def accept_certificate(**message):
        attachment = message["attachment_path"]
        assert message["to"] == donor_email
        assert attachment.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        accepted_files.append(attachment)
        return True

    certificate_mail = AsyncMock(side_effect=accept_certificate)
    monkeypatch.setattr(EmailService, "send_email", certificate_mail)
    sessions = async_sessionmaker(test_engine)

    async with browser_page(browser_route(client, "/not-tracked", [])) as page:
        page.on("dialog", lambda dialog: dialog.accept())
        await page.goto(f"{ORIGIN}/admin/requests/new")
        row = page.get_by_role("row").filter(has_text="Elapsed deadline")
        await row.get_by_role("button", name="View Details").click()
        await page.get_by_role("button", name="Approve & Notify Donors").click()
        await expect(page.get_by_role("alert")).to_contain_text("deadline has passed")
        notifications.assert_not_awaited()

        await expire_blood_requests(SimpleNamespace(session=sessions.begin))
        await test_session.refresh(overdue)
        await test_session.refresh(future)
        assert overdue.status == "Expired" and future.status == "Pending"
        await page.reload()
        await expect(page.get_by_text("Future deadline", exact=True)).to_be_visible()
        await expect(row).to_have_count(0)
        await page.get_by_role("link", name="Expired Requests", exact=True).click()
        await row.get_by_role("button", name="View Details").click()

        donation_day = now.date().isoformat()
        await page.get_by_label("Report", exact=True).fill("Synthetic donation completed")
        await page.get_by_label("Donation Date", exact=True).fill(donation_day)
        await page.get_by_label("Units Donated", exact=True).fill("1")
        participants = page.get_by_label("Responded Donor IDs", exact=False)
        close_with_certificate = page.get_by_role("button", name="Close Request and Send Certificate")
        await participants.fill(wrong_group_id)
        await close_with_certificate.click()
        await expect(page.get_by_role("alert")).to_contain_text("blood group does not match the request")
        await test_session.refresh(overdue)
        assert overdue.status == "Expired"
        certificate_mail.assert_not_awaited()

        await participants.fill(donor_id)
        async with page.expect_response(f"{ORIGIN}/api/v1/blood-requests/{overdue.id}/close", timeout=20_000) as close_result:
            await close_with_certificate.click()
        assert (await close_result.value).ok
        await expect(page.get_by_text("No expired requests.", exact=True)).to_be_visible()
        await page.get_by_role("link", name="Closed Requests", exact=True).click()
        await expect(row).to_be_visible()
        response = await test_session.get(ResponseDetails, response_id, populate_existing=True)
        assert (response.status, response.units_donated, response.donor_ids) == ("Completed", 1, donor_id)
        assert response.certificate_status == "Sent"
        certificate_mail.assert_awaited_once()
        assert len(accepted_files) == 1 and not accepted_files[0].exists()

        await page.get_by_role("button", name="Logout", exact=True).click()
        await expect(page.get_by_role("status")).to_have_text("Signed out successfully.")
        await page.goto(f"{ORIGIN}/donor/dashboard")
        await expect(page.get_by_role("heading", name="Donor Login")).to_be_visible()
        await page.get_by_label("Email:", exact=True).fill(donor_email)
        await page.get_by_label("Password:", exact=True).fill("Secret123")
        await page.get_by_role("button", name="Login", exact=True).click()
        await expect(page.get_by_label("Times Donated:")).to_have_value("1")
        await expect(page.get_by_label("Last Donated Date:")).to_have_value(re.compile(f"^{donation_day}"))
