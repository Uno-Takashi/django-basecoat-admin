import datetime

import pytest
from django.contrib import admin as django_admin
from django.utils.timezone import make_aware
from example.library.models import Book
from example.shop.models import Category, Customer, Order, Product
from playwright.sync_api import expect

from basecoat_admin.contrib.filters.admin import SingleNumericFilter, SliderNumericFilter


@pytest.fixture
def shop(library):
    ann, bob = (
        Customer.objects.create(name=name, email=f"{name}@example.com", joined="2026-01-01", country=country)
        for name, country in [("Ann", "Italy"), ("Bob", "Japan")]
    )
    for number, customer, status in [("N1", ann, "new"), ("N2", bob, "paid"), ("N3", bob, "sent")]:
        placed = make_aware(datetime.datetime(2026, 5, 1))
        Order.objects.create(number=number, customer=customer, status=status, placed=placed)
    home = Category.objects.create(name="Home")
    for name, price in [("Cup", 4), ("Lamp", 30), ("Pen", 1)]:
        Product.objects.create(name=name, sku=name, category=home, price=price)


def rows(page) -> list[str]:
    return sorted(text.strip() for text in page.locator("#result_list > tbody > tr > th").all_inner_texts())


def apply(page) -> None:
    with page.expect_navigation():
        page.get_by_role("button", name="Apply filters").click()


def settle(page) -> None:
    """Waits for what moves. An animation that follows the scrolling would never end."""
    page.evaluate(
        "Promise.allSettled(document.getAnimations().filter(({ timeline }) => timeline === document.timeline)"
        ".map(({ finished }) => finished))"
    )


def choose_ann(page) -> None:
    """Waits for each answer of the server. The next one replaces the list, and a press in between is lost."""
    bob = page.get_by_role("option", name="Bob")
    expect(bob).to_be_visible()
    page.locator(".select2-search__field").fill("An")
    expect(bob).to_be_hidden()
    page.get_by_role("option", name="Ann").click()


def test_several_filters_at_once(goto, shop):
    page = goto("shop/customer/")
    page.get_by_label("Italy").check()
    page.get_by_role("textbox", name="name").fill("n")
    apply(page)
    assert rows(page) == ["A\nAnn\nAnn@example.com"]
    # What filters nothing stays out of the address.
    assert page.url.endswith("/shop/customer/?name__icontains=n&country=Italy")
    page.get_by_role("link", name="Clear all filters").click()
    expect(page.locator("#result_list > tbody > tr")).to_have_count(2)


def test_dropdown_with_checkboxes(goto, shop):
    page = goto("shop/order/")
    page.get_by_role("button", name="Filter").click()
    summary = page.locator(".dropdown-checkboxes > summary")
    summary.click()
    page.get_by_label("Paid").check()
    page.get_by_label("Sent").check()
    expect(summary).to_have_text("Paid, Sent")
    apply(page)
    assert rows(page) == ["N2", "N3"]


def test_autocomplete_in_the_sheet(goto, shop):
    page = goto("shop/order/")
    page.get_by_role("button", name="Filter").click()
    page.locator("#changelist-filter .select2-selection").click()
    close = page.get_by_role("button", name="Close")
    assert close.bounding_box()["y"] < 50  # Basecoat places it by its order in the sheet.
    choose_ann(page)
    apply(page)
    assert rows(page) == ["N1"]


def test_slider(goto, shop):
    page = goto("shop/product/")
    page.get_by_role("button", name="Filter").click()
    low, high = page.get_by_label("From").first, page.locator("#filter_price_to")
    high.fill("5")
    expect(page.locator('output[for="filter_price_to"]')).to_have_text("5")
    low.fill("10")
    expect(high).to_have_value("10")  # The ends push each other.
    high.fill("5")
    expect(low).to_have_value("5")
    low.fill("1")
    apply(page)
    assert rows(page) == ["Cup", "Pen"]
    assert page.url.endswith("/shop/product/?price_to=5")


def test_a_filter_with_the_name_id(goto, shop, monkeypatch):
    filters = [("id", SingleNumericFilter), ("price", SliderNumericFilter)]
    monkeypatch.setattr(django_admin.site._registry[Product], "list_filter", filters)
    page = goto("shop/product/")
    page.get_by_role("button", name="Filter").click()
    page.locator("#filter_price_to").fill("5")
    apply(page)
    assert page.url.endswith("/shop/product/?price_to=5")


