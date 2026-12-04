"""Task 1 browser regressions; built assets, disposable database and synthetic providers."""
import asyncio
import os
from urllib.parse import urlsplit

from playwright.async_api import async_playwright, expect

from tests.browser_donor_reset import ORIGIN, browser_route
from tests.helpers import insert_admin, insert_donor


async def test_donor_login_redirect_duplicate_submission_and_logout_retry(client, test_session):
    await insert_donor(test_session)
    posts = []
    serve = browser_route(client, "/api/v1/auth/donor/login", posts)
    release = asyncio.Event()
    started = asyncio.Event()
    logout_failed = True
    logout_posts = []

    async def route_request(route):
        nonlocal logout_failed
        if route.request.url.startswith("https://www.google.com/recaptcha/api.js"):
            await route.fulfill(content_type="application/javascript", body="window.grecaptcha = { ready: cb => cb(), execute: () => Promise.resolve('synthetic-test-token') };")
            return
        path = urlsplit(route.request.url).path
        if path.endswith("/donor/login") and route.request.method == "POST":
            started.set()
            await release.wait()
        if path.endswith("/auth/logout"):
            logout_posts.append(path)
            if logout_failed:
                logout_failed = False
                await route.fulfill(status=503, content_type="application/json", body='{"detail":"Unavailable"}')
                return
        await serve(route)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            await page.route("**/*", route_request)
            await page.goto(f"{ORIGIN}/donor/query")
            await expect(page.get_by_role("heading", name="Donor Login")).to_be_visible()
            await page.get_by_label("Email:", exact=True).fill("donor1@example.com")
            await page.get_by_label("Password:", exact=True).fill("Incorrect123")
            await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
            await asyncio.wait_for(started.wait(), timeout=10)
            await expect(page.get_by_role("button", name="Logging in")).to_be_disabled()
            release.set()
            await expect(page.get_by_role("alert")).to_have_text("Invalid email or password")
            assert len(posts) == 1
            await expect(page.get_by_label("Email:", exact=True)).to_have_value("donor1@example.com")
            await page.get_by_label("Password:", exact=True).fill("Secret123")
            await page.get_by_role("button", name="Login", exact=True).click()
            await expect(page).to_have_url(f"{ORIGIN}/donor/query")
            # Client-side navigation preserves the memory-only access token.
            await page.evaluate("history.pushState(null, '', '/donor/dashboard'); dispatchEvent(new PopStateEvent('popstate'))")
            await expect(page.get_by_role("heading", name="Donor Dashboard")).to_be_visible()
            await page.get_by_role("button", name="Log out", exact=True).click()
            await expect(page.get_by_role("alert")).to_contain_text("server sign-out could not be confirmed")
            await page.goto(f"{ORIGIN}/donor/dashboard")
            await expect(page.get_by_role("heading", name="Donor Login")).to_be_visible()
            await page.get_by_role("button", name="Retry sign-out").click()
            await expect(page.get_by_role("status")).to_have_text("Signed out successfully.")
            assert len(logout_posts) == 2
            await page.goto(f"{ORIGIN}/donor/dashboard")
            await expect(page.get_by_role("heading", name="Donor Login")).to_be_visible()
            assert errors == []
        finally:
            await browser.close()


async def test_expired_donor_session_returns_to_login_with_feedback(client, test_session):
    await insert_donor(test_session)
    serve = browser_route(client, "/api/v1/auth/donor/login", [])

    async def route_request(route):
        url = route.request.url
        path = urlsplit(url).path
        if url.startswith("https://www.google.com/recaptcha/api.js"):
            await route.fulfill(content_type="application/javascript", body="window.grecaptcha = { ready: cb => cb(), execute: () => Promise.resolve('synthetic-test-token') };")
        elif path.endswith("/auth/refresh") or path == "/api/v1/donors/DON-1":
            await route.fulfill(status=401, content_type="application/json", body='{"detail":"Invalid or expired token"}')
        else:
            await serve(route)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page()
            await page.route("**/*", route_request)
            await page.goto(f"{ORIGIN}/donor/login")
            await page.get_by_label("Email:", exact=True).fill("donor1@example.com")
            await page.get_by_label("Password:", exact=True).fill("Secret123")
            await page.get_by_role("button", name="Login", exact=True).click()
            await expect(page).to_have_url(f"{ORIGIN}/donor/login?reason=session-expired")
            await expect(page.get_by_role("status")).to_have_text("Your session has expired. Please sign in again.")
        finally:
            await browser.close()


