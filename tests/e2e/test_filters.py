import datetime

import pytest
from django.contrib import admin as django_admin
from django.utils.timezone import make_aware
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
    page.locator(".select2-search__field").fill("An")
    page.get_by_role("option", name="Ann").click()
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
