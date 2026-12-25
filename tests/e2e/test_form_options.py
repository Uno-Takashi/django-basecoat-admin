import datetime
import re

import pytest
from django.contrib import admin as django_admin
from django.utils.timezone import make_aware
from example.shop.models import Customer, Order, Product
from playwright.sync_api import expect


@pytest.fixture
def order(library):
    customer = Customer.objects.create(name="Hana Sato", email="hana@example.com", joined="2026-01-01")
    return Order.objects.create(
        number="2026-1", customer=customer, placed=make_aware(datetime.datetime(2026, 3, 1))
    )


@pytest.fixture
def form(goto, order):
    return goto(f"shop/order/{order.pk}/change/")


def test_conditional_fields(form):
    reason, code = form.locator("#id_cancel_reason"), form.locator("#id_tracking_code")
    expect(reason).to_be_hidden()
    expect(code).to_be_hidden()
    form.get_by_label("Status").select_option("cancelled")
    expect(reason).to_be_visible()
    form.get_by_label("Express").check()
    expect(code).to_be_visible()
    form.get_by_label("Express").uncheck()
    expect(code).to_be_hidden()
    form.get_by_label("Status").select_option("sent")
    expect(code).to_be_visible()
    expect(reason).to_be_hidden()


def test_conditions_with_numbers(goto, library, monkeypatch):
    conditions = {"download": "stock >= 10 && price < 5", "description": "weight != null"}
    monkeypatch.setattr(django_admin.site._registry[Product], "conditional_fields", conditions)
    page = goto("shop/product/add/")
    download, description = page.locator("#id_download"), page.locator("#id_description")
    # Compared as numbers: as texts, "9" would be more than "10". An empty field is neither more nor less.
    for stock, price, shown in (
        ("9", "4", False),
        ("10", "4.5", True),
        ("10", "5", False),
        ("10", "", False),
    ):
        page.locator("#id_stock").fill(stock)
        page.locator("#id_price").fill(price)
        expect(download).to_be_visible(visible=shown)
    expect(description).to_be_hidden()
    page.locator("#id_weight").fill("0")
    expect(description).to_be_visible()


def test_fields_without_an_answer_stay(form, order, superuser):
    from django.contrib.auth.models import Permission

    superuser.is_superuser = False
    superuser.save()
    superuser.user_permissions.set(Permission.objects.filter(codename="view_order"))
    form.reload()
    expect(form.locator(".field-cancel_reason")).to_be_visible()


def test_the_open_tab_is_in_the_address(form):
    form.get_by_role("tab", name="Notes").click()
    expect(form.locator("#id_note")).to_be_visible()
    assert form.url.endswith("#fieldset-tab-2")
    form.reload()
    expect(form.locator("#id_note")).to_be_visible()
    expect(form.locator("#id_due")).to_be_hidden()


def test_the_tab_is_still_open_after_saving(form):
    form.get_by_role("tab", name="Notes").click()
    form.locator("#id_note").fill("Gift")
    form.get_by_role("button", name="Save and continue editing").click()
    expect(form.get_by_text("was changed successfully")).to_be_visible()
    expect(form.locator("#id_note")).to_be_visible()


def test_warning_before_changes_are_lost(form):
    asked = []
    form.on("dialog", lambda dialog: (asked.append(dialog.type), dialog.dismiss()))
    form.get_by_role("link", name="Customers").first.click()
    form.wait_for_url(re.compile("/customer/$"))
    assert not asked
    form.go_back()
    form.get_by_role("tab", name="Notes").click()
    form.locator("#id_note").fill("Gift")
    form.get_by_role("link", name="Customers").first.click()
    form.wait_for_timeout(200)
    assert asked == ["beforeunload"]
    assert "/order/" in form.url
    form.get_by_role("button", name="Save and continue editing").click()
    expect(form.get_by_text("was changed successfully")).to_be_visible()
    assert asked == ["beforeunload"]


def test_a_malformed_fragment_changes_nothing(goto, order):
    page = goto(f"shop/order/{order.pk}/change/#100%")
    expect(page.locator("#id_cancel_reason")).to_be_hidden()
    page.get_by_label("Status").select_option("cancelled")
    expect(page.locator("#id_cancel_reason")).to_be_visible()
