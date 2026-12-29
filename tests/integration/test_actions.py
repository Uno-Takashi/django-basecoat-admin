"""Actions of the theme's own admin class, in all their places."""

import datetime
import re

import pytest
from django import VERSION
from django.contrib import admin as django_admin
from django.contrib.auth.models import Permission
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils.timezone import make_aware
from example.shop.models import Customer, Order, Product

from basecoat_admin.admin import ModelAdmin
from basecoat_admin.decorators import action
from basecoat_admin.enums import ActionVariant
from basecoat_admin.forms import BaseDialogForm

pytestmark = pytest.mark.django_db

ORDERS = "/admin/shop/order/"
FORM = {"X-Basecoat-Dialog": "form"}
VALIDATE = {"X-Basecoat-Dialog": "validate"}


def text(response) -> str:
    return " ".join(response.content.decode().split())


@pytest.fixture
def order():
    customer = Customer.objects.create(name="Hana", email="hana@example.com", joined="2026-01-01")
    placed = make_aware(datetime.datetime(2026, 3, 1))
    return Order.objects.create(number="2026-1", customer=customer, placed=placed)


@pytest.fixture
def sign_in(client, django_user_model):
    """`sign_in("view_order")` gives a client whose user has only these permissions."""

    def sign_in(*codenames):
        user = django_user_model.objects.create_user("clerk", password="x", is_staff=True)
        user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
        client.force_login(user)
        return client

    return sign_in


def form_data(order, **values):
    data = {
        "number": order.number,
        "customer": order.customer.pk,
        "status": order.status,
        "total": "0",
        "placed_0": "2026-03-01",
        "placed_1": "00:00:00",
    }
    for prefix in ("lines", "payments"):
        data |= {f"{prefix}-TOTAL_FORMS": "0", f"{prefix}-INITIAL_FORMS": "0"}
    return data | values


# Where actions are shown


def test_actions_above_the_list(admin, order):
    page = text(admin.get(ORDERS))
    assert re.search(r'<a href="/admin/shop/order/import_orders/" data-action-dialog class="btn"', page)
    assert 'id="actions-list-2-trigger" aria-haspopup="menu"' in page
    assert '<a href="/admin/shop/order/export-to-send/" role="menuitem"' in page
    assert "addlink" in page


def test_actions_in_rows(admin, order):
    page = text(admin.get(ORDERS))
    pay = f'form="basecoat-post" formaction="/admin/shop/order/{order.pk}/mark_paid/" class="btn"'
    assert pay in page
    assert f'<a href="/admin/shop/order/{order.pk}/send/" data-action-dialog role="menuitem"' in page
    assert 'data-variant="destructive"' in page
    assert '<form id="basecoat-post" method="post" hidden>' in page
    row = re.search(r"<tbody>.*?<tr class=.row-sections", page)[0]
    assert row.count("<td") + row.count("<th") == page.split("</thead>")[0].count("<th ")


def test_actions_on_the_form(admin, order):
    page = text(admin.get(f"{ORDERS}{order.pk}/change/"))
    assert f'formaction="/admin/shop/order/{order.pk}/mark_paid/"' in page
    assert f'href="/admin/shop/order/{order.pk}/receipt/" role="menuitem"' in page
    assert 'target="_blank"' in page
    assert '<button type="submit" name="shop_order_save_and_pay" value="1"' in page
    assert "shop_order_save_and_pay" not in text(admin.get(f"{ORDERS}add/"))


def test_popups_have_no_actions(admin, order):
    page = text(admin.get(f"{ORDERS}?_popup=1"))
    assert "import_orders" not in page
    assert "row-actions" not in page


def test_default_buttons_can_be_hidden(admin, order, monkeypatch):
    model_admin = django_admin.site._registry[Order]
    monkeypatch.setattr(model_admin, "actions_list_hide_default", True)
    monkeypatch.setattr(model_admin, "actions_detail_hide_default", True)
    assert "addlink" not in text(admin.get(ORDERS))
    assert "historylink" not in text(admin.get(f"{ORDERS}{order.pk}/change/"))