async def test_donor_code_request_network_failure_retains_input_and_blocks_duplicates(client):
    serve = browser_route(client, "/api/v1/auth/donor/password-reset", [])
    started = asyncio.Event()
    release = asyncio.Event()
    requests = []

    async def route_request(route):
        if urlsplit(route.request.url).path.endswith("/donor/password-reset/request"):
            requests.append(route.request.post_data_json)
            started.set()
            await release.wait()
            await route.abort("failed")
            return
        await serve(route)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page()
            await page.route("**/*", route_request)
            await page.goto(f"{ORIGIN}/donor/forgot-password")
            await page.get_by_label("Email Address").fill("donor1@example.com")
            await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
            await asyncio.wait_for(started.wait(), timeout=10)
            await expect(page.get_by_role("button", name="Sending OTP")).to_be_disabled()
            release.set()
            await expect(page.get_by_role("alert")).to_have_text("Could not request a code. Check your connection and try again.")
            await expect(page.get_by_label("Email Address")).to_have_value("donor1@example.com")
            assert len(requests) == 1
            await expect(page.get_by_role("button", name="Send OTP")).to_be_enabled()
        finally:
            await browser.close()


async def test_shared_logout_failure_is_handled_by_admin_consumer(client, test_session):
    await insert_admin(test_session)
    serve = browser_route(client, "/api/v1/auth/admin/login", [])
    logout_calls = []
    refresh_calls = []
    started, release = asyncio.Event(), asyncio.Event()

    async def route_request(route):
        path = urlsplit(route.request.url).path
        if path.endswith("/auth/refresh") and route.request.method == "POST":
            refresh_calls.append(path)
        if route.request.url.startswith("https://www.google.com/recaptcha/api.js"):
            await route.fulfill(content_type="application/javascript", body="window.grecaptcha = { ready: cb => cb(), execute: () => Promise.resolve('synthetic-test-token') };")
        elif path.endswith("/auth/logout") and route.request.method == "POST":
            logout_calls.append(path)
            if len(logout_calls) == 1:
                started.set()
                await release.wait()
                await route.fulfill(status=503, content_type="application/json", body='{"detail":"Unavailable"}')
            else:
                await serve(route)
        else:
            await serve(route)

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            await page.route("**/*", route_request)
            await page.goto(f"{ORIGIN}/admin/login")
            await page.locator('input[name="email"]').fill("admin1@example.com")
            await page.locator('input[name="password"]').fill("Secret123")
            await page.get_by_role("button", name="Login", exact=True).click()
            await expect(page).to_have_url(f"{ORIGIN}/admin/dashboard")
            await page.get_by_role("button", name="Logout").evaluate("button => { button.click(); button.click(); }")
            await asyncio.wait_for(started.wait(), timeout=10)
            await expect(page.get_by_role("button", name="Signing out...", exact=True)).to_be_disabled()
            release.set()
            await expect(page.get_by_role("alert")).to_have_text("Local sign-in details were cleared, but server sign-out could not be confirmed.")
            assert len(refresh_calls) == 1
            await page.get_by_role("button", name="Retry sign-out", exact=True).click()
            await expect(page.get_by_role("status")).to_have_text("Signed out successfully.")
            assert len(logout_calls) == 2
            assert errors == []
        finally:
            release.set()
            await browser.close()
