"""Chromium layout and navigation checks against the production build."""
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from types import SimpleNamespace

import pytest
from playwright.async_api import async_playwright, expect

from app.core.request_status import AdminRole
from tests.browser_donor_reset import ORIGIN, browser_route
from tests.helpers import insert_admin, insert_donor, insert_request
from tests.test_donor_password_reset import auth_router


WIDTHS = (320, 375, 768, 1024, 1440)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
ROUTES = set(re.findall(r'<Route path="([^"]+)"', (PROJECT_ROOT / "frontend/src/App.jsx").read_text(encoding="utf-8")))
RECOVERY = {"/donor/otp-validation", "/donor/new-password", "/admin/otp-verification", "/admin/new-password"}
ADMIN = {route for route in ROUTES if route.startswith("/admin/")} - {
    "/admin/login", "/admin/signup", "/admin/forgot-password", *RECOVERY,
} | {"/help"}
DONOR = {"/donor/dashboard", "/donor/privacy", "/donor/update-confirmation", "/donor/query", "/donor/generate-request"}
PUBLIC = ROUTES - ADMIN - DONOR - RECOVERY - {"*"} | {"/missing-page"}
DETAILS = {"/admin/donors/manage": "?id=DON-1", "/admin/hospitals/manage": "?id=HOSP-1"}

# Inspect controls even when the root hides horizontal overflow. A local scroll
# container is appropriate for data tables, provided keyboard users can reach it.
LAYOUT = r"""() => {
  const visible = e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
  const describe = e => e.id ? `#${e.id}` : `${e.localName}.${String(e.className).split(' ')[0]}:${(e.textContent || '').trim().slice(0,25)}`;
  const controls = [...document.querySelectorAll('a[href],button,input,select,textarea,[role=button]')].filter(visible);
  const insideScroller = e => {
    for (let p = e.parentElement; p && p !== document.body; p = p.parentElement) {
      if (['auto','scroll'].includes(getComputedStyle(p).overflowX) && p.scrollWidth > p.clientWidth) return true;
    }
    return false;
  };
  const overflow = [...document.querySelectorAll('h1,h2,h3,form,table,p'), ...controls].filter(e => {
    if (!visible(e) || insideScroller(e)) return false;
    const bounds = e.getBoundingClientRect();
    return bounds.left < -1 || bounds.right > innerWidth + 1 || (e.matches('h1,h2,h3,p') && e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflowX === 'visible');
  }).map(describe);
  return {
    viewport: document.documentElement.scrollWidth > innerWidth + 1,
    title: !document.title.includes('LifeConnect'),
    landmarks: document.querySelectorAll('main').length !== 1 || !document.querySelector('main#main-content'),
    overflow,
    labels: [...document.querySelectorAll('input:not([type=hidden]),select,textarea')].filter(e => visible(e) && !e.labels?.length && !e.getAttribute('aria-label') && !e.getAttribute('aria-labelledby')).map(describe),
    nested: [...document.querySelectorAll('button a[href],a[href] button')].filter(visible).map(describe),
    assets: [...document.images].filter(e => e.complete && !e.naturalWidth && new URL(e.src).origin === location.origin).map(e => new URL(e.src).pathname),
    links: [...new Set([...document.querySelectorAll('a[href]')].filter(e => {
      const url = new URL(e.href);
      return url.origin === location.origin && !e.hasAttribute('download');
    }).map(e => new URL(e.href).pathname))],
    small: controls.filter(e => {
      const r = e.getBoundingClientRect();
      return [ 'BUTTON', 'A' ].includes(e.tagName) && (r.width < 24 || r.height < 24);
    }).map(describe),
  };
}"""

CONTRAST = r"""element => {
  const style = getComputedStyle(element);
  function luminance(color) {
    const [r,g,b] = color.match(/\d+/g).slice(0,3).map(value => {
      const channel = Number(value) / 255;
      return channel <= .04045 ? channel / 12.92 : ((channel + .055) / 1.055) ** 2.4;
    });
    return .2126*r + .7152*g + .0722*b;
  }
  const shades = [luminance(style.color), luminance(style.backgroundColor)].sort((a,b) => b-a);
  return (shades[0] + .05) / (shades[1] + .05);
}"""


