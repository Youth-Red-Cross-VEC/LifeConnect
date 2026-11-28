"""Form validation and recovery through the built UI and disposable API fixtures."""
import json
from urllib.parse import urlsplit

from playwright.async_api import expect

from tests.browser_donor_reset import ORIGIN, browser_route
from tests.browser_phase4_account import signed_in
from tests.browser_phase4_admin import CORS, browser_page, sign_in
from tests.helpers import insert_donor


async def test_query_validation_timeout_and_explicit_retry(client, test_session):
    await signed_in(client, test_session)
    path = "/api/v1/queries/"
    sends = []
    serve = browser_route(client, path, [])
    reference = "d0ac743aaed64bbba9f783e9ae870301"

    async def handle(route):
        if urlsplit(route.request.url).path == path and route.request.method == "POST":
            sends.append(route.request.post_data_json)
            if len(sends) == 1:
                # Hold the response until the browser aborts this request. No write reaches the API.
                return
            if len(sends) == 2:
                await route.fulfill(status=500, headers=CORS, content_type="application/json", body=json.dumps({
                    "id": "invalid-success", "detail": "private database marker", "error_id": reference,
                }))
                return
        await serve(route)

    async with browser_page(handle) as page:
        await page.add_init_script("""(() => {
          const real = window.setTimeout.bind(window);
          window.setTimeout = (fn, delay, ...args) => real(fn, delay === 30000 ? 1500 : delay, ...args);
        })();""")
        await page.goto(f"{ORIGIN}/donor/query")
        await page.get_by_label("Your Name", exact=True).fill("Test Donor")
        await page.get_by_label("Your Email", exact=True).fill("donor1@example.com")
        query = page.get_by_label("Your Query", exact=True)
        await query.fill("short")
        submit = page.get_by_role("button", name="Submit Query")
        await submit.click()
        await expect(page.get_by_role("alert")).to_have_text("Your query: Enter at least 10 characters.")
        assert sends == []
        message = "Where is the next donation camp?"
        await query.fill(message)
        await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
        await expect(page.get_by_role("alert")).to_contain_text("The request timed out.")
        await expect(query).to_have_value(message)
        assert len(sends) == 1
        await submit.click()
        await expect(page.get_by_role("alert")).to_have_text(f"Internal server error (Reference: {reference})")
        await expect(query).to_have_value(message)
        assert await page.locator("form").get_by_role("status").count() == 0
        await submit.click()
        await expect(page.locator("form").get_by_role("status")).to_contain_text("submitted successfully")
        await expect(page.get_by_role("region", name="Your Query History", exact=True).get_by_text(message, exact=True)).to_be_visible()
        await expect(query).to_have_value("")
        assert len(sends) == 3


async def test_admin_reset_request_cannot_advance_on_an_error_message(client):
    path = "/api/v1/auth/admin/password-reset/request"
    sends = []
    serve = browser_route(client, path, [])

    async def handle(route):
        if urlsplit(route.request.url).path == path and route.request.method == "POST":
            sends.append(route.request.post_data_json)
            await route.fulfill(status=503, headers=CORS, content_type="application/json",
                                body='{"message":"Unable to request a code at the moment."}')
            return
        await serve(route)

    async with browser_page(handle) as page:
        await page.goto(f"{ORIGIN}/admin/forgot-password")
        email = page.get_by_label("Email Address")
        await email.fill("admin@example.com")
        await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
        await expect(page.get_by_role("alert")).to_have_text("Unable to request a code at the moment.")
        await expect(email).to_have_value("admin@example.com")
        await expect(page).to_have_url(f"{ORIGIN}/admin/forgot-password")
        assert sends == [{"email": "admin@example.com"}]


async def test_public_donor_search_guides_visitors_and_keeps_admin_search(client, test_session):
    searches = []
    async with browser_page(browser_route(client, "/api/v1/donors/", searches)) as page:
        await page.goto(f"{ORIGIN}/find-donors")
        await expect(page.get_by_text("Donor search is available to administrators.", exact=False)).to_be_visible()
        await expect(page.get_by_role("link", name="Generate Blood Request")).to_have_attribute("href", "/donor/generate-request")
        await expect(page.get_by_role("combobox", name="Blood Type:")).to_have_count(0)
        assert searches == []

        await sign_in(client, test_session)
        await insert_donor(test_session)
        await page.reload()
        await page.get_by_role("combobox", name="Blood Type:").select_option("O+")
        await page.get_by_label("Donor name (optional):").fill("Donor1")
        await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
        await expect(page.get_by_role("cell", name="Donor1 Test")).to_be_visible()
        assert searches == ["/api/v1/donors/"]
