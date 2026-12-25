"""The options for forms of the theme's own admin class."""

import datetime
import html
import json
import re

import pytest
from django import forms
from django.contrib import admin as django_admin
from django.utils.safestring import mark_safe
from django.utils.timezone import make_aware
from example.shop.models import Customer, Order

from basecoat_admin.admin import ModelAdmin

NOTE = "shop/customers_before.html"
NOTE_TEXT = "Customers are created by the shop."


def text(response) -> str:
    return " ".join(response.content.decode().split())


@pytest.fixture
def order(db):
    customer = Customer.objects.create(name="Hana Sato", email="hana@example.com", joined="2026-01-01")
    placed = make_aware(datetime.datetime(2026, 3, 1))
    return Order.objects.create(number="2026-1", customer=customer, placed=placed, note="&lt;b&gt;")


@pytest.fixture
def option(monkeypatch):
    def option(model, **values):
        for name, value in values.items():
            monkeypatch.setattr(django_admin.site._registry[model], name, value)

    return option


@pytest.fixture
def url(order):
    return f"/admin/shop/order/{order.pk}/change/"


def form_data(response, **changes) -> dict:
    form = response.context["adminform"].form
    data = {name: form[name].value() for name in form.fields}
    data |= {"placed_0": "2026-03-01", "placed_1": "00:00", "lines-TOTAL_FORMS": 0, "lines-INITIAL_FORMS": 0}
    data |= {"payments-TOTAL_FORMS": 0, "payments-INITIAL_FORMS": 0, **changes}
    return {name: "" if value is None else value for name, value in data.items()}


# Fieldsets as tabs


def test_tabs(admin, url):
    page = text(admin.get(url))
    tabs = re.findall(r'<button type="button" role="tab" ([^>]*)>([^<]*)</button>', page)
    assert [name for _attrs, name in tabs] == ["Delivery", "Notes"]
    assert ['aria-selected="true"' in attrs for attrs, _name in tabs] == [True, False]
    assert '<div role="tabpanel" id="fieldset-tab-1" aria-labelledby="fieldset-tab-1-button">' in page
    assert '<div role="tabpanel" id="fieldset-tab-2" aria-labelledby="fieldset-tab-2-button" hidden>' in page
    assert 'id="fieldset-0-1-heading" class="fieldset-heading">Delivery</h3>' in page
    # The first fieldset has no such class and stays outside.
    assert page.index('name="number"') < page.index('role="tablist"') < page.index('name="tracking_code"')


def test_the_tab_with_an_error_is_open(admin, url):
    response = admin.post(url, form_data(admin.get(url), handled_by="999"))
    page = text(response)
    assert response.status_code == 200
    assert 'id="fieldset-tab-1" aria-labelledby="fieldset-tab-1-button" hidden>' in page
    assert re.search(r'aria-controls="fieldset-tab-2" aria-selected="true"><svg[^>]*text-destructive', page)


def test_fieldsets_without_tabs(admin, url, option):
    option(Order, fieldsets=[("Table", {"classes": ["table-like"], "fields": ["number"]})])
    page = text(admin.get(url))
    assert "tablist" not in page
    assert 'id="fieldset-0-0-heading" class="fieldset-heading">Table</h2>' in page


def test_a_tab_without_a_name(admin, url, option):
    option(Order, fieldsets=[(None, {"classes": ["tab"], "fields": ["number"]})])
    assert ">General</button>" in text(admin.get(url))


# Conditions


def test_conditions(admin, url):
    page = admin.get(url).content.decode()
    conditions = json.loads(html.unescape(re.search(r'data-conditions="([^"]*)"', page)[1]))
    assert conditions["cancel_reason"] == ["==", ["field", "status"], ["value", "cancelled"]]
    assert set(conditions) == {"cancel_reason", "tracking_code"}


def test_check_of_conditions():
    class Broken(ModelAdmin):
        conditional_fields = {"note": "status = 1"}

    [error] = Broken(Order, django_admin.site).check()
    assert error.id == "basecoat_admin.E013"
    assert "Cannot read the condition 'status = 1': unexpected '='." in error.msg


def test_check_of_the_names_in_conditions():
    class Misspelt(ModelAdmin):
        conditional_fields = {"note": "statsu == 'new' && !express", "nmae": "express", "placed": "express"}

    messages = Misspelt(Order, django_admin.site).check()
    assert [message.id for message in messages] == ["basecoat_admin.W003"] * 2
    assert "refers to 'statsu'" in messages[0].msg
    assert "refers to 'nmae'" in messages[1].msg


def test_conditions_may_name_fields_of_an_own_form():
    class OrderForm(forms.ModelForm):
        gift = forms.BooleanField(required=False)

    class Own(ModelAdmin):
        form = OrderForm
        readonly_fields = ["summary"]
        conditional_fields = {"note": "gift", "summary": "gift"}

        def summary(self, order):
            return "x"

    assert Own(Order, django_admin.site).check() == []


# Other options


def test_attributes_of_the_form(admin, order, url):
    form = re.search(r"<form[^>]*id=\"order_form\"[^>]*>", admin.get(url).content.decode())[0]
    assert "data-warn-unsaved" in form
    assert "data-compressed" not in form
    page = admin.get(f"/admin/shop/customer/{order.customer.pk}/change/").content.decode()
    form = re.search(r"<form[^>]*id=\"customer_form\"[^>]*>", page)[0]
    assert "data-compressed" in form
    assert "data-warn-unsaved" not in form
    assert "data-conditions" not in form


@pytest.mark.parametrize("function", ["html.unescape", html.unescape])
def test_readonly_preprocess_fields(admin, url, option, function):
    option(Order, readonly_fields=["note"], readonly_preprocess_fields={"note": function})
    # What the function returns is escaped again.
    assert '<div class="readonly">&amp;lt;b&amp;gt;</div>' in text(admin.get(url))


def test_readonly_preprocess_fields_with_html(admin, url, option):
    option(
        Order,
        readonly_fields=["note"],
        readonly_preprocess_fields={"note": lambda text: mark_safe("<i>x</i>")},
    )
    assert '<div class="readonly"><i>x</i></div>' in text(admin.get(url))


def test_templates_around_the_form(admin, url, option):
    def position(option_name):
        option(Order, **dict.fromkeys(names, None) | {option_name: NOTE})
        page = text(admin.get(url))
        assert page.count(NOTE_TEXT) == 1
        marks = ['id="order_form"', 'name="number"', 'class="form-footer"', "</form> <div"]
        return [page.index(NOTE_TEXT) > page.index(mark) for mark in marks if mark in page]

    names = [f"change_form_{place}_template" for place in ("before", "after", "outer_before", "outer_after")]
    assert position("change_form_outer_before_template") == [False, False, False]
    assert position("change_form_before_template") == [True, False, False]
    assert position("change_form_after_template") == [True, True, False]
    assert position("change_form_outer_after_template") == [True, True, True, True]


def test_save(admin, order, url):
    admin.post(url, form_data(admin.get(url), note="New", tracking_code="T1"))
    order.refresh_from_db()
    assert (order.note, order.tracking_code) == ("New", "T1")
