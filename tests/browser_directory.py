"""Directory search fetches matching records from the complete server directory."""

from playwright.async_api import expect

from app.models.hospital import HospitalDetails
from tests.browser_donor_reset import ORIGIN, browser_route
from tests.browser_phase4_admin import browser_page


async def test_directory_search_and_sort_use_server_results(client, test_session):
    for index in range(205):
        test_session.add(
            HospitalDetails(
                id=f"HOSP-{index}",
                hospital_name=f"Fixture {index:03}",
                hospital_address="1 Synthetic Road",
                pincode=f"{600000 + index}",
                city="Example",
                state="Example",
                country="India",
            )
        )
    await test_session.commit()
    serve = browser_route(client, "/api/v1/hospitals/blood-banks", [])
    async with browser_page(serve) as page:
        await page.goto(f"{ORIGIN}/blood-banks")
        await expect(page.get_by_text("Fixture 000", exact=True)).to_be_visible()
        await page.get_by_label("Search blood banks").press_sequentially("600204", delay=50)
        await expect(page.get_by_text("Fixture 204", exact=True)).to_be_visible()
        await expect(page.get_by_text("Fixture 000", exact=True)).to_have_count(0)
        await page.get_by_label("Search blood banks").fill("")
        await expect(page.get_by_text("Fixture 000", exact=True)).to_be_visible()
        await page.get_by_role("button", name="Name", exact=True).click()
        await expect(page.get_by_text("Fixture 204", exact=True)).to_be_visible()
