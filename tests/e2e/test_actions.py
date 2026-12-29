import datetime
import re

import pytest
from django.utils.timezone import make_aware
from example.shop.models import Customer, Order
from playwright.sync_api import expect


@pytest.fixture
def order(library):
    customer = Customer.objects.create(name="Hana", email="hana@example.com", joined="2026-01-01")
    placed = make_aware(datetime.datetime(2026, 3, 1))
    for number in range(30):
        Order.objects.create(number=f"2026-{number}", customer=customer, placed=placed)
    return Order.objects.get(number="2026-7")


@pytest.fixture
def row(goto, order):
    return goto("shop/order/?q=2026-7").locator("tr", has_text="2026-7")


def status(order) -> str:
    order.refresh_from_db()
    return order.status


def test_button_in_a_row(row, order):
    row.get_by_title("Mark as paid").click()
    expect(row.page.get_by_text("The order is paid.")).to_be_visible()
    expect(row.page).to_have_url(re.compile(r"\?q=2026-7$"))
    assert status(order) == "paid"


def test_dialog_from_the_menu_of_a_row(row, order):
    page = row.page
    row.get_by_role("button", name="Actions").click()
    row.get_by_role("menuitem", name="Send").click()
    dialog = page.get_by_role("dialog", name="Send the order")
    expect(dialog.get_by_label("Tracking code")).to_be_focused()
    dialog.get_by_role("button", name="Send").click()
    expect(dialog.get_by_text("This field is required.")).to_be_visible()
    expect(dialog.get_by_label("Tracking code")).to_be_focused()
    assert status(order) == "new"
    dialog.get_by_label("Tracking code").fill("TRK-1")
    dialog.get_by_label("Tracking code").press("Enter")
    expect(page.get_by_text("The order is on its way.")).to_be_visible()
    assert (status(order), order.tracking_code) == ("sent", "TRK-1")


def test_dialog_can_be_closed(row, order):
    page = row.page
    for close in ("Cancel", "Escape"):
        row.get_by_role("button", name="Actions").click()
        row.get_by_role("menuitem", name="Cancel").click()
        dialog = page.get_by_role("dialog", name="Cancel the order?")
        expect(dialog.get_by_role("heading")).to_be_visible()
        dialog.get_by_role("button", name=close).click() if close == "Cancel" else page.keyboard.press(close)
        expect(page.locator("dialog[open]")).to_have_count(0)
    assert status(order) == "new"


def test_a_dialog_closed_during_the_check_does_nothing(row, order):
    page, held = row.page, []
    page.route(
        "**/cancel/",
        lambda route: (
            held.append(route)
            if route.request.headers.get("x-basecoat-dialog") == "validate"
            else route.continue_()
        ),
    )
    row.get_by_role("button", name="Actions").click()
    row.get_by_role("menuitem", name="Cancel").click()
    dialog = page.get_by_role("dialog", name="Cancel the order?")
    dialog.locator("form button[type=submit], footer button[type=submit]").last.click()
    expect(page.locator(".action-dialog")).to_have_attribute("aria-busy", "true")
    page.keyboard.press("Escape")
    expect(page.locator("dialog[open]")).to_have_count(0)
    with page.expect_response("**/cancel/"):
        held[0].continue_()
    page.wait_for_timeout(300)
    assert status(order) == "new"


def test_only_a_click_beside_the_dialog_closes_it(row, order):
    page = row.page
    row.get_by_role("button", name="Actions").click()
    row.get_by_role("menuitem", name="Send").click()
    field = page.get_by_role("dialog").get_by_label("Tracking code")
    field.fill("TRK-1")
    box = field.bounding_box()
    page.mouse.move(box["x"] + 30, box["y"] + 5)
    page.mouse.down()
    page.mouse.move(20, box["y"] + 5, steps=4)
    page.mouse.up()
    assert page.locator("dialog[open]").count() == 1
    page.mouse.click(20, box["y"] + 5)
    expect(page.locator("dialog[open]")).to_have_count(0)


def test_upload_in_a_dialog(goto, order):
    page = goto("shop/order/")
    page.get_by_role("link", name="Import").click()
    dialog = page.get_by_role("dialog", name="Import orders")
    file = {"name": "orders.csv", "mimeType": "text/csv", "buffer": b"number\n1\n2\n"}
    dialog.get_by_label("CSV file").set_input_files(file)
    dialog.get_by_role("button", name="Import").click()
    expect(page.get_by_text("2 orders read.")).to_be_visible()


def test_download_from_a_menu(goto, order):
    page = goto("shop/order/")
    page.get_by_role("button", name="Export").click()
    with page.expect_download() as download:
        page.get_by_role("menuitem", name="All orders").click()
    assert download.value.suggested_filename == "orders.csv"


def test_menu_of_the_last_row_is_not_cut_off(goto, order):
    page = goto("shop/order/")
    last = page.locator("#result_list > tbody > tr:not(.row-sections)").last
    last.scroll_into_view_if_needed()
    last.get_by_role("button", name="Actions").click()
    items = last.get_by_role("menuitem")
    expect(items).to_have_count(2)
    for item in items.all():
        box = item.bounding_box()
        middle = [box["x"] + box["width"] / 2, box["y"] + box["height"] / 2]
        assert item.evaluate("(item, at) => item.contains(document.elementFromPoint(...at))", middle)
    page.mouse.wheel(0, -300)
    expect(items).to_have_count(0)


def test_dialog_without_permission_opens_the_page(goto, order, superuser):
    page = goto(f"shop/order/{order.pk}/change/")
    superuser.delete()
    page.get_by_role("link", name="Send").click()
    expect(page.get_by_role("button", name="Log in")).to_be_visible()


def test_button_beside_save(goto, order):
    page = goto(f"shop/order/{order.pk}/change/")
    page.get_by_role("tab", name="Notes").click()
    page.locator("#id_note").fill("Gift")
    page.get_by_role("button", name="Save and mark as paid").click()
    expect(page.get_by_text("is saved and paid")).to_be_visible()
    assert (status(order), order.note) == ("paid", "Gift")