def test_history_and_back_button_follow_the_settings(admin, order, configure):
    url = f"{ORDERS}{order.pk}/change/"
    page = text(admin.get(url))
    assert "historylink" in page
    assert "back-button" not in page
    configure(SHOW_HISTORY=False, SHOW_BACK_BUTTON=True)
    page = text(admin.get(url))
    assert "historylink" not in page
    assert 'href="/admin/shop/order/" class="btn back-button"' in page


# Permissions


def test_actions_for_those_who_may_add(admin, sign_in, order, monkeypatch):
    """Django's `has_add_permission` takes no object."""
    model_admin = type(django_admin.site._registry[Order])
    for name in ("mark_paid", "save_and_pay"):
        monkeypatch.setattr(getattr(model_admin, name), "allowed_permissions", ["add"], raising=False)
    change = f"{ORDERS}{order.pk}/change/"
    assert "shop_order_save_and_pay" in text(admin.get(change))
    assert admin.post(f"{ORDERS}{order.pk}/mark_paid/").status_code == 302
    order.refresh_from_db()
    assert order.status == Order.Status.PAID
    page = text(sign_in("view_order", "change_order").get(change))
    assert "mark_paid" not in page
    assert "shop_order_save_and_pay" not in page


def test_buttons_next_to_save_are_for_those_who_may_change(sign_in, order, monkeypatch):
    model_admin = type(django_admin.site._registry[Order])
    monkeypatch.setattr(model_admin.save_and_pay, "allowed_permissions", [], raising=False)
    change = f"{ORDERS}{order.pk}/change/"
    assert "shop_order_save_and_pay" not in text(sign_in("view_order").get(change))


def test_actions_without_permission_are_neither_shown_nor_run(sign_in, order):
    client = sign_in("view_order")
    page = text(client.get(ORDERS))
    assert "import_orders" not in page
    assert "row-actions" not in page
    assert "export_csv" in page
    for name in ("mark_paid", "send", "cancel", "refund"):
        assert client.post(f"{ORDERS}{order.pk}/{name}/").status_code == 403
    assert client.get(f"{ORDERS}import_orders/").status_code == 403
    order.refresh_from_db()
    assert order.status == Order.Status.NEW


def test_full_permission_names(sign_in, order):
    client = sign_in("view_order", "refund_order")
    assert "/refund/" in text(client.get(f"{ORDERS}{order.pk}/change/"))
    assert client.post(f"{ORDERS}{order.pk}/refund/").status_code == 302


def test_permission_gets_the_object(admin, order):
    Order.objects.update(status=Order.Status.PAID)
    assert "/mark_paid/" not in text(admin.get(f"{ORDERS}{order.pk}/change/"))
    assert admin.post(f"{ORDERS}{order.pk}/mark_paid/").status_code == 403


def test_actions_need_a_login(client, order):
    response = client.get(f"{ORDERS}export_csv/")
    assert response.status_code == 302
    assert "/admin/login/" in response.url


# Running


def test_plain_action(admin, order):
    response = admin.get(f"{ORDERS}export-to-send/")
    assert response.headers["Content-Type"] == "text/csv"
    assert text(admin.get(f"{ORDERS}export_csv/")) == "number,customer,total 2026-1,Hana,0.00"


def test_post_action(admin, order):
    url = f"{ORDERS}{order.pk}/mark_paid/"
    assert admin.get(url).status_code == 405
    response = admin.post(url, headers={"referer": f"http://testserver{ORDERS}?q=2026"})
    assert response.url == f"http://testserver{ORDERS}?q=2026"
    order.refresh_from_db()
    assert order.status == Order.Status.PAID


@pytest.mark.parametrize("referer", ["", "https://elsewhere.example/"])
def test_without_a_page_to_return_to(admin, order, referer):
    response = admin.post(f"{ORDERS}{order.pk}/mark_paid/", headers={"referer": referer})
    assert response.url == f"{ORDERS}{order.pk}/change/"


