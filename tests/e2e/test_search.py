import pytest
from playwright.sync_api import expect


@pytest.fixture
def page(goto, configure):
    configure(COMMAND={"search_models": True, "show_history": True})
    return goto()


def test_search_with_the_keyboard(page):
    page.keyboard.press("Control+k")
    field = page.get_by_role("combobox", name="Search")
    expect(field).to_be_focused()
    field.press_sequentially("emma")
    options = page.locator("#command [role=option]")
    expect(options).to_have_count(1)
    expect(options).to_contain_text("Emma")
    field.fill("author")
    expect(options.first).to_contain_text("Authors")
    field.press("Enter")
    page.wait_for_url("**/library/author/")
    # What was opened comes first the next time.
    page.locator(".command-button").click()
    expect(page.get_by_role("group", name="Recent").get_by_role("option").first).to_contain_text("Authors")
    page.get_by_role("option", name="Clear the list").click()
    expect(options).to_have_count(0)
    expect(field).to_be_visible()
    page.keyboard.press("Escape")
    expect(field).to_be_hidden()


def test_enter_waits_for_the_results(page):
    page.keyboard.press("Control+k")
    field = page.get_by_role("combobox", name="Search")
    field.fill("genre")
    expect(page.locator("#command [role=option]").first).to_contain_text("Genres")
    field.fill("emma")
    field.press("Enter")
    page.wait_for_url("**/library/book/*/change/")


def test_nothing_found_and_no_connection(page):
    page.keyboard.press("Control+k")
    field = page.get_by_role("combobox", name="Search")
    results = page.locator("#command-results")
    field.fill("zzz")
    expect(results).to_have_attribute("data-empty", "No results")
    page.route(
        "**/basecoat/search/**", lambda route: route.fulfill(status=302, headers={"Location": "/admin/"})
    )
    field.fill("zz")
    expect(results).to_have_attribute("data-empty", "The search did not work. Reload the page and try again.")
