"""Loading, retry and stale-response regressions using disposable browser fixtures."""
import asyncio
from urllib.parse import parse_qs, urlsplit

from playwright.async_api import expect

from app.models.hospital import HospitalDetails
from tests.browser_donor_reset import ORIGIN, browser_route
from tests.browser_phase4_admin import CORS, browser_page, sign_in
from tests.helpers import insert_donor, insert_request


async def donor_login(client, n=1):
    result = await client.post("/api/v1/auth/donor/login", json={"email": f"donor{n}@example.com", "password": "Secret123"})
    assert result.status_code == 200
    return {"Authorization": f"Bearer {result.json()['access_token']}"}


async def test_dismissed_hospital_lookup_cannot_reopen_on_a_late_response(client, test_session):
    await insert_donor(test_session)
    await insert_request(test_session)
    await donor_login(client)
    serve = browser_route(client, "/not-tracked", [])
    requested, release, finished = asyncio.Event(), asyncio.Event(), asyncio.Event()
    lookups = []

    async def handle(route):
        url = urlsplit(route.request.url)
        if url.path == "/api/v1/hospitals/autofill":
            name = parse_qs(url.query)["q"][0]
            lookups.append(name)
            if name == "Example" and len(lookups) == 1:
                requested.set()
                await release.wait()
                try:
                    await serve(route)
                finally:
                    finished.set()
                return
        await serve(route)

    async with browser_page(handle) as page:
        try:
            await page.goto(f"{ORIGIN}/donor/generate-request")
            hospital = page.get_by_label("Hospital Name", exact=True)
            await hospital.fill("Example")
            await asyncio.wait_for(requested.wait(), timeout=10)
            await expect(page.get_by_text("Searching hospitals...", exact=True)).to_be_visible()
            await page.locator("h1.page-title").click()
            release.set()
            await asyncio.wait_for(finished.wait(), timeout=10)
            await expect(page.get_by_text("Searching hospitals...", exact=True)).not_to_be_visible()
            await expect(page.get_by_role("button", name="Example General Hospital")).to_have_count(0)
            await expect(page.get_by_text("No matching hospitals", exact=False)).to_have_count(0)

            await hospital.focus()
            result = page.get_by_role("button", name="Example General Hospital")
            await expect(result).to_be_visible()
            await hospital.press("Escape")
            await expect(result).to_have_count(0)
            await page.locator("h1.page-title").click()
            await hospital.focus()
            await expect(result).to_be_visible()
            assert lookups == ["Example", "Example"]
        finally:
            release.set()


async def test_hospital_record_change_hides_prior_record_while_new_read_is_pending(client, test_session):
    await sign_in(client, test_session)
    await insert_request(test_session)
    test_session.add(HospitalDetails(id="HOSP-2", hospital_name="Second Example Hospital", hospital_address="2 Road",
                                     city="Chennai", state="TN", country="India", pincode="600002"))
    await test_session.commit()
    serve = browser_route(client, "/not-tracked", [])
    requested, release = asyncio.Event(), asyncio.Event()

    async def handle(route):
        if urlsplit(route.request.url).path == "/api/v1/hospitals/HOSP-2":
            requested.set()
            await release.wait()
        await serve(route)

    async with browser_page(handle) as page:
        try:
            await page.goto(f"{ORIGIN}/admin/hospitals/manage?id=HOSP-1")
            name = page.get_by_label("Hospital Name:", exact=True)
            await expect(name).to_have_value("Example General Hospital")
            await page.evaluate("""() => {
              history.pushState(null, '', '/admin/hospitals/manage?id=HOSP-2');
              dispatchEvent(new PopStateEvent('popstate'));
            }""")
            await asyncio.wait_for(requested.wait(), timeout=10)
            await expect(name).not_to_be_visible()
            await expect(page.get_by_text("Loading...", exact=True)).to_be_visible()
            release.set()
            await expect(name).to_have_value("Second Example Hospital")
        finally:
            release.set()


async def test_donor_query_history_retry_ownership_and_refresh_after_submission(client, test_session):
    await insert_donor(test_session, 1)
    await insert_donor(test_session, 2)
    other = await donor_login(client, 2)
    own = await donor_login(client)
    for headers, text in (
        (other, "A different donorâ€™s private question"),
        (own, "My earlier question about eligibility"),
    ):
        response = await client.post("/api/v1/queries/", headers=headers, json={
            "user_name": "Synthetic Donor", "user_email": "shared@example.com", "user_query": text,
        })
        assert response.status_code == 201
    serve = browser_route(client, "/not-tracked", [])
    counts = {"reads": 0, "writes": 0}

    async def handle(route):
        path = urlsplit(route.request.url).path
        if path.endswith("/queries/my-queries"):
            counts["reads"] += 1
            if counts["reads"] == 1:
                await route.fulfill(status=503, headers=CORS, content_type="application/json",
                                    body='{"detail":"Query history temporarily unavailable"}')
                return
        if path == "/api/v1/queries/" and route.request.method == "POST":
            counts["writes"] += 1
        await serve(route)

    async with browser_page(handle) as page:
        await page.goto(f"{ORIGIN}/donor/query")
        history = page.get_by_role("region", name="Your Query History", exact=True)
        await expect(history.get_by_role("alert")).to_contain_text("Query history temporarily unavailable")
        await history.get_by_role("button", name="Try again").click()
        await expect(history.get_by_text("My earlier question about eligibility", exact=True)).to_be_visible()
        await expect(
            history.get_by_text("A different donorâ€™s private question", exact=True)
        ).to_have_count(0)
        await page.get_by_label("Your Name", exact=True).fill("Synthetic Donor")
        await page.get_by_label("Your Email", exact=True).fill("shared@example.com")
        await page.get_by_label("Your Query", exact=True).fill("Please tell me about the next event")
        await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
        await expect(history.get_by_text("Please tell me about the next event", exact=True)).to_be_visible()
        assert counts == {"reads": 3, "writes": 1}