def test_the_slider_after_going_back(goto, shop):
    page = goto("shop/product/")
    page.get_by_role("button", name="Filter").click()
    low = page.get_by_label("From").first
    low.fill("10")
    goto()
    page.go_back()
    if low.input_value() == "10":  # Not every browser puts it back.
        expect(page.locator('output[for="filter_price_from"]')).to_have_text("10")


def test_a_slider_without_a_label(goto, shop, monkeypatch):
    class Bare(SliderNumericFilter):
        def get_fields(self, changelist=None):
            fields = super().get_fields(changelist)
            for field in fields.values():
                field.label = ""
            return fields

    monkeypatch.setattr(django_admin.site._registry[Product], "list_filter", [("price", Bare)])
    page = goto("shop/product/")
    page.get_by_role("button", name="Filter").click()
    page.locator("#filter_price_to").fill("5")  # An error in the script fails the test.
    apply(page)
    assert rows(page) == ["Cup", "Pen"]


def test_the_dropdown_after_going_back(goto, shop):
    page = goto("shop/order/")
    page.get_by_role("button", name="Filter").click()
    summary = page.locator(".dropdown-checkboxes > summary")
    summary.click()
    page.get_by_label("Paid").check()
    goto()
    page.go_back()
    paid = page.locator('[name="status__exact"][value="paid"]')
    expect(summary).to_have_text("Paid" if paid.is_checked() else "All")


@pytest.mark.parametrize("width", [390, 1279])
@pytest.mark.parametrize("path", ["library/book/", "shop/order/"])
def test_filters_in_a_card(watched, goto, shop, path, width):
    watched.set_viewport_size({"width": width, "height": 800})
    page = goto(path)
    button = page.locator("#changelist-filter-button")
    button.click()
    settle(page)
    box = page.locator("#changelist-filter-sheet > div").bounding_box()
    # Without the strip that is kept free for a scroll bar.
    right = page.evaluate("document.documentElement.clientWidth")
    assert box == pytest.approx({"x": right - 336, "y": 16, "width": 320, "height": 768}, abs=0.5)
    page.get_by_role("dialog", name="Filter").get_by_role("link", name="Yes").first.click()
    expect(button).to_contain_text("active")
    expect(page.locator("#changelist-filter")).to_be_hidden()


def test_filters_move_with_the_width(goto, shop):
    page = goto("shop/customer/")
    button, sheet = page.locator("#changelist-filter-button"), page.get_by_role("dialog", name="Filter")
    italy = page.get_by_label("Italy")
    expect(button).to_be_hidden()
    italy.check()
    page.set_viewport_size({"width": 1279, "height": 800})
    expect(italy).to_be_hidden()
    button.click()
    expect(sheet.get_by_label("Italy")).to_be_checked()
    page.set_viewport_size({"width": 1280, "height": 800})
    expect(sheet).to_be_hidden()
    expect(italy).to_be_checked()
    apply(page)
    assert rows(page) == ["A\nAnn\nAnn@example.com"]


def test_autocomplete_beside_the_list(goto, shop, monkeypatch):
    monkeypatch.setattr(django_admin.site._registry[Order], "list_filter_sheet", False)
    page = goto("shop/order/")
    field = page.locator("#changelist-filter .select2-selection")
    field.click()
    settle(page)
    assert page.locator(".select2-dropdown").bounding_box()["x"] == pytest.approx(
        field.bounding_box()["x"], abs=2
    )
    choose_ann(page)
    apply(page)
    assert rows(page) == ["N1"]


def test_filters_without_scripts(goto, browser):
    page = goto("library/book/")
    context = browser.new_context(
        java_script_enabled=False,
        storage_state=page.context.storage_state(),
        viewport={"width": 390, "height": 800},
    )
    plain = context.new_page()
    plain.goto(page.url)
    expect(plain.locator("#changelist-filter")).to_be_visible()
    expect(plain.locator("#changelist-filter-button")).to_be_hidden()
    context.close()


def test_own_filters_of_a_project(watched, goto, monkeypatch):
    monkeypatch.setattr(django_admin.site._registry[Book], "change_list_template", "library/own_filters.html")
    watched.set_viewport_size({"width": 390, "height": 800})
    page = goto("library/book/")
    expect(page.locator("#changelist-filter-button")).to_be_hidden()
    page.get_by_role("link", name="Only e-books").click()
    expect(page.locator("#result_list > tbody > tr")).to_have_count(1)
