import datetime

import pytest
from django.utils.timezone import make_aware
from example.shop.models import Category, Customer, Order
from playwright.sync_api import expect


@pytest.fixture
def order(library):
    customer = Customer.objects.create(name="Hana Sato", email="hana@example.com", joined="2026-01-01")
    return Order.objects.create(
        number="2026-1", customer=customer, placed=make_aware(datetime.datetime(2026, 3, 1))
    )


@pytest.fixture
def categories(goto):
    for position, name in enumerate(["Home", "Kitchen", "Office", "Garden"]):
        Category.objects.create(name=name, position=position)
    return goto("shop/category/")


def names(page) -> list[str]:
    return page.locator("#result_list tbody th").all_text_contents()


def saved(page) -> list[str]:
    page.get_by_role("button", name="Save").click()
    expect(page.locator(".messagelist")).to_be_visible()
    return [category.name for category in Category.objects.all()]


def test_drag_a_row(categories):
    handles = categories.locator(".drag-handle")
    start, end = handles.nth(3).bounding_box(), handles.nth(0).bounding_box()
    categories.mouse.move(start["x"] + 5, start["y"] + 5)
    categories.mouse.down()
    categories.mouse.move(start["x"] + 5, end["y"] - 5, steps=8)
    categories.mouse.up()
    expected = ["Garden", "Home", "Kitchen", "Office"]
    assert names(categories) == expected
    assert saved(categories) == expected


def test_move_a_row_with_the_keyboard(categories):
    handle = categories.get_by_role("button", name="Move: Home")
    handle.press("ArrowDown")
    handle.press("ArrowDown")
    expect(handle).to_be_focused()
    expected = ["Kitchen", "Office", "Home", "Garden"]
    assert names(categories) == expected
    assert saved(categories) == expected


def test_sections_of_a_row(goto, order):
    page = goto("shop/order/")
    button = page.get_by_role("button", name="Details: 2026-1")
    expect(page.get_by_text("Not sent yet.")).to_be_hidden()
    button.click()
    expect(page.get_by_text("Not sent yet.")).to_be_visible()
    button.click()
    expect(page.get_by_text("Not sent yet.")).to_be_hidden()


def test_filter_sheet(goto, order):
    page = goto("shop/order/")
    page.get_by_role("button", name="Filter").click()
    page.locator("#changelist-filter").get_by_role("link", name="Paid").click()
    expect(page.locator("#changelist .empty")).to_be_visible()


def test_menu_in_a_cell(goto, order):
    page = goto("shop/customer/")
    page.get_by_role("button", name="1 orders").click()
    page.get_by_role("link", name="2026-1").click()
    expect(page.get_by_role("heading", name="Change order")).to_be_visible()