@pytest.mark.parametrize("role,paths", [("public", PUBLIC), ("donor", DONOR), ("admin", ADMIN)])
async def test_route_layout_matrix(client, test_session, monkeypatch, role, paths):
    await insert_donor(test_session)
    await insert_admin(test_session, role=AdminRole.SUPER_ADMIN)
    for number, status in enumerate(("Pending", "Approved", "Expired", "Closed", "Declined"), 1):
        await insert_request(test_session, number, status=status)
    await client.post("/api/v1/queries/", json={
        "user_name": "Sample Visitor", "user_email": "visitor@example.com", "user_query": "A synthetic support query for the layout audit.",
    })
    if role != "public":
        login = await client.post(f"/api/v1/auth/{role}/login", json={"email": f"{role}1@example.com", "password": "Secret123"})
        assert login.status_code == 200

    async def capture_code(email, otp, name):
        return True  # Navigation checks syntax locally. The existing recovery tests verify actual codes.

    mail = SimpleNamespace(send_otp_email=capture_code)
    monkeypatch.setattr(auth_router, "get_email_service", lambda: mail)
    baseline = os.getenv("LC_LAYOUT_BASELINE") == "1"
    issues = []
    observations = []
    page_errors = []

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page(reduced_motion="reduce", viewport={"width": 1440, "height": 900})
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            await page.route("**/*", browser_route(client, "/not-tracked", []))

            async def audit(path):
                for width in WIDTHS:
                    await page.set_viewport_size({"width": width, "height": 900 if width == 1440 else 800})
                    await page.wait_for_function("(width) => innerWidth === width && matchMedia(`(width: ${width}px)`).matches", arg=width)
                    await page.evaluate("() => { scrollTo(0, 0); return new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))); }")
                    info = await page.evaluate(LAYOUT)
                    broken = sorted(set(info.pop("links")) - ROUTES)
                    if broken:
                        info["broken_links"] = broken
                    small = info.pop("small")
                    if width == 320 and small:
                        observations.append((path, small[:14]))
                    info = {key: list(dict.fromkeys(value))[:10] if isinstance(value, list) else value
                            for key, value in info.items() if value}
                    if info:
                        issues.append((path, width, info))

            for path in sorted(paths):
                await page.goto(ORIGIN + path + DETAILS.get(path, ""))
                await page.wait_for_load_state("networkidle")
                assert urlsplit(page.url).path == path
                await audit(path)

            if role == "public":
                for account, otp_path in (("donor", "otp-validation"), ("admin", "otp-verification")):
                    await page.goto(f"{ORIGIN}/{account}/forgot-password")
                    await page.get_by_label("Email Address").fill(f"{account}1@example.com")
                    await page.get_by_role("button", name="Send OTP").click()
                    await expect(page).to_have_url(f"{ORIGIN}/{account}/{otp_path}")
                    await audit(f"/{account}/{otp_path}")
                    await page.get_by_label("Enter OTP").fill("123456")
                    await page.get_by_role("button", name="Continue").click()
                    await expect(page).to_have_url(f"{ORIGIN}/{account}/new-password")
                    await audit(f"/{account}/new-password")
        finally:
            await browser.close()

    summary = {"role": role, "route_count": len(paths) + (4 if role == "public" else 0),
               "issues": issues, "small_controls_at_320": observations, "page_errors": page_errors}
    print("LAYOUT " + json.dumps(summary, ensure_ascii=True))
    if not baseline:
        assert not issues and not page_errors, summary


