"""Request creation, administrator decisions, pagination and close against real APIs."""
import asyncio
from datetime import timedelta
from importlib import import_module
import os
from urllib.parse import urlsplit
from unittest.mock import AsyncMock

import pytest
from playwright.async_api import async_playwright, expect
from sqlalchemy import func, select

from app.models.admin import AdminDetails
from app.models.blood_request import BloodRequestDetails, ResponseDetails
from app.models.donor import DonorDetail
from app.services.email_service import EmailService
from app.utils.dates import utcnow
from tests.browser_donor_reset import ORIGIN, browser_route
from tests.helpers import insert_admin, insert_donor, insert_request

CORS = {"access-control-allow-origin": ORIGIN, "access-control-allow-credentials": "true"}


async def login(client, role):
    result = await client.post(f"/api/v1/auth/{role}/login", json={"email": f"{role}1@example.com", "password": "Secret123"})
    assert result.status_code == 200


async def test_creation_search_retry_duplicate_guard_and_private_confirmation(client, test_session):
    await insert_donor(test_session)
    await insert_request(test_session)
    await login(client, "donor")
    serve = browser_route(client, "/api/v1/blood-requests/", [])
    searched = False
    posts = []

    async def handle(route):
        nonlocal searched
        path = urlsplit(route.request.url).path
        if path == "/api/v1/hospitals/autofill" and not searched:
            searched = True
            await route.fulfill(status=503, headers=CORS, content_type="application/json", body='{"detail":"Hospital lookup temporarily unavailable"}')
        elif path == "/api/v1/blood-requests/" and route.request.method == "POST":
            posts.append(route.request.post_data_json)
            if len(posts) == 1:
                await route.fulfill(status=422, headers=CORS, content_type="application/json", body='{"detail":[{"msg":"Please check the request reason"}]}')
            else:
                await serve(route)
        else:
            await serve(route)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page(timezone_id="Asia/Kolkata")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            await page.route("**/*", handle)
            await page.goto(f"{ORIGIN}/donor/generate-request")
            due = (utcnow() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
            for name, value in {"patient_name": "Phase Four Patient", "attendant_name": "Contact", "patient_age": "0",
                                "contact_number": "9000000000", "units_required": "1", "request_reason": "Synthetic request",
                                "due_date": due, "hospital_name": "Example"}.items():
                await page.locator(f"#{name}").fill(value)
            await page.locator("#blood_group").select_option("O+")
            await expect(page.get_by_role("alert")).to_contain_text("Hospital lookup temporarily unavailable")
            await page.get_by_role("button", name="Retry hospital search").click()
            await page.get_by_role("button", name="Example General Hospital", exact=True).click()
            await page.get_by_role("button", name="Submit Request", exact=True).click()
            await expect(page.get_by_role("alert")).to_have_text("Please check the request reason")
            await expect(page.locator("#patient_name")).to_have_value("Phase Four Patient")
            expected_deadline = await page.evaluate("value => new Date(value).toISOString()", due)
            await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
            await expect(page.get_by_role("region", name="Submitted request details")).to_contain_text("Phase Four Patient")
            assert len(posts) == 2 and posts[-1]["patient_age"] == 0
            assert posts[-1]["due_date"] == expected_deadline
            assert await page.evaluate("history.state.usr == null")
            assert await test_session.scalar(select(func.count()).select_from(BloodRequestDetails).where(
                BloodRequestDetails.patient_name == "Phase Four Patient")) == 1
            await page.reload()
            await expect(page.get_by_text("No request details are available", exact=False)).to_be_visible()
            await expect(page.get_by_role("heading", name="Request Received!", exact=True)).not_to_be_visible()
            assert errors == []
        finally:
            await browser.close()


async def test_pending_details_pagination_error_body_approval_and_decline(client, test_session, monkeypatch):
    await insert_admin(test_session)
    eligible = await insert_donor(test_session)
    await insert_donor(test_session, 2, blood_group="A+")
    await insert_donor(test_session, 3, active=False)
    paused = await insert_donor(test_session, 4)
    paused.availability_paused = True
    paused.is_available = False
    cooling_down = await insert_donor(test_session, 5)
    cooling_down.last_donated_date = utcnow() - timedelta(days=1)
    for n in range(1, 27):
        request = await insert_request(test_session, n, status="Pending")
        request.patient_name = f"Patient {n}"
        request.due_date = utcnow() + timedelta(days=5, minutes=n)
    await test_session.commit()
    await login(client, "admin")
    notifications = AsyncMock()
    monkeypatch.setattr(EmailService, "send_many", notifications)
    serve = browser_route(client, "/api/v1/blood-requests/", [])
    approves = []
    first_list = True
    first_detail = True
    started, release = asyncio.Event(), asyncio.Event()

    async def handle(route):
        nonlocal first_list, first_detail
        path = urlsplit(route.request.url).path
        if path.endswith("/pending") and first_list:
            first_list = False
            await route.fulfill(status=503, headers=CORS, content_type="application/json", body='{"detail":"List temporarily unavailable"}')
        elif path == "/api/v1/blood-requests/REQ-1" and first_detail:
            first_detail = False
            await route.fulfill(status=503, headers=CORS, content_type="application/json", body='{"detail":"Details temporarily unavailable"}')
        elif path.endswith("/REQ-1/approve"):
            approves.append(path)
            if len(approves) == 1:
                await route.fulfill(status=503, headers=CORS, content_type="application/json", body='{"error":"Approval temporarily unavailable"}')
            else:
                started.set()
                await release.wait()
                await serve(route)
        else:
            await serve(route)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page()
            page.on("dialog", lambda dialog: dialog.accept())
            await page.route("**/*", handle)
            await page.goto(f"{ORIGIN}/admin/requests/new")
            await expect(page.get_by_role("alert")).to_contain_text("List temporarily unavailable")
            await page.get_by_role("button", name="Try again").click()
            await expect(page.get_by_text("Patient 1", exact=True)).to_be_visible()
            await page.get_by_role("button", name="Next page").click()
            await expect(page.get_by_text("Patient 26", exact=True)).to_be_visible()
            await page.get_by_role("button", name="Previous page").click()
            row = page.get_by_role("row").filter(has=page.get_by_text("Patient 1", exact=True))
            await row.get_by_role("button", name="View Details").click()
            await expect(page.get_by_role("alert")).to_contain_text("Details temporarily unavailable")
            await page.get_by_role("button", name="Try again").click()
            await expect(page.get_by_text("9000200001", exact=True)).to_be_visible()
            await page.get_by_role("button", name="Approve & Notify Donors").click()
            await expect(page.get_by_role("alert")).to_contain_text("Approval temporarily unavailable")
            await expect(page.get_by_text("Patient 1", exact=True).first).to_be_visible()
            await page.get_by_role("button", name="Approve & Notify Donors").evaluate("button => { button.click(); button.click(); }")
            await asyncio.wait_for(started.wait(), timeout=10)
            await expect(page.get_by_role("button", name="Decline Request")).to_be_disabled()
            await expect(page.get_by_role("button", name="Next page")).to_be_disabled()
            await expect(page.get_by_role("button", name="Hide Details")).to_be_disabled()
            await expect(page.get_by_role("status").filter(has_text="Updating request...")).to_be_visible()
            release.set()
            await expect(page.get_by_role("status").filter(has_text="Notifications queued for 1 donors.")).to_be_visible()
            await expect(page.get_by_text("Patient 1", exact=True)).not_to_be_visible()
            assert len(approves) == 2
            notifications.assert_awaited_once()
            messages, = notifications.await_args.args
            assert [message["to"] for message in messages] == [eligible.email]
            assert (await test_session.get(AdminDetails, "ADM-1")).approved_donation_count == 1
            # Refresh after mutation fills the vacated page slot instead of skipping Patient 26.
            await expect(page.get_by_role("button", name="View Details")).to_have_count(25)
            row = page.get_by_role("row").filter(has=page.get_by_text("Patient 2", exact=True))
            await row.get_by_role("button", name="View Details").click()
            await page.get_by_role("button", name="Decline Request").click()
            await expect(page.get_by_role("status").filter(has_text="declined")).to_be_visible()
            assert (await test_session.get(BloodRequestDetails, "REQ-2")).status == "Declined"
        finally:
            release.set()
            await browser.close()


@pytest.mark.parametrize("status,path,empty", [("Approved", "ongoing", "No ongoing requests."), ("Expired", "expired", "No expired requests.")])
async def test_close_validates_both_buttons_preserves_conflict_input_and_records_once(
    client, test_session, monkeypatch, status, path, empty,
):
    await insert_admin(test_session)
    await insert_donor(test_session)
    await insert_request(test_session, status=status)
    await login(client, "admin")
    certificates = AsyncMock(return_value=True)
    monkeypatch.setattr(
        import_module("app.services.mail_outbox"), "deliver_certificate", certificates
    )
    serve = browser_route(client, "/api/v1/blood-requests/", [])
    posts = []
    started, release = asyncio.Event(), asyncio.Event()

    async def handle(route):
        if urlsplit(route.request.url).path.endswith("/REQ-1/close"):
            posts.append(route.request.post_data_json)
            if len(posts) == 1:
                await route.fulfill(status=409, headers=CORS, content_type="application/json", body='{"detail":"Request changed; reload before retrying"}')
            else:
                started.set()
                await release.wait()
                await serve(route)
        else:
            await serve(route)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page()
            await page.route("**/*", handle)
            await page.goto(f"{ORIGIN}/admin/requests/{path}")
            await page.get_by_role("button", name="View Details").click()
            await page.get_by_role("button", name="Close Request and Send Certificate").click()
            assert posts == [], "certificate button must honor required donation date"
            await page.get_by_label("Report", exact=True).fill("Synthetic donation")
            await page.get_by_label("Donation Date", exact=True).fill(utcnow().date().isoformat())
            await page.get_by_label("Units Donated", exact=True).fill("3")
            await page.get_by_role("button", name="Close Request and Send Certificate").click()
            assert posts == [], "both buttons honor the request's unit limit"
            await page.get_by_label("Units Donated", exact=True).fill("1")
            await page.get_by_label("Responded Donor IDs", exact=False).fill("DON-1")
            page.once("dialog", lambda dialog: dialog.dismiss())
            await page.get_by_role("button", name="Close Request", exact=True).click()
            assert posts == []
            page.on("dialog", lambda dialog: dialog.accept())
            await page.get_by_role("button", name="Close Request", exact=True).click()
            await expect(page.get_by_role("alert")).to_contain_text("Request changed")
            await expect(page.get_by_label("Report", exact=True)).to_have_value("Synthetic donation")
            await page.locator("form").evaluate("form => { const b = form.querySelector('[value=certificates]'); form.requestSubmit(b); form.requestSubmit(b); }")
            await asyncio.wait_for(started.wait(), timeout=10)
            await expect(page.get_by_label("Report", exact=True)).to_be_disabled()
            release.set()
            await expect(page.get_by_text(empty, exact=True)).to_be_visible()
            assert len(posts) == 2 and posts[-1]["send_certificates"] is True
            assert (await test_session.get(DonorDetail, "DON-1")).number_of_times_donated == 1
            assert (await test_session.get(ResponseDetails, "RESP-1")).certificate_status == "Sent"
            certificates.assert_awaited_once()
        finally:
            release.set()
            await browser.close()
