import re

from example.library.models import Book
from playwright.sync_api import expect


def test_run_an_action(goto):
    page = goto("library/book/")
    counter = page.locator(".action-counter").first
    page.locator("#action-toggle").check()
    expect(counter).to_have_text("2 of 2 selected")
    page.locator("tr", has_text="Emma").locator("input.action-select").uncheck()
    expect(counter).to_have_text("1 of 2 selected")
    actions = page.locator(".actions").first
    actions.get_by_role("combobox").select_option(label="Mark as out of print")
    actions.locator("button[name=index]").click()
    expect(page.get_by_text("1 books are out of print.")).to_be_visible()


def test_delete_the_selection(goto):
    page = goto("library/book/")
    page.locator("tr", has_text="Emma").locator("input.action-select").check()
    actions = page.locator(".actions").first
    actions.get_by_role("combobox").select_option("delete_selected")
    actions.locator("button[name=index]").click()
    page.get_by_role("link", name="No, take me back").click()
    expect(page).to_have_url(re.compile("/library/book/$"))
    assert Book.objects.count() == 2


def test_edit_in_the_list(goto, library):
    page = goto("library/book/")
    price = page.locator("tr", has_text="Emma").get_by_role("spinbutton")
    price.fill("12.5")
    page.get_by_role("button", name="Save").click()
    expect(page.get_by_text("1 book was changed successfully.")).to_be_visible()
    library.refresh_from_db()
    assert library.price == 12.5


def test_filters_remember_which_are_open(goto):
    page = goto("library/book/")
    group = page.locator("details[data-filter-title='format']")
    group.locator("summary").click()
    expect(group).not_to_have_attribute("open", "")
    page.reload()
    expect(group).not_to_have_attribute("open", "")
    page.locator("details[data-filter-title='author']").get_by_role("link", name="H. G. Wells").click()
    expect(page.locator("#result_list tbody tr")).to_have_count(1)
