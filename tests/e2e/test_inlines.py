import datetime

import pytest
from django.utils.timezone import make_aware
from example.shop.admin import OrderLineInline
from example.shop.models import Customer, Order, OrderLine, Product, Subscription
from playwright.sync_api import expect


@pytest.fixture
def customer(library):
    customer = Customer.objects.create(name="Hana Sato", email="hana@example.com", joined="2026-01-01")
    for number in range(12):
        placed = make_aware(datetime.datetime(2026, 3, 1)) - datetime.timedelta(days=number)
        Order.objects.create(number=f"2026-{number}", customer=customer, placed=placed)
    Subscription.objects.create(email=customer.email, newsletter="Offers", since="2026-01-01")
    return customer


@pytest.fixture
def order(customer):
    order = customer.orders.first()
    for position, name in enumerate(("Teapot", "Lamp", "Knife")):
        product = Product.objects.create(name=name, sku=name, price=10)
        OrderLine.objects.create(order=order, product=product, price=10, position=position)
    return order


def products(order) -> list[str]:
    return [line.product.name for line in order.lines.all()]


def test_order_of_rows(goto, order):
    page = goto(f"shop/order/{order.pk}/change/")
    page.get_by_role("button", name="Move: 1 × Knife").press("ArrowUp")
    expect(page.get_by_role("button", name="Move: 1 × Knife")).to_be_focused()
    handle = page.get_by_role("button", name="Move: 1 × Teapot")
    handle.scroll_into_view_if_needed()
    start = handle.bounding_box()
    page.mouse.move(start["x"] + 5, start["y"] + 5)
    page.mouse.down()
    page.mouse.move(start["x"] + 5, start["y"] + 300, steps=6)
    page.mouse.up()
    page.get_by_role("button", name="Save and continue editing").click()
    expect(page.get_by_text("was changed successfully")).to_be_visible()
    assert products(order) == ["Knife", "Lamp", "Teapot"]


def test_rows_of_a_page_exchange_their_numbers(goto, order, monkeypatch):
    monkeypatch.setattr(OrderLineInline, "per_page", 2)
    pen = Product.objects.create(name="Pen", sku="pen", price=1)
    OrderLine.objects.create(order=order, product=pen, price=1, position=3)
    for line in order.lines.all():
        line.position = 10 + line.position * 10
        line.save()
    page = goto(f"shop/order/{order.pk}/change/?lines-page=2")
    page.get_by_role("button", name="Move: 1 × Pen").press("ArrowUp")
    page.get_by_role("button", name="Save and continue editing").click()
    expect(page.get_by_text("was changed successfully")).to_be_visible()
    lines = [(line.product.name, line.position) for line in order.lines.all()]
    assert lines == [("Teapot", 10), ("Lamp", 20), ("Pen", 30), ("Knife", 40)]


def test_order_after_a_mistake(goto, order):
    page = goto(f"shop/order/{order.pk}/change/")
    page.get_by_role("button", name="Move: 1 × Knife").press("ArrowUp")
    page.locator("#id_number").fill("")
    page.get_by_role("button", name="Save and continue editing").click()
    expect(page.locator(".errornote")).to_be_visible()
    values = page.locator("#lines-group tr.has_original select").evaluate_all(
        "selects => selects.map((select) => select.selectedOptions[0].text)"
    )
    assert values == ["Teapot", "Knife", "Lamp"]


def test_a_new_row_goes_to_the_end(goto, order):
    Product.objects.create(name="Pen", sku="pen", price=1)
    page = goto(f"shop/order/{order.pk}/change/")
    lines = page.locator("#lines-group")
    lines.locator(".add-row a").click()
    row = lines.locator("tr.form-row:not(.empty-form)").last
    expect(row.locator(".drag-handle")).to_have_count(0)
    row.locator(".select2-selection").click()
    page.locator(".select2-results__option", has_text="Pen").click()
    row.locator("input[name$=price]").fill("1")
    page.get_by_role("button", name="Save and continue editing").click()
    expect(page.get_by_text("was changed successfully")).to_be_visible()
    assert products(order) == ["Teapot", "Lamp", "Knife", "Pen"]


def test_pages_in_a_tab(goto, customer):
    page = goto(f"shop/customer/{customer.pk}/change/")
    orders = page.locator("#orders-group")
    expect(orders).to_be_hidden()
    page.get_by_role("tab", name="Orders").click()
    expect(orders).to_be_visible()
    expect(page.get_by_label("Name")).to_be_hidden()
    orders.get_by_role("link", name="3", exact=True).click()
    expect(orders.locator("tr.has_original")).to_have_count(2)
    expect(orders).to_be_visible()
    orders.locator("input[name=orders-1-total]").fill("12")
    page.get_by_role("button", name="Save and continue editing").click()
    expect(page.get_by_text("was changed successfully")).to_be_visible()
    # The same tab and the same page
    expect(orders.locator("tr.has_original")).to_have_count(2)
    expect(orders.locator("input[name=orders-1-total]")).to_have_value("12.00")
    assert customer.orders.get(number="2026-11").total == 12


def test_folded_objects(goto, customer):
    page = goto(f"shop/customer/{customer.pk}/change/")
    group = page.locator("#shop-subscription-group")
    fold = group.get_by_role("button", name="Subscription Offers")
    newsletter = group.locator("#id_shop-subscription-0-newsletter")
    expect(newsletter).to_be_hidden()
    fold.click()
    expect(newsletter).to_be_visible()
    expect(fold).to_have_attribute("aria-expanded", "true")
    fold.press("Enter")
    expect(newsletter).to_be_hidden()
    group.locator(".add-row a").click()
    expect(group.locator("#id_shop-subscription-1-newsletter")).to_be_visible()
    group.locator(".inline-deletelink").click()
    expect(group.locator(".inline-related:not(.empty-form)")).to_have_count(1)


def test_everything_is_visible_without_scripts(goto, customer, browser):
    page = goto(f"shop/customer/{customer.pk}/change/")
    context = browser.new_context(java_script_enabled=False, storage_state=page.context.storage_state())
    plain = context.new_page()
    plain.goto(page.url)
    expect(plain.locator("#id_shop-subscription-0-newsletter")).to_be_visible()
    expect(plain.locator("#orders-group")).to_be_visible()
    context.close()
