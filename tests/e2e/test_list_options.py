import datetime

import django
import pytest
from django.contrib import admin as django_admin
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


@pytest.mark.skipif(django.VERSION < (6, 1), reason="Checks the permission for each row since Django 6.1")
def test_rows_that_may_not_be_changed_keep_their_place(categories, monkeypatch):
    model_admin = django_admin.site._registry[Category]
    monkeypatch.setattr(model_admin, "list_editable", ["position", "name"])
    monkeypatch.setattr(model_admin, "list_display", ["pk", "position", "name"])
    monkeypatch.setattr(model_admin, "list_display_links", ["pk"])
    monkeypatch.setattr(
        model_admin, "has_change_permission", lambda request, obj=None: obj is None or obj.name != "Kitchen"
    )
    categories.reload()
    rows = categories.locator("#result_list tbody tr:not(.row-errors)")
    expect(rows.nth(1).locator(".drag-handle")).to_have_count(0)
    categories.get_by_role("button", name="Move: Home").press("ArrowDown")
    # An error brings the rows back, in their new order.
    categories.locator("input[value=Garden]").fill("")
    categories.evaluate("document.querySelector('#changelist-form').noValidate = true")
    categories.get_by_role("button", name="Save").click()
    expect(categories.locator(".errornote")).to_be_visible()
    expect(rows.nth(1)).to_contain_text("Kitchen")
    expect(rows.nth(0).locator("input[value=Office]")).to_be_visible()
    categories.locator("input[id$=name]").last.fill("Garden")
    assert saved(categories) == ["Office", "Kitchen", "Home", "Garden"]


def test_an_action_asks_before_a_new_order_is_lost(categories):
    asked = []
    categories.on("dialog", lambda dialog: (asked.append(dialog.message), dialog.dismiss()))
    categories.get_by_role("button", name="Move: Home").press("ArrowDown")
    categories.locator(".action-select").first.check()
    categories.locator("select[name=action]").select_option("delete_selected")
    categories.get_by_role("button", name="Run").click()
    assert len(asked) == 1
    assert "unsaved changes" in asked[0]
    assert names(categories)[0] == "Kitchen"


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
    page.locator("#changelist-filter").get_by_role("link", name="Yes").click()
    expect(page.locator("#changelist .empty")).to_be_visible()


def test_menu_in_a_cell(goto, order):
    page = goto("shop/customer/")
    page.get_by_role("button", name="1 orders").click()
    page.get_by_role("link", name="2026-1").click()
    expect(page.get_by_role("heading", name="Change order")).to_be_visible()


def test_an_order_that_was_not_saved(categories):
    categories.get_by_role("button", name="Move: Office").press("ArrowUp")
    categories.get_by_role("link", name="Orders").first.click()
    expect(categories.get_by_role("heading", name="Select order to change")).to_be_visible()
    categories.go_back()
    expect(categories.locator("#result_list")).to_be_visible()
    shown = names(categories)
    with categories.expect_navigation():  # Without a message if the browser has forgotten the new order
        categories.get_by_role("button", name="Save").click()
    assert [category.name for category in Category.objects.all()] == shown