def test_post_action_needs_the_csrf_token(admin, order):
    admin.handler.enforce_csrf_checks = True
    assert admin.post(f"{ORDERS}{order.pk}/mark_paid/").status_code == 403


def test_unknown_object(admin, order):
    assert admin.post(f"{ORDERS}999/mark_paid/").status_code == 404
    assert admin.get(f"{ORDERS}nonsense/receipt/").status_code == 404


def test_action_next_to_save(admin, order):
    data = form_data(order, note="Gift", shop_order_save_and_pay="1")
    response = admin.post(f"{ORDERS}{order.pk}/change/", data, follow=True)
    assert "is saved and paid" in text(response)
    order.refresh_from_db()
    assert (order.note, order.status) == ("Gift", Order.Status.PAID)


def test_action_next_to_save_runs_when_saving_locks_the_object(admin, order, monkeypatch):
    model_admin = django_admin.site._registry[Order]
    monkeypatch.setattr(
        model_admin, "has_change_permission", lambda request, obj=None: obj is None or obj.status != "sent"
    )
    monkeypatch.setattr(type(model_admin).save_and_pay, "allowed_permissions", [], raising=False)
    data = form_data(order, status="sent", shop_order_save_and_pay="1")
    response = admin.post(f"{ORDERS}{order.pk}/change/", data, follow=True)
    assert "is saved and paid" in text(response)


def test_action_next_to_save_sees_the_saved_inlines(admin, order, monkeypatch):
    lines = []
    model_admin = django_admin.site._registry[Order]
    monkeypatch.setattr(model_admin, "save_and_pay", lambda request, obj: lines.append(obj.lines.count()))
    pen = Product.objects.create(name="Pen", sku="pen", price=1)
    new = {"product": pen.pk, "quantity": 1, "price": 1, "position": 0, "order": order.pk}
    data = form_data(order, shop_order_save_and_pay="1") | {"lines-TOTAL_FORMS": "1"}
    admin.post(
        f"{ORDERS}{order.pk}/change/", data | {f"lines-0-{name}": value for name, value in new.items()}
    )
    assert lines == [1]


def test_action_next_to_save_without_permission(sign_in, order):
    client = sign_in("view_order", "change_order")
    Order.objects.update(status=Order.Status.SENT)
    data = form_data(order, status="sent", shop_order_save_and_pay="1")
    assert client.post(f"{ORDERS}{order.pk}/change/", data).status_code == 302
    order.refresh_from_db()
    assert order.status == Order.Status.SENT


# Dialogs


def test_dialog(admin, order):
    url = f"{ORDERS}{order.pk}/send/"
    response = admin.get(url, headers=FORM)
    page = text(response)
    assert response.headers["X-Basecoat-Dialog"] == "form"
    assert page.startswith('<dialog class="dialog action-dialog"')
    assert "Send the order" in page
    assert f'action="{url}"' in page

    response = admin.post(url, {"tracking_code": ""}, headers=VALIDATE)
    assert response.headers["X-Basecoat-Dialog"] == "invalid"
    assert "This field is required." in text(response)

    assert admin.post(url, {"tracking_code": "T1"}, headers=VALIDATE).status_code == 204
    order.refresh_from_db()
    assert order.status == Order.Status.NEW

    assert admin.post(url, {"tracking_code": "T1"}).status_code == 302
    order.refresh_from_db()
    assert (order.status, order.tracking_code) == (Order.Status.SENT, "T1")


def test_dialog_as_a_page(admin, order):
    url = f"{ORDERS}{order.pk}/send/"
    page = text(admin.get(url))
    assert "<title>Send the order | " in page
    assert f'href="/admin/shop/order/{order.pk}/change/"' in page
    response = admin.post(url, {"tracking_code": ""})
    assert "<title>Error: Send the order | " in text(response)


