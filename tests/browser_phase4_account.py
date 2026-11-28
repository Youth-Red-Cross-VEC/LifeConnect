"""Task 2 browser journeys against real handlers and disposable donor accounts."""
import asyncio
import os
from urllib.parse import urlsplit

from playwright.async_api import async_playwright, expect

from tests.browser_donor_reset import ORIGIN, browser_route
from tests.helpers import insert_donor

CORS = {"access-control-allow-origin": ORIGIN, "access-control-allow-credentials": "true"}


async def signed_in(client, test_session):
    await insert_donor(test_session)
    result = await client.post("/api/v1/auth/donor/login", json={"email": "donor1@example.com", "password": "Secret123"})
    assert result.status_code == 200


async def test_profile_retry_save_validation_normalization_and_availability(client, test_session):
    await signed_in(client, test_session)
    serve = browser_route(client, "/api/v1/donors", [])
    patches = []
    first_load = True

    async def handle(route):
        nonlocal first_load
        path = urlsplit(route.request.url).path
        if path == "/api/v1/donors/DON-1":
            if route.request.method == "GET" and first_load:
                first_load = False
                await route.fulfill(status=503, headers=CORS, content_type="application/json", body='{"detail":"Service temporarily unavailable"}')
                return
            if route.request.method == "PATCH":
                patches.append(route.request.post_data_json)
                if len(patches) == 1:
                    await route.fulfill(status=422, headers=CORS, content_type="application/json", body='{"detail":[{"loc":["body","contact_number"],"msg":"Check your contact number","type":"value_error"}]}')
                    return
                if len(patches) == 2:
                    await route.abort("failed")
                    return
        await serve(route)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            await page.route("**/*", handle)
            await page.goto(f"{ORIGIN}/donor/dashboard")
            await expect(page.get_by_role("alert")).to_contain_text("Service temporarily unavailable")
            await expect(page.get_by_role("button", name="Update Details")).not_to_be_visible()
            await page.get_by_role("button", name="Retry profile").click()
            await expect(page.get_by_label("Display Name:")).to_have_value("Donor1 Test")
            for field in ("blood_group", "first_name", "last_name", "age", "date_of_birth", "secondary_contact_number", "country"):
                assert await page.locator(f"#{field}").get_attribute("readonly") is not None
            await expect(page.locator("#number_of_times_donated")).to_have_value("0")
            await page.get_by_label("Display Name:").fill("  New Name  ")
            await page.get_by_label("Contact Number:", exact=True).fill("+91 (900) 000-1234")
            await page.get_by_label("Pincode:").fill("00123")
            await page.get_by_label("Available for donation notifications").uncheck()
            await page.get_by_role("button", name="Update Details").click()
            await expect(page.get_by_role("alert")).to_have_text("Contact number: Check your contact number")
            await expect(page.get_by_label("Display Name:")).to_have_value("  New Name  ")
            await page.get_by_role("button", name="Update Details").click()
            await expect(page.get_by_role("alert")).to_have_text("Could not confirm your changes. Check your connection before retrying.")
            await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
            await expect(page.get_by_role("status")).to_have_text("Details updated successfully!")
            assert len(patches) == 3
            assert set(patches[-1]) == {"name", "is_available", "contact_number", "pincode"}
            assert patches[-1]["is_available"] is False
            await expect(page.get_by_label("Display Name:")).to_have_value("New Name")
            await expect(page.get_by_label("Contact Number:", exact=True)).to_have_value("+919000001234")
            await expect(page.get_by_label("Pincode:")).to_have_value("00123")
            await page.reload()
            await expect(page.get_by_label("Display Name:")).to_have_value("New Name")
            await expect(page.get_by_label("Available for donation notifications")).not_to_be_checked()
            assert errors == []
        finally:
            await browser.close()


async def test_erasure_confirmation_retry_and_duplicate_submission(client, test_session):
    await signed_in(client, test_session)
    serve = browser_route(client, "/api/v1/privacy", [])
    posts = []
    first_load = True
    started = asyncio.Event()
    release = asyncio.Event()

    async def handle(route):
        nonlocal first_load
        path = urlsplit(route.request.url).path
        if path.endswith("/erasure-requests/mine") and first_load:
            first_load = False
            await route.abort("failed")
            return
        if path.endswith("/erasure-requests") and route.request.method == "POST":
            posts.append(route.request.post_data_json)
            if len(posts) == 2:
                started.set()
                await release.wait()
        await serve(route)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            await page.route("**/*", handle)
            await page.goto(f"{ORIGIN}/donor/privacy")
            await expect(page.get_by_role("alert")).to_have_text("Unable to load your request.")
            await page.get_by_role("button", name="Retry request status").click()
            await page.get_by_label("Current password").fill("Wrong123")
            page.once("dialog", lambda dialog: dialog.dismiss())
            await page.get_by_role("button", name="Request erasure", exact=True).click()
            assert posts == []
            page.on("dialog", lambda dialog: dialog.accept())
            await page.get_by_role("button", name="Request erasure", exact=True).click()
            await expect(page.get_by_role("alert")).to_have_text("Unable to verify your current password")
            await expect(page.get_by_label("Current password")).to_have_value("")
            await page.get_by_label("Current password").fill("Secret123")
            await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
            await asyncio.wait_for(started.wait(), timeout=10)
            await expect(page.get_by_role("button", name="Submitting")).to_be_disabled()
            release.set()
            await expect(page.get_by_text("Awaiting review.", exact=False)).to_be_visible()
            await expect(page.get_by_role("status")).to_have_text("Request submitted for review.")
            assert len(posts) == 2
            await page.reload()
            await expect(page.get_by_text("Awaiting review.", exact=False)).to_be_visible()
            await expect(page.get_by_role("button", name="Request erasure", exact=True)).not_to_be_visible()
            assert errors == []
        finally:
            release.set()
            await browser.close()
