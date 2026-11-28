"""Built enrollment page and FastAPI with a synthetic mailbox."""
import os
from app.services.email_service import EmailService
from tests.browser_donor_reset import browser_route, ORIGIN


async def test_verified_enrollment_in_browser(client, monkeypatch):
    from playwright.async_api import async_playwright, expect

    sent = []
    async def capture(self, email, otp, name, purpose):
        sent.append(otp)
        return True

    monkeypatch.setattr(EmailService, "send_otp_email", capture)
    posts = []
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page()
            await page.route("**/*", browser_route(client, "/api/v1/donors/register", posts))
            await page.goto(f"{ORIGIN}/donor/register")
            for field, value in {
                "Email": "new@example.com", "password": "weakpassword123", "confirm_password": "weakpassword123",
                "first_name": "Test", "age": "26", "dob": "2000-01-05", "contact_number": "not-a-phone",
                "address": "Test Street", "city": "Chennai", "pincode": "00123",
            }.items():
                await page.locator(f'input[name="{field}"]').fill(value)
            await page.locator('label[for="blood_group_O+"]').click()
            await page.locator('input[name="agree_terms"]').check()
            send_button = page.get_by_role("button", name="Send verification code")
            await send_button.click()
            await expect(page.get_by_role("alert")).to_contain_text("uppercase letter")
            assert posts == [] and sent == []
            await page.locator('input[name="password"]').fill("NewPassword123")
            await page.locator('input[name="confirm_password"]').fill("NewPassword123")
            await send_button.click()
            await expect(page.get_by_role("alert")).to_contain_text("Contact number: Enter 10 to 15 digits")
            assert posts == [] and sent == []
            await page.locator('input[name="contact_number"]').fill("+91 (90000) 00000")
            await expect(page.locator('input[name="pincode"]')).to_have_value("00123")
            await send_button.click()
            verification = page.get_by_label("Six-digit code", exact=False)
            await expect(verification).to_be_visible()
            await verification.fill("000000")
            await page.get_by_role("button", name="Complete registration").click()
            await expect(page.get_by_text("Invalid or expired registration code")).to_be_visible()
            await verification.fill(sent[-1])
            await page.locator("form").evaluate("form => { form.requestSubmit(); form.requestSubmit(); }")
            await page.wait_for_url("**/donor/registration-confirmation")
            await expect(page.get_by_role("heading", name="Registration Successful!", exact=True)).to_be_visible()
            assert posts == ["/api/v1/donors/register/code", "/api/v1/donors/register", "/api/v1/donors/register"]
        finally:
            await browser.close()