def test_after_a_dialog_that_was_a_page(admin, order):
    """The browser then says that it comes from the address of the form, which would only open it again."""
    file = SimpleUploadedFile("orders.csv", b"number\n1\n")
    for url, data, expected in (
        (f"{ORDERS}{order.pk}/send/", {"tracking_code": "T1"}, f"{ORDERS}{order.pk}/change/"),
        (f"{ORDERS}import_orders/", {"file": file}, ORDERS),
    ):
        response = admin.post(url, data, headers={"referer": f"http://testserver{url}"})
        assert response.headers["Location"] == expected


def test_confirmation_without_fields(admin, order):
    url = f"{ORDERS}{order.pk}/cancel/"
    assert "The customer gets a message." in text(admin.get(url, headers=FORM))
    admin.get(url)
    order.refresh_from_db()
    assert order.status == Order.Status.NEW
    admin.post(url)
    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED


def test_an_empty_dialog_still_asks(admin, order, monkeypatch):
    model_admin = django_admin.site._registry[Order]
    monkeypatch.setattr(type(model_admin).cancel, "dialog", {})
    url = f"{ORDERS}{order.pk}/cancel/"
    assert f'href="{url}" data-action-dialog' in text(admin.get(ORDERS + f"{order.pk}/change/"))
    assert "<h2" in text(admin.get(url, headers=FORM))
    order.refresh_from_db()
    assert order.status == Order.Status.NEW


def test_dialog_with_a_file(admin):
    url = f"{ORDERS}import_orders/"
    assert 'enctype="multipart/form-data"' in text(admin.get(url, headers=FORM))
    file = SimpleUploadedFile("orders.csv", b"number\n1\n2\n")
    assert "2 orders read" in text(admin.post(url, {"file": file}, follow=True))


# Definition


class DateForm(BaseDialogForm):
    from django import forms

    day = forms.DateField(widget=django_admin.widgets.AdminDateWidget)
    form_before_template = form_after_template = "shop/note.html"

    def get_before_template_context(self, request, object_id):
        return {"note": f"{request.method} {object_id}"}

    def get_after_template_context(self, request, object_id):
        return {"note": f"after {object_id}"}


def own_admin(**members) -> ModelAdmin:
    return type("OwnAdmin", (ModelAdmin,), members)(Order, django_admin.site)


def test_forms_with_scripts_open_as_a_page(rf, superuser, order):
    @action(dialog={"form_class": DateForm})
    def plan(self, request, form, object_id):
        raise AssertionError

    request = rf.get("/", headers=FORM)
    request.user = superuser
    response = own_admin(actions_detail=["plan"], plan=plan)._run_action(request, "plan", str(order.pk))
    page = text(response.render())
    assert "X-Basecoat-Dialog" not in response.headers
    assert "DateTimeShortcuts.js" in page
    assert (
        page.index(f"Note: GET {order.pk}") < page.index('name="day"') < page.index(f"Note: after {order.pk}")
    )


def test_decorator():
    @action
    def plain(self, request):
        """Does something."""

    assert plain.variant is ActionVariant.DEFAULT
    assert own_admin(plain=plain)._action_spec("plain").title == "Plain"
    assert action(variant="danger")(plain).variant is ActionVariant.DANGER
    with pytest.raises(ValueError, match="loud"):
        action(variant="loud")


@pytest.mark.parametrize("option", ["actions_list", "actions_row", "actions_detail", "actions_submit_line"])
def test_every_place_of_actions_is_checked(option):
    [error] = own_admin(**{option: ["missing"]}).check()
    assert error.id == "basecoat_admin.E010"
    assert f"'{option}' refers to 'missing'" in error.msg


def test_system_checks():
    @action(permissions=["fly", "shop.refund_order"])
    def history(self, request):
        pass

    messages = own_admin(
        actions_list=["missing", {"title": "x", "items": ["history"]}], history=history
    ).check()
    assert {message.id for message in messages} == {
        "basecoat_admin.E010",
        "basecoat_admin.E011",
        "basecoat_admin.E012",
    }


