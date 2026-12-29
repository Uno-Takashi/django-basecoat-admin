import datetime
import re

import pytest
from django import VERSION, forms
from django.contrib import admin as django_admin
from django.core.files.base import ContentFile
from django.utils.timezone import make_aware
from example.library.models import Book
from example.shop.models import Customer, Order, Product
from playwright.sync_api import expect

from basecoat_admin.widgets import AdminColorInputWidget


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


class BookForm(forms.ModelForm):
    signed = forms.NullBooleanField(required=False)


def test_conditions_with_every_kind_of_field(goto, library, monkeypatch, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    library.cover.save("cover.txt", ContentFile(b"x"))
    conditions = {
        "title": "genres",
        "slug": "genres && title",
        "price": "cover",
        "summary": "signed",
        "published": "signed == null || signed == true",
    }
    options = {
        "conditional_fields": conditions,
        "form": BookForm,
        "fieldsets": [(None, {"fields": [*conditions, "genres", "cover", "signed"]})],
        "prepopulated_fields": {},
    }
    for name, value in options.items():
        monkeypatch.setattr(django_admin.site._registry[Book], name, value, raising=False)
    page = goto(f"library/book/{library.pk}/change/")

    def shown():
        return [name for name in conditions if page.locator(f"#id_{name}").is_visible()]

    assert shown() == ["price", "published"]
    page.locator("#id_genres_from").select_option(label="Romance")
    page.locator("#id_genres_add, #id_genres_add_link").first.click()
    expect(page.locator("#id_slug")).to_be_visible()
    assert shown() == ["title", "slug", "price", "published"]
    page.locator("#id_genres_to").select_option(label="Romance")
    page.locator("#id_genres_remove, #id_genres_remove_link").first.click()
    expect(page.locator("#id_title")).to_be_hidden()
    page.get_by_label("Clear").check()
    page.locator("#id_signed").select_option("true")
    assert shown() == ["summary", "published"]
    page.locator("#id_signed").select_option("false")
    assert shown() == []


TAGS = [(7, "Seven")]
GENDERS = [("unknown", "Unknown"), ("male", "Male"), ("female", "Female")]


class ManyFieldsForm(forms.ModelForm):
    photo = forms.FileField(required=False, widget=forms.FileInput)
    gender = forms.ChoiceField(choices=GENDERS, required=False)
    tags = forms.MultipleChoiceField(choices=TAGS, required=False, widget=forms.CheckboxSelectMultiple)
    main = forms.ChoiceField(choices=TAGS, required=False, widget=forms.RadioSelect)
    agreed = forms.TypedChoiceField(choices=[("", "-"), (True, "Yes"), (False, "No")], required=False)
    color = forms.CharField(required=False, widget=AdminColorInputWidget)
    sure = forms.TypedChoiceField(choices=[(1, "Yes"), (0, "No")], required=False, widget=forms.RadioSelect)


@pytest.mark.parametrize(
    ("condition", "act"),
    [
        ("photo", lambda page: page.locator("[name=photo]").set_input_files(__file__)),
        ("gender == 'male'", lambda page: page.locator("[name=gender]").select_option("male")),
        ("tags == 7", lambda page: page.locator("[name=tags]").check()),
        ("main == 7", lambda page: page.locator("[name=main]").check()),
        ("agreed == true", lambda page: page.locator("[name=agreed]").select_option("True")),
        ("agreed == 'True'", lambda page: page.locator("[name=agreed]").select_option("True")),
        ("sure == true", lambda page: page.locator("[name=sure][value='1']").check()),
        ("false == sure", lambda page: page.locator("[name=sure][value='0']").check()),
        ("'True' == agreed", lambda page: page.locator("[name=agreed]").select_option("True")),
        ("agreed == false", lambda page: page.locator("[name=agreed]").select_option("False")),
        ("color", lambda page: page.get_by_label("No colour").uncheck()),
    ],
)
def test_conditions_with_unusual_fields(goto, library, monkeypatch, condition, act):
    names = ["photo", "gender", "tags", "main", "agreed", "color", "sure"]
    options = {
        "conditional_fields": {"summary": condition},
        "form": ManyFieldsForm,
        "fieldsets": [(None, {"fields": ["title", "summary", *names]})],
        "prepopulated_fields": {},
    }
    for name, value in options.items():
        monkeypatch.setattr(django_admin.site._registry[Book], name, value, raising=False)
    page = goto(f"library/book/{library.pk}/change/")
    expect(page.locator("#id_summary")).to_be_hidden()
    act(page)
    expect(page.locator("#id_summary")).to_be_visible()


def test_a_box_whose_value_comes_from_the_address(goto, order, monkeypatch):
    conditions = {"cancel_reason": "express == true", "tracking_code": "express == false"}
    monkeypatch.setattr(django_admin.site._registry[Order], "conditional_fields", conditions)
    page = goto("shop/order/add/?express=1")
    expect(page.locator("#id_cancel_reason")).to_be_visible()
    expect(page.locator("#id_tracking_code")).to_be_hidden()
    page.locator("#id_express").uncheck()
    expect(page.locator("#id_cancel_reason")).to_be_hidden()
    expect(page.locator("#id_tracking_code")).to_be_visible()


def test_a_condition_with_date_and_time(goto, order, monkeypatch):
    monkeypatch.setattr(django_admin.site._registry[Order], "conditional_fields", {"cancel_reason": "placed"})
    page = goto(f"shop/order/{order.pk}/change/")
    reason = page.locator("#id_cancel_reason")
    expect(reason).to_be_visible()
    for index in (0, 1):
        page.locator(f"#id_placed_{index}").fill("")
    expect(reason).to_be_hidden()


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
    with form.expect_event("dialog"):
        form.get_by_role("link", name="Customers").first.click(no_wait_after=True)
    assert asked == ["beforeunload"]
    assert "/order/" in form.url
    form.get_by_role("button", name="Save and continue editing").click()
    expect(form.get_by_text("was changed successfully")).to_be_visible()
    assert asked == ["beforeunload"]


def test_the_warning_while_the_page_loads(form, order):
    """`load` can be late, for example because of a slow script."""
    asked, held = [], []
    form.on("dialog", lambda dialog: (asked.append(dialog.type), dialog.dismiss()))
    form.route("**/change_form.js", held.append)
    address = form.url
    form.goto(address, wait_until="domcontentloaded")
    form.get_by_role("link", name="Customers").first.click(no_wait_after=True)
    form.wait_for_url(re.compile("/customer/$"))
    assert not asked
    form.goto(address, wait_until="domcontentloaded")
    form.get_by_label("Number").press_sequentially("7")
    form.wait_for_timeout(100)
    held[-1].continue_()
    form.wait_for_load_state("load")
    with form.expect_event("dialog"):
        form.get_by_role("link", name="Customers").first.click(no_wait_after=True)
    assert asked == ["beforeunload"]


@pytest.mark.skipif(VERSION < (6, 1), reason="Actions above forms are new in Django 6.1")
def test_warning_before_an_action_loses_changes(goto, order, monkeypatch):
    from django.contrib.admin import ActionLocation

    @django_admin.action(description="Print a label", location=ActionLocation.CHANGE_FORM)
    def print_label(modeladmin, request, queryset):
        modeladmin.message_user(request, "Printed")

    monkeypatch.setattr(django_admin.site._registry[Order], "actions", [print_label])
    asked = []
    page = goto(f"shop/order/{order.pk}/change/")
    page.on("dialog", lambda dialog: (asked.append(dialog.type), dialog.dismiss()))
    page.locator(".actions select").select_option("print_label")
    page.get_by_role("button", name="Run").click()
    expect(page.get_by_text("Printed")).to_be_visible()
    page.wait_for_load_state()
    assert not asked
    page.get_by_label("Number").fill("2026-9")
    page.locator(".actions select").select_option("print_label")
    with page.expect_event("dialog"):
        page.get_by_role("button", name="Run").click(no_wait_after=True)
    assert asked == ["beforeunload"]
    expect(page.get_by_label("Number")).to_have_value("2026-9")


def test_keys_of_the_browser_do_not_switch_tabs(form):
    tab = form.get_by_role("tab", name="Notes")
    tab.click()
    for modifier in ("Alt", "Control", "Meta"):
        tab.dispatch_event(
            "keydown", {"key": "ArrowLeft", f"{modifier.lower().replace('control', 'ctrl')}Key": True}
        )
    expect(tab).to_have_attribute("aria-selected", "true")
    tab.press("ArrowLeft")
    expect(tab).to_have_attribute("aria-selected", "false")


def test_a_malformed_fragment_changes_nothing(goto, order):
    page = goto(f"shop/order/{order.pk}/change/#100%")
    expect(page.locator("#id_cancel_reason")).to_be_hidden()
    page.get_by_label("Status").select_option("cancelled")
    expect(page.locator("#id_cancel_reason")).to_be_visible()