async def test_public_keyboard_navigation_carousel_and_sorting(client):
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page(viewport={"width": 320, "height": 800}, reduced_motion="reduce")
            await page.route("**/*", browser_route(client, "/not-tracked", []))
            await page.goto(f"{ORIGIN}/about")
            menu = page.get_by_role("button", name="Menu", exact=True)
            links = page.get_by_role("navigation", name="Main navigation")
            await expect(menu).to_be_visible()
            await expect(links).to_have_count(0)
            await page.keyboard.press("Tab")
            await expect(page.get_by_role("link", name="Skip to content")).to_be_focused()
            await page.keyboard.press("Enter")
            await expect(page.get_by_role("main")).to_be_focused()
            await menu.focus()
            await page.keyboard.press("Space")
            await expect(menu).to_have_attribute("aria-expanded", "true")
            await expect(links.get_by_role("link", name="Queries")).to_be_focused()
            await page.keyboard.press("Escape")
            await expect(menu).to_be_focused()
            await expect(menu).to_have_attribute("aria-expanded", "false")
            assert await menu.evaluate("e => getComputedStyle(e).outlineStyle") == "solid"
            assert (await menu.bounding_box())["height"] >= 44

            forward = page.get_by_role("button", name="Next team photo")
            await forward.focus()
            await page.keyboard.press("Enter")
            await expect(page.get_by_role("img", name="Donor Helping")).to_be_visible()
            await expect(page.get_by_role("img", name="Team Collaboration")).to_have_count(0)
            await expect(page.get_by_role("status").filter(has_text="Team photo 2 of 3")).to_have_count(1)

            await menu.focus()
            await page.keyboard.press("Enter")
            await links.get_by_role("link", name="Blood Bank", exact=True).focus()
            await page.keyboard.press("Enter")
            await expect(page).to_have_url(f"{ORIGIN}/blood-banks")
            await expect(page).to_have_title("Blood banks | LifeConnect")
            await expect(page.get_by_role("textbox", name="Search blood banks")).to_be_visible()
            sort_name = page.get_by_role("columnheader", name="Name", exact=True)
            await expect(sort_name).to_have_attribute("aria-sort", "ascending")
            await sort_name.get_by_role("button", name="Name", exact=True).focus()
            await page.keyboard.press("Space")
            await expect(sort_name).to_have_attribute("aria-sort", "descending")

            await page.set_viewport_size({"width": 1024, "height": 800})
            for role in ("admin", "donor"):
                await page.goto(f"{ORIGIN}/{role}/login")
                home = page.get_by_role("link", name="Return to Home Page")
                await expect(home).to_be_visible()
                assert await home.evaluate(CONTRAST) >= 4.5
        finally:
            await browser.close()


async def test_admin_mobile_menu_table_keyboard_and_accessibility_tree(client, test_session):
    await insert_admin(test_session, role=AdminRole.SUPER_ADMIN)
    await insert_request(test_session, status="Approved")
    login = await client.post("/api/v1/auth/admin/login", json={"email": "admin1@example.com", "password": "Secret123"})
    assert login.status_code == 200
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=os.getenv("LIFECONNECT_TEST_CHROMIUM"))
        try:
            page = await browser.new_page(viewport={"width": 320, "height": 800}, reduced_motion="reduce")
            await page.route("**/*", browser_route(client, "/not-tracked", []))
            await page.goto(f"{ORIGIN}/admin/requests/ongoing")
            menu = page.get_by_role("button", name="Admin menu")
            nav = page.get_by_role("navigation", name="Administrator navigation")
            await expect(nav).to_have_count(0)
            await menu.focus()
            await page.keyboard.press("Enter")
            await expect(nav.get_by_role("link", name="Dashboard")).to_be_focused()
            current = nav.get_by_role("link", name="Ongoing Requests")
            await expect(current).to_have_attribute("aria-current", "page")
            assert await current.evaluate(CONTRAST) >= 4.5
            await page.keyboard.press("Escape")
            await expect(menu).to_be_focused()
            await expect(nav).to_have_count(0)

            table_region = page.get_by_role("region", name="Blood requests table")
            await table_region.focus()
            await page.keyboard.press("ArrowRight")
            await page.wait_for_function("document.querySelector('.table-scroll').scrollLeft > 0")
            view = page.get_by_role("button", name="View Details")
            await view.focus()
            await page.keyboard.press("Enter")
            await expect(page.get_by_role("button", name="Hide Details")).to_have_attribute("aria-expanded", "true")
            await expect(page.get_by_role("rowheader", name="Patient Name:")).to_be_visible()
            date = page.get_by_label("Donation Date", exact=True)
            await date.focus()
            await expect(date).to_be_in_viewport()
            assert await page.evaluate("document.documentElement.scrollWidth === innerWidth")

            devtools = await page.context.new_cdp_session(page)
            tree = await devtools.send("Accessibility.getFullAXTree")
            visible = [node for node in tree["nodes"] if not node["ignored"]]
            assert sum(node.get("role", {}).get("value") == "main" for node in visible) == 1
            assert any(node.get("role", {}).get("value") == "region"
                       and node.get("name", {}).get("value") == "Blood requests table" for node in visible)
            assert all(node.get("name", {}).get("value") for node in visible if node.get("role", {}).get("value") == "button")
        finally:
            await browser.close()
