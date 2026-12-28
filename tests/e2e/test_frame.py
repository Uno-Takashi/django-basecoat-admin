import re

import pytest
from django import VERSION
from playwright.sync_api import expect

# A browser that stores nothing, as in some private windows
REFUSE = "() => { Storage.prototype.setItem = () => { throw new DOMException('', 'QuotaExceededError'); }; }"


def test_sign_in(watched, live_server, superuser):
    watched.goto(f"{live_server.url}/admin/")
    watched.get_by_label("Username").fill("boss")
    watched.get_by_label("Password").fill("secret")
    watched.get_by_role("button", name="Log in").click()
    expect(watched.get_by_role("heading", name="Site administration")).to_be_visible()


def test_colour_scheme_is_remembered(goto):
    page = goto()
    root = page.locator("html")
    page.emulate_media(color_scheme="light")
    page.locator("#theme-trigger, [aria-label='Colour scheme']").first.click()
    page.get_by_role("menuitemradio", name="Dark").click()
    expect(root).to_have_class(re.compile(r"\bdark\b"))
    page.reload()
    expect(root).to_have_class(re.compile(r"\bdark\b"))


def test_colour_scheme_can_be_chosen_when_nothing_is_stored(goto):
    page = goto()
    root = page.locator("html")
    page.emulate_media(color_scheme="light")
    page.evaluate(REFUSE)
    page.locator("#theme-trigger, [aria-label='Colour scheme']").first.click()
    page.get_by_role("menuitemradio", name="Dark").click()
    expect(root).to_have_class(re.compile(r"\bdark\b"))
    page.locator("#theme-trigger, [aria-label='Colour scheme']").first.click()
    page.get_by_role("menuitemradio", name="Light").click()
    expect(root).not_to_have_class(re.compile(r"\bdark\b"))


def test_sidebar_is_remembered(goto):
    page = goto()
    sidebar = page.locator("#sidebar")
    expect(sidebar).to_have_attribute("aria-hidden", "false")
    page.get_by_role("button", name="Toggle navigation").click()
    expect(sidebar).to_have_attribute("aria-hidden", "true")
    page.reload()
    expect(sidebar).to_have_attribute("aria-hidden", "true")


@pytest.mark.parametrize("width", [390, 1280])
@pytest.mark.parametrize("path", ["", "book/", "book/?o=5", "book/{pk}/change/", "book/{pk}/delete/"])
def test_pages_fit_the_window(goto, library, path, width):
    page = goto()
    page.set_viewport_size({"width": width, "height": 800})
    goto(f"library/{path}".format(pk=library.pk))
    assert page.evaluate("document.documentElement.scrollWidth") <= width


def test_sidebar_is_a_drawer_on_phones(goto):
    page = goto()
    page.set_viewport_size({"width": 390, "height": 800})
    page.reload()
    link = page.locator("#sidebar").get_by_role("link", name="Books")
    expect(link).not_to_be_in_viewport()
    page.get_by_role("button", name="Toggle navigation").click()
    link.click()
    expect(page).to_have_url(re.compile("/library/book/$"))


def test_filter_of_the_sidebar(goto, configure):
    configure(SIDEBAR={"show_search": True, "show_all_applications": True})
    page = goto()
    groups = page.locator("#sidebar [role=group]")
    page.locator("#nav-filter").fill("genr")
    expect(groups.get_by_role("link", name="Genres")).to_be_visible()
    expect(groups.get_by_role("link", name="Books")).to_be_hidden()
    expect(groups.get_by_role("link", name="Users")).to_be_hidden()
    page.locator("#nav-filter").fill("")
    expect(groups.get_by_role("link", name="Users")).to_be_visible()


def test_the_tests_notice_violations_of_the_policy(goto):
    if VERSION < (6, 0):
        pytest.skip("Django has no policy")
    page = goto()
    with page.expect_console_message(lambda message: re.search("Content.Security.Policy", message.text)):
        page.evaluate("document.head.append(Object.assign(document.createElement('script'), {text: '1'}))")
    page.problems.clear()


def test_user_menu(goto):
    page = goto()
    page.get_by_role("button", name="Account").click()
    page.get_by_role("menuitem", name="Log out").click()
    expect(page.get_by_text("Thanks for spending some quality time")).to_be_visible()
