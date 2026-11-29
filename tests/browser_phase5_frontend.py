"""Frontend component regressions against the built app with synthetic data."""

import asyncio
from urllib.parse import urlsplit

import pytest
from playwright.async_api import expect

from tests.browser_donor_reset import ORIGIN, browser_route
from tests.browser_phase4_admin import browser_page, sign_in
from tests.helpers import insert_admin, insert_donor, insert_request


@pytest.mark.parametrize("donor_session", [False, True], ids=["guest", "wrong-role"])
async def test_admin_login_returns_to_the_exact_protected_record(client, test_session, donor_session):
    await insert_admin(test_session)
    await insert_request(test_session)
    if donor_session:
        donor = await insert_donor(test_session)
        result = await client.post("/api/v1/auth/donor/login", json={
            "email": donor.email, "password": "Secret123",
        })
        assert result.status_code == 200

    reads = []
    serve = browser_route(client, "/api/v1/hospitals/HOSP-1", reads)
    restore_started, release_restore = asyncio.Event(), asyncio.Event()

    async def handle(route):
        if urlsplit(route.request.url).path == "/api/v1/auth/refresh":
            restore_started.set()
            await release_restore.wait()
        await serve(route)

    destination = f"{ORIGIN}/admin/hospitals/manage?id=HOSP-1#main-content"
    async with browser_page(handle) as page:
        try:
            await page.goto(destination)
            await asyncio.wait_for(restore_started.wait(), timeout=10)
            await expect(page.get_by_role("status")).to_have_text("Checking your session...")
            await expect(page.get_by_label("Hospital Name:", exact=True)).to_have_count(0)
            assert reads == []
            release_restore.set()
            await expect(page.get_by_role("heading", name="Admin Login", exact=True)).to_be_visible()
            assert await page.evaluate("sessionStorage.getItem('lc_user_type')") == (
                "donor" if donor_session else None
            )
            assert reads == []

            await page.get_by_label("Email:", exact=True).fill("admin1@example.com")
            await page.get_by_label("Password:", exact=True).fill("Secret123")
            await page.get_by_role("button", name="Login", exact=True).click()
            await expect(page).to_have_url(destination)
            await expect(page.get_by_label("Hospital Name:", exact=True)).to_have_value("Example General Hospital")
            assert reads == ["/api/v1/hospitals/HOSP-1"]
        finally:
            release_restore.set()


async def test_abandoned_admin_search_cannot_replace_empty_results(client, test_session):
    await sign_in(client, test_session)
    await insert_request(test_session)
    async with browser_page(browser_route(client, "/not-tracked", [])) as page:
        # Simulate a fetch adapter that resolves even after its request was aborted.
        await page.add_init_script("""(() => {
          const fetchReal = window.fetch.bind(window);
          window.fetch = (input, options) => {
            const url = new URL(input, window.location.href);
            if (url.pathname !== "/api/v1/hospitals/" || url.searchParams.get("search") !== "Delayed") {
              return fetchReal(input, options);
            }
            window.delayedSearchSignal = options.signal;
            return new Promise(resolve => {
              window.completeDelayedSearch = () => resolve(Response.json({
                items: [{id: "HOSP-stale", hospital_name: "Abandoned hospital"}], total: 26
              }));
            });
          };
        })()""")
        await page.goto(f"{ORIGIN}/admin/hospitals/all")
        await expect(page.get_by_role("cell", name="Example General Hospital")).to_be_visible()
        search = page.get_by_role("textbox", name="Search hospitals")
        await search.fill("Delayed")
        await page.get_by_role("button", name="Search", exact=True).click()
        await page.wait_for_function("typeof window.completeDelayedSearch === 'function'", timeout=10_000)
        await expect(page.get_by_role("status").filter(has_text="Loading")).to_be_visible()
        await expect(page.get_by_role("button", name="Next page")).to_be_disabled()
        await expect(page.get_by_role("cell", name="Example General Hospital")).to_have_count(0)

        await search.fill("No matching record")
        await page.get_by_role("button", name="Search", exact=True).click()
        await expect(page.get_by_text("No hospitals found.")).to_be_visible()
        assert await page.evaluate("window.delayedSearchSignal.aborted")
        await page.evaluate("""async () => {
          window.completeDelayedSearch();
          await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        }""")
        await expect(page.get_by_text("No hospitals found.")).to_be_visible()
        await expect(page.get_by_text("Abandoned hospital")).to_have_count(0)
        await expect(page.get_by_role("button", name="Next page")).to_be_disabled()
