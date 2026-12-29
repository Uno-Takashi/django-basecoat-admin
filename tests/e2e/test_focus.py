"""Whoever works with the keyboard sees where the focus is."""

import pytest
from django.utils.timezone import now
from example.shop.models import Customer, Order
from playwright.sync_api import expect

# Nothing of the element with the focus can be seen: it is below something else.
HIDDEN = """() => {
  const field = document.activeElement.closest('.select2, .choices, label') ?? document.activeElement;
  const { left, top, width, height } = field.getBoundingClientRect();
  const x = Math.min(Math.max(left + width / 2, 0), innerWidth - 1);
  return [top + 1, top + height / 2, top + height - 1].every((y) => {
    const found = document.elementFromPoint(x, y);
    return !found || !(field.contains(found) || found.contains(field));
  });
}"""
NAME = "document.activeElement.outerHTML.slice(0, 200)"


@pytest.fixture
def order(library):
    customer = Customer.objects.create(name="Hana", email="hana@example.com", joined="2026-01-01")
    return Order.objects.create(number="2026-1", customer=customer, placed=now())


def covered(page, key: str, end: str) -> list[str]:
    """Go through the page with `key` until the element `end` has the focus."""
    page.emulate_media(reduced_motion="reduce")  # Otherwise the page scrolls smoothly.
    found = []
    for _ in range(120):
        page.keyboard.press(key)
        if page.evaluate("end => document.activeElement.matches(`body, ${end}`)", end):
            return found
        if page.evaluate(HIDDEN):
            page.wait_for_timeout(300)  # WebKit scrolls a moment after the key.
            if page.evaluate(HIDDEN):
                found.append(page.evaluate(NAME))
    pytest.fail(f"{end} never got the focus.")


@pytest.mark.parametrize("key", ["Tab", "Shift+Tab"])
def test_fields_beside_the_header_and_the_buttons(goto, superuser, key):
    page = goto(f"auth/user/{superuser.pk}/change/")
    first, last = "input[name=username]", "input[name=_save]"
    page.locator(first if key == "Tab" else last).focus()
    assert covered(page, key, "input[name=_save], #header *") == []


def test_fields_above_buttons_in_several_lines(goto, order):
    page = goto("shop/order/")
    page.set_viewport_size({"width": 820, "height": 700})
    page.goto(page.url + f"{order.pk}/change/")
    row = (
        "row => { for (let i = 0; i < 12; i++) row.append(row.querySelector('button, input').cloneNode()); }"
    )
    page.locator(".submit-row").evaluate(row)
    assert page.locator(".form-footer").bounding_box()["height"] > 140
    page.locator("input[name=number]").focus()
    assert covered(page, "Tab", ".form-footer *") == []


def test_the_head_of_a_table_beside_the_actions_of_its_rows(goto, order):
    page = goto("shop/order/")
    page.set_viewport_size({"width": 390, "height": 700})
    page.reload()
    page.locator("#result_list thead input").focus()
    assert covered(page, "Tab", "tbody *") == []


def test_entries_below_the_filter_of_the_sidebar(goto, configure):
    configure(SIDEBAR={"show_search": True, "show_all_applications": True})
    page = goto()
    page.set_viewport_size({"width": 1280, "height": 400})
    page.locator("#nav-sidebar a").last.focus()
    assert covered(page, "Shift+Tab", "#nav-filter") == []


def test_the_search_above_the_open_drawer(goto):
    page = goto()
    page.set_viewport_size({"width": 640, "height": 700})
    page.reload()
    toggle = page.locator("#toggle-nav-sidebar")
    toggle.press("Enter")
    page.keyboard.press("Tab")
    before = page.evaluate(NAME)
    page.keyboard.press("Control+k")
    expect(page.locator(".command")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".command")).to_be_hidden()
    expect(toggle).to_have_attribute("aria-expanded", "true")
    assert page.evaluate(NAME) == before
    page.keyboard.press("Escape")
    expect(toggle).to_have_attribute("aria-expanded", "false")


def test_the_drawer_has_the_focus_while_it_is_open(goto):
    page = goto()
    page.set_viewport_size({"width": 390, "height": 700})
    page.reload()
    toggle = page.locator("#toggle-nav-sidebar")
    toggle.press("Enter")
    expect(toggle).to_have_attribute("aria-expanded", "true")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.closest('#sidebar') !== null")
    page.locator("#sidebar a").last.focus()
    expect(toggle).to_have_attribute("aria-expanded", "true")
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.closest('#sidebar') !== null")
    page.keyboard.press("Escape")
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(toggle).to_be_focused()
