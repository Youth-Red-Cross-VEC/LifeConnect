"""Real administrator API/browser journeys using only disposable synthetic data."""
from contextlib import asynccontextmanager
import os
from unittest.mock import AsyncMock
from urllib.parse import urlsplit

from playwright.async_api import async_playwright, expect
from sqlalchemy import select

from app.api.auth.utils import create_access_token
from app.core.request_status import AdminRole
from app.main import app
from app.models.admin import AdminDetails
from app.models.donor import DonorDetail
from app.models.hospital import HospitalDetails
from app.services.certificate_service import CertificateService, get_certificate_service
from app.services.email_service import EmailService
from tests.browser_donor_reset import ORIGIN, browser_route
from tests.helpers import insert_admin, insert_donor, insert_request

CORS = {"access-control-allow-origin": ORIGIN, "access-control-allow-credentials": "true"}


async def sign_in(client, test_session, role=AdminRole.ADMIN):
    await insert_admin(test_session, 1, role=role)
    result = await client.post("/api/v1/auth/admin/login", json={"email": "admin1@example.com", "password": "Secret123"})
    assert result.status_code == 200


async def test_admin_login_destination_and_query_response_recovery(client, test_session):
    await insert_admin(test_session, 1)
    query = await client.post("/api/v1/queries/", json={
        "user_name": "Synthetic Visitor", "user_email": "visitor@example.com", "user_query": "How can I donate?",
    })
    assert query.status_code == 201
    query_id = query.json()["id"]
    posts, replies = [], []
    serve = browser_route(client, "/api/v1/auth/admin/login", posts)

    async def handle(route):
        if route.request.url.startswith("https://www.google.com/recaptcha/api.js"):
            await route.fulfill(content_type="application/javascript", body="window.grecaptcha = { ready: cb => cb(), execute: () => Promise.resolve('synthetic-test-token') };")
            return
        if "/queries/" in urlsplit(route.request.url).path and route.request.method in {"POST", "PUT", "PATCH"}:
            replies.append(route.request.post_data_json)
            if len(replies) == 1:
                await route.fulfill(status=503, headers=CORS, content_type="application/json", body='{"detail":"Response temporarily unavailable"}')
                return
        await serve(route)

    async with browser_page(handle) as page:
        await page.goto(f"{ORIGIN}/admin/queries")
        await expect(page.get_by_role("heading", name="Admin Login", exact=True)).to_be_visible()
        await page.get_by_label("Email:", exact=True).fill("admin1@example.com")
        await page.get_by_label("Password:", exact=True).fill("Incorrect123")
        await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
        await expect(page.get_by_role("alert")).to_have_text("Invalid email or password")
        assert len(posts) == 1
        await page.get_by_label("Password:", exact=True).fill("Secret123")
        await page.get_by_role("button", name="Login", exact=True).click()
        await expect(page).to_have_url(f"{ORIGIN}/admin/queries")
        response = page.get_by_role("textbox", name=f"Response to query {query_id}")
        await response.fill("Please register as a donor.")
        await page.locator("form.response-form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
        await expect(page.get_by_role("alert")).to_contain_text("Response temporarily unavailable")
        await expect(response).to_have_value("Please register as a donor.")
        assert len(replies) == 1
        await page.get_by_role("button", name="Submit Response", exact=True).click()
        await expect(page.get_by_role("status").filter(has_text="Response submitted")).to_be_visible()
        await expect(page.get_by_role("cell", name="Please register as a donor.", exact=True)).to_be_visible()
        assert len(replies) == 2


@asynccontextmanager
async def browser_page(handler):
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            await page.route("**/*", handler)
            yield page
            assert errors == []
        finally:
            await browser.close()


async def test_admin_profile_load_retry_whitelisted_save_and_duplicate_guard(client, test_session):
    await sign_in(client, test_session)
    serve = browser_route(client, "/api/v1/admins", [])
    first_load = True
    updates = []

    async def handle(route):
        nonlocal first_load
        path = urlsplit(route.request.url).path
        if path.endswith("/admins/me/profile") and first_load:
            first_load = False
            await route.fulfill(status=503, headers=CORS, content_type="application/json", body='{"detail":"Profile temporarily unavailable"}')
        elif path.endswith("/admins/ADM-1") and route.request.method == "PUT":
            updates.append(route.request.post_data_json)
            if len(updates) == 1:
                await route.fulfill(status=422, headers=CORS, content_type="application/json", body='{"detail":[{"msg":"Check the phone number"}]}')
            else:
                await serve(route)
        else:
            await serve(route)

    async with browser_page(handle) as page:
        await page.goto(f"{ORIGIN}/admin/profile")
        await expect(page.get_by_role("alert")).to_contain_text("Profile temporarily unavailable")
        await page.get_by_role("button", name="Try again").click()
        await expect(page.get_by_label("Name:", exact=True)).to_have_value("Admin 1")
        for field in ("email", "department", "role", "date_of_birth", "vec_registration_number"):
            assert await page.locator(f"#record-{field}").get_attribute("readonly") is not None
        assert await page.locator('input[type="password"]').count() == 0
        await page.get_by_label("Name:", exact=True).fill("  Updated Admin  ")
        await page.get_by_label("Contact Number:", exact=True).fill("+91 (900) 000-1234")
        await page.get_by_role("button", name="Update Details").click()
        await expect(page.get_by_role("alert")).to_have_text("Check the phone number")
        await expect(page.get_by_label("Name:", exact=True)).to_have_value("  Updated Admin  ")
        await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
        await expect(page.get_by_role("status")).to_have_text("Details updated successfully.")
        assert len(updates) == 2 and set(updates[-1]) == {"username", "mobile_number"}
        await expect(page.get_by_label("Name:", exact=True)).to_have_value("Updated Admin")
        await expect(page.get_by_label("Contact Number:", exact=True)).to_have_value("+919000001234")


async def test_donor_search_readonly_details_status_confirmation_and_revocation(client, test_session):
    await sign_in(client, test_session)
    await insert_donor(test_session, 1)
    await insert_donor(test_session, 2, blood_group="A+")
    token = create_access_token({"sub": "DON-1", "user_type": "donor", "email": "donor1@example.com", "tv": 0})
    posts = []
    serve = browser_route(client, "/api/v1/donors", [])

    async def handle(route):
        if route.request.method == "POST" and "/donors/" in urlsplit(route.request.url).path:
            posts.append(urlsplit(route.request.url).path)
        await serve(route)

    async with browser_page(handle) as page:
        await page.goto(f"{ORIGIN}/admin/donors")
        await page.get_by_label("Search by Name:").fill("Donor1")
        await page.get_by_label("Search by Blood Group:").select_option("O+")
        await page.get_by_role("button", name="Search", exact=True).click()
        await expect(page.get_by_role("button", name="Modify Donor")).to_have_count(1)
        await page.get_by_role("button", name="Modify Donor").click()
        await expect(page.get_by_text("9000000001", exact=True)).to_be_visible()
        assert await page.locator('input[type="password"]').count() == 0
        page.once("dialog", lambda dialog: dialog.dismiss())
        await page.get_by_role("button", name="Deactivate donor", exact=True).click()
        assert posts == []
        page.on("dialog", lambda dialog: dialog.accept())
        await page.get_by_role("button", name="Deactivate donor", exact=True).evaluate("button => { button.click(); button.click(); }")
        await expect(page.get_by_role("button", name="Activate donor", exact=True)).to_be_visible()
        assert posts == ["/api/v1/donors/DON-1/deactivate"]
        await page.get_by_role("button", name="Activate donor", exact=True).click()
        await expect(page.get_by_role("button", name="Deactivate donor", exact=True)).to_be_visible()
        assert (await client.get("/api/v1/donors/DON-1", headers={"Authorization": f"Bearer {token}"})).status_code == 401
        await test_session.refresh(await test_session.get(DonorDetail, "DON-1"))


async def test_hospital_paging_edit_create_and_referenced_delete_rejection(client, test_session):
    await sign_in(client, test_session)
    for n in range(1, 27):
        test_session.add(HospitalDetails(id=f"HOSP-{n}", hospital_name=f"Hospital {n:02}", hospital_address="1 Test Street",
                                         city="Chennai", state="TN", country="India", pincode=f"{600000+n}"))
    await test_session.commit()
    await insert_request(test_session)
    serve = browser_route(client, "/api/v1/hospitals", [])
    updates, creates, deletes = [], [], []

    async def handle(route):
        path = urlsplit(route.request.url).path
        if path.startswith("/api/v1/hospitals/"):
            if route.request.method == "PATCH": updates.append(route.request.post_data_json)
            if route.request.method == "POST": creates.append(route.request.post_data_json)
            if route.request.method == "DELETE": deletes.append(path)
        await serve(route)

    async with browser_page(handle) as page:
        await page.goto(f"{ORIGIN}/admin/hospitals/all")
        await expect(page.get_by_role("button", name="Modify", exact=True)).to_have_count(25)
        await page.get_by_role("button", name="Next page").click()
        await expect(page.get_by_role("cell", name="Hospital 26", exact=True)).to_be_visible()
        await page.get_by_role("button", name="Modify", exact=True).click()
        await expect(page.get_by_label("Hospital Name:")).to_have_value("Hospital 26")
        assert await page.get_by_label("Country:").get_attribute("readonly") is not None
        await page.get_by_label("Hospital Name:").fill(" Updated Hospital ")
        await page.get_by_label("City:").fill(" Madurai ")
        await page.get_by_label("Pincode:").fill("00123")
        await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
        await expect(page.get_by_role("status")).to_have_text("Details updated successfully.")
        await expect(page.get_by_label("Hospital Name:")).to_have_value("Updated Hospital")
        assert len(updates) == 1 and set(updates[0]) == {"hospital_name", "city", "pincode"}
        await page.get_by_role("link", name="Back", exact=True).click()
        await page.get_by_label("Search hospitals").fill("Updated Hospital")
        await page.get_by_role("button", name="Search", exact=True).click()
        await expect(page.get_by_role("cell", name="Madurai", exact=True)).to_be_visible()
        await page.get_by_role("button", name="Delete", exact=True).click()
        await page.get_by_role("button", name="Cancel deletion").click()
        assert deletes == []
        await page.get_by_role("button", name="Delete", exact=True).click()
        await page.get_by_role("button", name="Confirm?", exact=False).evaluate("button => { button.click(); button.click(); }")
        await expect(page.get_by_text("No hospitals found.", exact=True)).to_be_visible()
        assert len(deletes) == 1
        await page.get_by_role("button", name="+ Add New Hospital").click()
        for field, value in {"hospital_name": "Fresh Hospital", "hospital_address": "2 New Street", "city": "Chennai",
                             "state": "TN", "country": "India", "pincode": "600099"}.items():
            await page.locator(f'[name="{field}"]').fill(value)
        await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
        await expect(page).to_have_url(f"{ORIGIN}/admin/hospitals/all")
        await expect(page.get_by_role("cell", name="Fresh Hospital", exact=True)).to_be_visible()
        assert len(creates) == 1
        await page.get_by_label("Search hospitals").fill("Hospital 01")
        await page.get_by_role("button", name="Search", exact=True).click()
        await page.get_by_role("button", name="Delete", exact=True).click()
        await page.get_by_role("button", name="Confirm?", exact=False).click()
        await expect(page.get_by_role("alert")).to_contain_text("referenced by blood requests")
        await expect(page.get_by_role("cell", name="Hospital 01", exact=True)).to_be_visible()


async def test_super_admin_roles_guards_invitation_and_independent_redemption(client, test_session, monkeypatch):
    await sign_in(client, test_session, AdminRole.SUPER_ADMIN)
    await insert_admin(test_session, 2)
    send = AsyncMock(return_value=True)
    monkeypatch.setattr(EmailService, "send_otp_email", send)
    serve = browser_route(client, "/api/v1/admins", [])
    registrations = []

    async def handle(route):
        if urlsplit(route.request.url).path.endswith("/admins/register"):
            registrations.append(route.request.post_data_json)
        await serve(route)

    async with browser_page(handle) as page:
        page.on("dialog", lambda dialog: dialog.accept())
        await page.goto(f"{ORIGIN}/admin/accounts")
        own = page.get_by_role("row").filter(has=page.get_by_role("cell", name="admin1@example.com", exact=True))
        await own.get_by_role("button", name="Change role").click()
        await expect(page.get_by_role("alert")).to_contain_text("last active super admin")
        other = page.get_by_role("row").filter(has=page.get_by_role("cell", name="admin2@example.com", exact=True))
        await other.get_by_role("button", name="Change role").click()
        await expect(other.get_by_role("cell", name="super_admin", exact=True)).to_be_visible()
        await other.get_by_role("button", name="Change role").click()
        await expect(other.get_by_role("cell", name="admin", exact=True)).to_be_visible()
        await other.get_by_role("button", name="Deactivate", exact=True).click()
        await expect(other.get_by_role("cell", name="Inactive", exact=True)).to_be_visible()
        await other.get_by_role("button", name="Activate", exact=True).click()
        await expect(other.get_by_role("cell", name="Active", exact=True)).to_be_visible()
        await page.get_by_label("Invitation email").fill("invited@example.com")
        await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
        await expect(page.get_by_role("status")).to_be_visible()
        send.assert_awaited_once()
        code = send.call_args.kwargs["otp"]
        client.cookies.clear()
        await page.goto(f"{ORIGIN}/admin/signup")
        await page.get_by_label("6-Digit Invite OTP").fill(code)
        for field, value in {"email": "invited@example.com", "username": "Invited Admin", "password": "NewPassword123",
                             "confirm_password": "NewPassword123", "vec_registration_number": "VEC-INVITED",
                             "date_of_birth": "1990-01-01", "mobile_number": "9000000000", "department": "Testing"}.items():
            await page.locator(f'#{field}').fill(value)
        await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
        await expect(page).to_have_url(f"{ORIGIN}/admin/login")
        await expect(page.get_by_role("status")).to_contain_text("Account created")
        assert len(registrations) == 1
        account = await test_session.scalar(select(AdminDetails).where(AdminDetails.email == "invited@example.com"))
        assert account.role == AdminRole.ADMIN


async def test_ordinary_admin_controls_and_server_permissions_remain_restricted(client, test_session):
    await sign_in(client, test_session)
    await insert_admin(test_session, 2, role=AdminRole.SUPER_ADMIN)
    login = await client.post("/api/v1/auth/admin/login", json={"email": "admin1@example.com", "password": "Secret123"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    async with browser_page(browser_route(client, "/api/v1/admins", [])) as page:
        await page.goto(f"{ORIGIN}/admin/accounts")
        await expect(page.get_by_text("Only super administrators", exact=False)).to_be_visible()
        assert await page.get_by_role("button", name="Change role").count() == 0
        assert await page.get_by_role("button", name="Send invitation").count() == 0
        assert (await client.post("/api/v1/admins/invite", headers=headers, json={"email": "target@example.com"})).status_code == 403
        assert (await client.put("/api/v1/admins/ADM-1", headers=headers, json={"role": "super_admin"})).status_code == 403
        assert (await client.patch("/api/v1/admins/ADM-2/deactivate", headers=headers)).status_code == 403


async def test_dashboard_retry_and_live_analytics_are_accurate(client, test_session):
    await sign_in(client, test_session)
    await insert_donor(test_session, 1, active=False)
    await insert_donor(test_session, 2, active=False)
    for n, status in enumerate(("Pending", "Approved", "Closed"), 1):
        await insert_request(test_session, n, status=status)
    serve = browser_route(client, "/api/v1/analytics", [])
    first = True

    async def handle(route):
        nonlocal first
        if urlsplit(route.request.url).path.endswith("/analytics/dashboard") and first:
            first = False
            await route.fulfill(status=503, headers=CORS, content_type="application/json", body='{"detail":"Metrics temporarily unavailable"}')
        else:
            await serve(route)

    async with browser_page(handle) as page:
        await page.goto(f"{ORIGIN}/admin/dashboard")
        await expect(page.get_by_role("alert")).to_contain_text("Metrics temporarily unavailable")
        await page.get_by_role("button", name="Try again").click()
        await expect(page.get_by_role("heading", name="Welcome, Admin 1")).to_be_visible()
        await expect(page.locator(".stat-card").filter(has_text="Total Active Donors").locator(".stat-value")).to_have_text("0")
        assert await page.get_by_role("link", name="Review erasure requests").count() == 0
        await page.goto(f"{ORIGIN}/admin/analytics")
        await expect(page.locator(".stat").filter(has_text="Registered Donors").locator("p")).to_have_text("2")
        await expect(page.locator(".stat").filter(has_text="Blood Requests").locator("p")).to_have_text("3")
        assert await page.locator(".analytics-charts img").count() == 0
        await expect(page.get_by_role("heading", name="Monthly Blood Requests (Last 12 Months)")).to_be_visible()


async def test_certificate_generation_download_and_durable_removal_management(client, test_session, monkeypatch, tmp_path):
    await sign_in(client, test_session)
    await insert_donor(test_session)
    await insert_donor(test_session, 2)
    service = CertificateService(template_dir=str(tmp_path / "templates"), output_dir=str(tmp_path / "certificates"))
    app.dependency_overrides[get_certificate_service] = lambda: service
    send = AsyncMock(return_value=False)
    monkeypatch.setattr(EmailService, "send_certificate", send)
    serve = browser_route(client, "/api/v1/certificates", [])
    generates, deletes, queues, reads = [], [], [], []

    async def handle(route):
        path = urlsplit(route.request.url).path
        if path.endswith("/certificates/generate"):
            generates.append(route.request.post_data_json)
            if len(generates) == 1:
                await route.fulfill(status=503, headers=CORS, content_type="application/json", body='{"message":"Certificate service temporarily unavailable"}')
                return
        if "/certificates/" in path and route.request.method == "DELETE": deletes.append(path)
        if path.endswith("/certificates/send-email") and route.request.method == "POST": queues.append(route.request.url)
        if "/certificates/download/" in path and route.request.method == "GET":
            reads.append(path)
            if len(reads) == 1:
                await route.fulfill(status=200, headers=CORS, content_type="text/html", body="Unexpected proxy page")
                return
        await serve(route)

    async with browser_page(handle) as page:
        await page.goto(f"{ORIGIN}/admin/generate-certificate")
        await page.get_by_label("Donor ID", exact=True).fill("DON-1")
        await page.get_by_label("Donation Date", exact=True).fill("2026-01-01")
        await page.get_by_label("Queue certificate email").uncheck()
        await page.get_by_role("button", name="Generate Certificate", exact=True).click()
        await expect(page.get_by_role("alert")).to_have_text("Certificate service temporarily unavailable")
        await expect(page.get_by_label("Donor ID", exact=True)).to_have_value("DON-1")
        await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
        await expect(page.get_by_role("status")).to_contain_text("Certificate generated")
        assert len(generates) == 2 and generates[-1]["send_email"] is False
        send.assert_not_awaited()
        await page.get_by_role("button", name="View certificate", exact=True).click()
        preview = page.get_by_role("region", name="Certificate preview")
        await expect(preview.get_by_role("alert")).to_contain_text("The server did not return a valid certificate file.")
        await expect(preview.get_by_text("Unexpected proxy page")).to_have_count(0)
        await preview.get_by_role("button", name="Try again").click()
        picture = page.get_by_role("img", name="Generated blood donation certificate")
        await expect(picture).to_be_visible()
        assert await picture.evaluate("img => img.decode().then(() => img.naturalWidth)") > 0
        async with page.expect_download() as event:
            await page.get_by_role("button", name="Download certificate", exact=True).click()
        download = await event.value
        assert await download.failure() is None
        filename = download.suggested_filename
        assert (await download.path()).read_bytes() == (service.output_dir / filename).read_bytes()
        await page.get_by_role("button", name="Manage certificates", exact=True).click()
        await expect(page.get_by_role("cell", name=filename, exact=True)).to_be_visible()
        await page.get_by_role("button", name="Queue email", exact=True).click()
        email_form = page.get_by_role("form", name="Queue certificate email")
        await email_form.get_by_label("Donor ID", exact=True).fill("DON-2")
        page.once("dialog", lambda dialog: dialog.accept())
        await email_form.get_by_role("button", name="Queue certificate email").click()
        await expect(page.get_by_role("alert")).to_contain_text("Certificate not found for this donor")
        send.assert_not_awaited()
        await email_form.get_by_label("Donor ID", exact=True).fill("DON-1")
        page.once("dialog", lambda dialog: dialog.accept())
        await email_form.evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
        await expect(page.get_by_role("status")).to_have_text("Certificate email queued. Inbox delivery is unconfirmed.")
        assert len(queues) == 2
        send.assert_awaited_once()
        assert send.await_args.args[:2] == ("Donor1 Test", "donor1@example.com")
        assert (service.output_dir / filename).exists()
        page.once("dialog", lambda dialog: dialog.dismiss())
        await page.get_by_role("button", name="Remove certificate", exact=True).click()
        assert deletes == []
        page.on("dialog", lambda dialog: dialog.accept())
        await page.get_by_role("button", name="Remove certificate", exact=True).evaluate("button => { button.click(); button.click(); }")
        await expect(page.get_by_text("No certificates available.", exact=True)).to_be_visible()
        assert len(deletes) == 1
        assert not (service.output_dir / filename).exists()
