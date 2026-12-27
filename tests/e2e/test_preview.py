"""The static preview, opened as files."""

import re

import pytest
from playwright.sync_api import expect


@pytest.fixture
def page(watched, preview):
    watched.goto(f"{preview.as_uri()}/index.html")
    watched.wait_for_url("**/en/admin/index.html")
    return watched


def test_pages_style_and_language(page):
    expect(page.get_by_role("img", name="Revenue by week")).to_have_attribute(
        "data-chart-initialized", "true"
    )
    page.get_by_label("Style").select_option("sera")
    expect(page.locator('link[href*="css/"]')).to_have_count(1)
    page.locator("#sidebar").get_by_role("link", name="Products").click()
    expect(page.get_by_role("heading", name="Select product to change")).to_be_visible()
    expect(page.locator('link[href*="css/sera.css"]')).to_have_count(1)
    page.get_by_role("button", name="Language").click()
    page.get_by_role("menuitemradio", name="日本語").click()
    expect(page).to_have_url(re.compile("/ja/admin/shop/product/index.html$"))
    expect(page.get_by_label("スタイル")).to_have_value("sera")


def test_dialogs_and_search(page):
    page.locator("#sidebar").get_by_role("link", name="Orders").click()
    row = page.locator("#result_list tbody tr").first
    row.get_by_role("button", name="Actions").click()
    row.get_by_role("menuitem", name="Send").click()
    dialog = page.get_by_role("dialog", name="Send the order")
    dialog.get_by_label("Tracking code").fill("TRK-1")
    dialog.get_by_role("button", name="Send").click()
    expect(page.get_by_text("This needs a server.")).to_be_visible()
    page.keyboard.press("Escape")
    page.keyboard.press("Control+k")
    page.keyboard.type("BOOKS")
    page.get_by_role("option", name="Books").click()
    expect(page).to_have_url(re.compile("/en/admin/library/book/index.html$"))


@pytest.mark.parametrize(
    ("languages", "folder"), [(["ja-JP"], "ja"), (["sv-SE", "ar-EG"], "ar"), (["sv-SE"], "en")]
)
def test_the_language_of_the_browser(watched, preview, languages, folder):
    watched.add_init_script(f"Object.defineProperty(navigator, 'languages', {{ value: {languages} }})")
    watched.goto(f"{preview.as_uri()}/index.html")
    expect(watched).to_have_url(re.compile(f"/{folder}/admin/index.html$"))


def test_what_needs_a_server(page):
    page.locator("#sidebar").get_by_role("link", name="Books").click()
    page.locator("#result_list").get_by_role("link", name="The War of the Worlds").click()
    expect(page.get_by_text("This needs a server.")).to_be_visible()
    page.get_by_role("button", name="Account").click()
    page.get_by_role("menuitem", name="Log out").click()
    page.get_by_role("button", name="Log in").click()
    expect(page.get_by_role("heading", name="Site administration")).to_be_visible()