@pytest.mark.parametrize(
    ("option", "url_path", "taken"),
    [
        ("actions_detail", "/delete/", True),
        ("actions_row", "history", True),
        ("actions_list", "add", True),
        ("actions_list", "history", False),
        ("actions_submit_line", "delete", False),
    ],
)
def test_an_address_of_django_cannot_be_taken(option, url_path, taken):
    @action(url_path=url_path)
    def own(self, request, object_id=None):
        pass

    errors = own_admin(**{option: ["own"]}, own=own).check()
    assert [error.id for error in errors] == (["basecoat_admin.E011"] if taken else [])


def test_unknown_icons_of_actions():
    @action(icon="does_not_exist")
    def one(self, request):
        pass

    @action(icon="check")
    def two(self, request):
        pass

    menu = {"title": "More", "icon": "nope", "items": ["two"]}
    messages = own_admin(actions_list=["one", menu], one=one, two=two).check()
    assert [message.id for message in messages] == ["basecoat_admin.W002"] * 2
    assert ["does_not_exist" in messages[0].msg, "nope" in messages[1].msg] == [True, True]


@pytest.mark.parametrize(
    ("options", "reported"),
    [
        ({"actions_list": ["one", {"title": "x", "items": ["two"]}]}, True),
        ({"actions_row": ["one"], "actions_detail": ["two"]}, True),
        ({"actions_row": ["one"], "actions_detail": ["one"]}, False),
        ({"actions_list": ["one"], "actions_detail": ["two"]}, False),
    ],
)
def test_two_actions_with_the_same_address(options, reported):
    @action(url_path="two")
    def one(self, request, object_id=None):
        pass

    def two(self, request, object_id=None):
        pass

    errors = own_admin(**options, one=one, two=two).check()
    assert [error.id for error in errors] == (["basecoat_admin.E015"] if reported else [])


def test_custom_urls():
    def view(request, model_admin):
        pass

    model_admin = own_admin(custom_urls=[("report/", "shop_report", view)])
    assert model_admin.get_urls()[0].name == "shop_report"
    assert model_admin.get_urls()[0].default_args == {"model_admin": model_admin}


def test_actions_without_permissions_need_access_to_the_model(sign_in, order):
    client = sign_in("view_customer")
    assert client.get(ORDERS).status_code == 403
    assert client.get(f"{ORDERS}export-to-send/").status_code == 403
    assert client.get(f"{ORDERS}{order.pk}/receipt/").status_code == 403
    # The answer does not tell which objects exist.
    assert client.get(f"{ORDERS}999/receipt/").status_code == 403


def test_actions_without_permissions_need_access_to_the_object(admin, order, monkeypatch):
    model_admin = django_admin.site._registry[Order]
    monkeypatch.setattr(model_admin, "has_change_permission", lambda request, obj=None: obj is None)
    monkeypatch.setattr(model_admin, "has_view_permission", lambda request, obj=None: obj is None)
    assert admin.get(ORDERS).status_code == 200
    assert admin.get(f"{ORDERS}{order.pk}/receipt/").status_code == 403


@pytest.mark.skipif(VERSION < (6, 1), reason="Actions above forms are new in Django 6.1")
@pytest.mark.parametrize("chosen", ["", "print_label"])
def test_buttons_next_to_save_do_not_run_the_action_above_the_form(admin, order, monkeypatch, chosen):
    from django.contrib.admin import ActionLocation

    @django_admin.action(description="Print a label", location=ActionLocation.CHANGE_FORM)
    def print_label(modeladmin, request, queryset):
        modeladmin.message_user(request, "Printed")

    monkeypatch.setattr(django_admin.site._registry[Order], "actions", [print_label])
    above = {"CHANGE_FORM-action": chosen, "_selected_action": order.pk}
    data = form_data(order, note="Gift", **above)
    page = text(
        admin.post(f"{ORDERS}{order.pk}/change/", data | {"shop_order_save_and_pay": "1"}, follow=True)
    )
    order.refresh_from_db()
    assert (order.note, order.status) == ("Gift", "paid")
    assert "2026-1 is saved and paid." in page
    assert "Printed" not in page