async def test_direct_confirmation_pages_do_not_claim_an_action_succeeded(client, test_session):
    await sign_in(client, test_session)
    async with browser_page(browser_route(client, "/not-tracked", [])) as page:
        await page.set_viewport_size({"width": 320, "height": 800})
        await page.goto(f"{ORIGIN}/donor/registration-confirmation")
        await expect(page.get_by_role("heading", name="Donor registration", exact=True)).to_be_visible()
        await expect(page.get_by_role("heading", name="Registration Successful!")).to_have_count(0)
        register = page.get_by_role("link", name="Start donor registration", exact=True)
        assert (await register.bounding_box())["height"] >= 44
        for route, destination in (
            ("approval-confirmation", "/admin/requests/new"),
            ("ongoing/confirmation", "/admin/requests/ongoing"),
            ("expired/confirmation", "/admin/requests/expired"),
        ):
            await page.goto(f"{ORIGIN}/admin/requests/{route}")
            await expect(page.get_by_role("main").get_by_role("link")).to_have_attribute("href", destination)
            await expect(page.get_by_text("successfully", exact=False)).to_have_count(0)
        await insert_donor(test_session)
        await donor_login(client)
        await page.goto(f"{ORIGIN}/donor/update-confirmation")
        await expect(page.get_by_role("main").get_by_role("link")).to_have_attribute("href", "/donor/dashboard")
        await expect(page.get_by_text("Priya", exact=False)).to_have_count(0)
        await expect(page.get_by_role("heading", name="Success!")).to_have_count(0)


async def test_admin_identical_search_does_not_refetch_a_resolved_collection(client, test_session):
    await sign_in(client, test_session)
    await insert_request(test_session)
    gets = []
    async with browser_page(browser_route(client, "/api/v1/hospitals/", gets)) as page:
        await page.goto(f"{ORIGIN}/admin/hospitals/all")
        await expect(page.get_by_role("cell", name="Example General Hospital")).to_be_visible()
        assert len(gets) == 1
        await page.get_by_role("button", name="Search", exact=True).click()
        await page.wait_for_load_state("networkidle")
        assert len(gets) == 1
        await page.get_by_role("textbox", name="Search hospitals").fill("No real hospital")
        await page.get_by_role("button", name="Search", exact=True).click()
        await expect(page.get_by_text("No hospitals found.")).to_be_visible()
        assert len(gets) == 2


async def test_blood_bank_loading_safe_retry_and_real_results(client, test_session):
    await insert_request(test_session)
    serve = browser_route(client, "/not-tracked", [])
    release = asyncio.Event()
    calls = []

    async def handle(route):
        path = urlsplit(route.request.url).path
        if path.endswith("/hospitals/blood-banks") and route.request.method == "GET":
            calls.append(path)
            if len(calls) == 1:
                await release.wait()
                await route.fulfill(status=503, headers=CORS, content_type="application/json",
                                    body='{"detail":"Blood bank list temporarily unavailable"}')
                return
        await serve(route)

    async with browser_page(handle) as page:
        try:
            await page.goto(f"{ORIGIN}/blood-banks")
            await expect(page.get_by_role("status")).to_have_text("Loading Blood Bank Details...")
            await expect(page.locator(".loading-skeleton")).to_have_attribute("aria-hidden", "true")
            await expect(page.get_by_text("No blood banks found.")).to_have_count(0)
            release.set()
            await expect(page.get_by_role("alert")).to_contain_text("Blood bank list temporarily unavailable")
            await page.get_by_role("button", name="Try again").click()
            await expect(page.get_by_role("cell", name="Example General Hospital")).to_be_visible()
            await expect(page.get_by_role("cell", name="600001")).to_be_visible()
            await page.get_by_role("textbox", name="Search blood banks").fill("Chennai")
            await expect(page.get_by_role("cell", name="Example General Hospital")).to_be_visible()
            assert len(calls) == 3
            await page.get_by_role("textbox", name="Search blood banks").fill("Different city")
            await expect(page.get_by_text("No blood banks found.")).to_be_visible()
        finally:
            release.set()
