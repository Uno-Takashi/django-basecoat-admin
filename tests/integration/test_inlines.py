"""The options of the theme's own inlines."""

import datetime
import re

import pytest
from django.contrib import admin as django_admin
from django.contrib.auth.models import Permission
from django.test import RequestFactory
from django.utils.timezone import make_aware
from example.shop import admin as shop
from example.shop.models import (
    Attachment,
    Customer,
    Delivery,
    Order,
    OrderLine,
    Payment,
    Product,
    Subscription,
)

from basecoat_admin.admin import GenericTabularInline
from basecoat_admin.contrib.inlines.admin import NonrelatedTabularInline

PLACED = make_aware(datetime.datetime(2026, 3, 1))


def text(response) -> str:
    return " ".join(response.content.decode().split())


def group(response, prefix: str) -> str:
    """The HTML of one inline."""
    page = text(response)
    start = page.index(f'id="{prefix}-group"')
    end = page.find('class="js-inline-admin-formset', start)
    return page[start:end] if end > 0 else page[start:]


def form_data(response, **changes) -> dict:
    """What a browser would send for the form and all inlines."""
    forms = [response.context["adminform"].form]
    data = {}
    for inline in response.context["inline_admin_formsets"] + [
        tab["formset"] for tab in response.context.get("inline_tabs") or () if tab["formset"]
    ]:
        forms += [inline.formset.management_form, *inline.formset.forms]
    for form in forms:
        for bound in form:
            value = bound.value()
            widget = bound.field.widget
            if hasattr(widget, "decompress"):
                for number, part in enumerate(widget.decompress(value)):
                    data[f"{bound.html_name}_{number}"] = "" if part is None else str(part)
            elif value is True:
                data[bound.html_name] = "on"
            elif value is not False:
                data[bound.html_name] = "" if value is None else str(value)
    return data | changes


@pytest.fixture
def customer(db):
    return Customer.objects.create(name="Hana Sato", email="hana@example.com", joined="2026-01-01")


@pytest.fixture
def order(customer):
    order = Order.objects.create(number="2026-1", customer=customer, placed=PLACED)
    for position, name in enumerate(("Teapot", "Lamp", "Knife")):
        product = Product.objects.create(name=name, sku=name, price=10)
        OrderLine.objects.create(order=order, product=product, price=10, position=position)
    return order


@pytest.fixture
def order_url(order):
    return f"/admin/shop/order/{order.pk}/change/"


@pytest.fixture
def customer_url(customer):
    return f"/admin/shop/customer/{customer.pk}/change/"


@pytest.fixture
def option(monkeypatch):
    def option(inline, **values):
        for name, value in values.items():
            monkeypatch.setattr(inline, name, value, raising=False)

    return option


def products(order) -> list[str]:
    return [line.product.name for line in order.lines.all()]


# Order


def test_rows_can_be_moved(admin, order_url):
    lines = group(admin.get(order_url), "lines")
    assert 'data-ordering-field="position" data-direction="asc"' in lines
    assert lines.count('class="drag-handle"') == 3
    assert 'aria-label="Move: 1 × Teapot"' in lines
    # The field is added to the others and hidden.
    assert '<input type="hidden" name="lines-0-position" value="0"' in lines
    assert re.search(r'class="column-position[^"]* hidden"', lines)


def test_new_order_is_saved(admin, order, order_url):
    data = form_data(
        admin.get(order_url), **{"lines-0-position": 2, "lines-1-position": 0, "lines-2-position": 1}
    )
    admin.post(order_url, data)
    assert products(order) == ["Lamp", "Knife", "Teapot"]


def test_new_rows_go_to_the_end(admin, order, order_url):
    pens = [Product.objects.create(name=name, sku=name, price=1) for name in ("Pen", "Ink")]
    new = {"lines-TOTAL_FORMS": 5}
    for number, product in enumerate(pens, 3):
        new |= {
            f"lines-{number}-product": product.pk,
            f"lines-{number}-quantity": 1,
            f"lines-{number}-price": 1,
        }
        new |= {f"lines-{number}-position": 0, f"lines-{number}-order": order.pk}
    admin.post(order_url, form_data(admin.get(order_url), **new))
    assert products(order) == ["Teapot", "Lamp", "Knife", "Pen", "Ink"]
    assert [line.position for line in order.lines.all()] == [0, 1, 2, 3, 4]


class LinesWithoutKey(NonrelatedTabularInline):
    model = OrderLine
    fields = ["product", "quantity", "price"]
    ordering_field = "position"

    def get_form_queryset(self, order):
        return OrderLine.objects.filter(order=order)

    def save_new_instance(self, order, line):
        line.order = order


@pytest.mark.parametrize(
    ("inline", "prefix"), [(shop.OrderLineInline, "lines"), (LinesWithoutKey, "shop-orderline")]
)
def test_new_rows_go_to_the_end_for_those_who_may_only_add(
    client, django_user_model, order, order_url, monkeypatch, inline, prefix
):
    monkeypatch.setattr(django_admin.site._registry[Order], "inlines", [inline])
    user = django_user_model.objects.create_user("clerk", password="x", is_staff=True)
    codenames = ("view_order", "change_order", "add_orderline")
    user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
    client.force_login(user)
    pen = Product.objects.create(name="Pen", sku="pen", price=1)
    new = {"product": pen.pk, "quantity": 1, "price": 1, "position": 0, "order": order.pk}
    data = {f"{prefix}-TOTAL_FORMS": 1} | {f"{prefix}-0-{name}": value for name, value in new.items()}
    client.post(order_url, form_data(client.get(order_url), **data))
    assert products(order) == ["Teapot", "Lamp", "Knife", "Pen"]


def test_new_rows_of_a_generic_inline_come_after_those_of_the_same_object(rf, superuser, order):
    class Sorted(GenericTabularInline):
        model = Attachment
        ordering_field = "object_id"

    request = rf.get("/")
    request.user = superuser
    products = Product.objects.order_by("pk")
    for product in products:
        Attachment.objects.create(title=product.name, target=product)
    formset = Sorted(Product, django_admin.site).get_formset(request, products[0])
    hidden = formset(instance=products[0], queryset=Attachment.objects.none())
    assert [attachment.title for attachment in hidden._siblings()] == ["Teapot"]


def test_the_position_of_a_new_row_comes_from_the_database_of_the_inline(rf, superuser, order):
    request = rf.get("/")
    request.user = superuser
    formset = shop.OrderLineInline(Order, django_admin.site).get_formset(request, order)
    assert formset(instance=order, queryset=OrderLine.objects.using("other"))._siblings().db == "other"


def test_a_new_row_keeps_the_position_that_it_was_given(admin, order, order_url):
    pen = Product.objects.create(name="Pen", sku="pen", price=1)
    new = {"product": pen.pk, "quantity": 1, "price": 1, "position": 7, "order": order.pk}
    data = {"lines-TOTAL_FORMS": 4} | {f"lines-3-{name}": value for name, value in new.items()}
    admin.post(order_url, form_data(admin.get(order_url), **data))
    assert order.lines.get(product=pen).position == 7


def test_save_as_new_keeps_the_positions(admin, order, order_url, monkeypatch):
    monkeypatch.setattr(django_admin.site._registry[Order], "save_as", True)
    for line, position in zip(order.lines.all(), (0, 0, 10), strict=True):
        line.position = position
        line.save()
    admin.post(order_url, form_data(admin.get(order_url), number="copy", _saveasnew="1"))
    copy = Order.objects.get(number="copy")
    assert [(line.product.name, line.position) for line in copy.lines.all()] == [
        ("Teapot", 0),
        ("Lamp", 0),
        ("Knife", 10),
    ]


def test_an_empty_new_row_is_still_ignored(admin, order, order_url):
    data = form_data(
        admin.get(order_url), **{"lines-TOTAL_FORMS": 4, "lines-3-position": 0, "lines-3-quantity": 1}
    )
    assert admin.post(order_url, data).status_code == 302
    assert len(products(order)) == 3


def test_other_order_or_no_permission(admin, client, order_url, option, django_user_model):
    option(shop.OrderLineInline, ordering=["-position"])
    assert 'data-direction="desc"' in group(admin.get(order_url), "lines")
    option(shop.OrderLineInline, ordering=["price"])
    assert "data-ordering-field" not in group(admin.get(order_url), "lines")
    option(shop.OrderLineInline, ordering=None)
    reader = django_user_model.objects.create_user("reader", is_staff=True)
    codenames = ["change_order", "view_orderline"]
    reader.user_permissions.set(Permission.objects.filter(codename__in=codenames))
    client.force_login(reader)
    assert "drag-handle" not in text(client.get(order_url))


def test_ordering_field_in_fieldsets(rf: RequestFactory, option, admin, superuser):
    fieldsets = [("One", {"fields": ["product"]}), ("Two", {"fields": ["price"]})]
    option(shop.OrderLineInline, fieldsets=fieldsets, fields=None)
    request = rf.get("/")
    request.user = superuser
    inline = shop.OrderLineInline(Order, django_admin.site)
    assert inline.get_fieldsets(request)[1] == ("Two", {"fields": ["price", "position"]})
    assert fieldsets[1] == ("Two", {"fields": ["price"]})


# Titles and counters


def test_title_of_rows(admin, order_url, option):
    assert '<span class="sr-only">1 × Teapot</span>' in group(admin.get(order_url), "lines")
    option(shop.OrderLineInline, show_title=True)
    assert "<span>1 × Teapot</span>" in group(admin.get(order_url), "lines")


def test_counter(admin, customer, customer_url, option):
    prefix = "shop-subscription"
    assert '<span class="badge" data-variant="secondary">0</span>' in group(admin.get(customer_url), prefix)
    Subscription.objects.create(email=customer.email, newsletter="Offers", since=customer.joined)
    assert '<span class="badge" data-variant="secondary">1</span>' in group(admin.get(customer_url), prefix)
    option(
        shop.SubscriptionInline,
        get_count=lambda self, request, obj: f"{obj.name[0]}!",
        get_count_variant=lambda self, request, obj: "danger",
    )
    assert '<span class="badge" data-variant="destructive">H!</span>' in group(
        admin.get(customer_url), prefix
    )
    # There is nothing to count yet.
    assert 'class="badge"' not in group(admin.get("/admin/shop/customer/add/"), prefix)


# Tabs


def tabs(response) -> list[tuple[str, bool]]:
    found = re.findall(
        r'<button type="button" role="tab" id="form-tab([^"]*)-button"([^>]*)>', text(response)
    )
    return [(name, 'aria-selected="true"' in attrs) for name, attrs in found]


def test_inline_as_tab(admin, customer_url):
    response = admin.get(customer_url)
    page = text(response)
    assert tabs(response) == [("", True), ("-orders", False)]
    assert (
        '<div role="tabpanel" id="form-tab-orders" aria-labelledby="form-tab-orders-button" hidden>' in page
    )
    general, orders = page.index('id="form-tab"'), page.index('id="form-tab-orders"')
    assert general < page.index('id="shop-subscription-group"') < orders < page.index('id="orders-group"')
    assert page.index('id="orders-group"') < page.index('class="form-footer"')
    assert page.count('id="orders-group"') == 1


def test_the_tab_with_an_error_is_open(admin, order, customer_url):
    response = admin.post(customer_url, form_data(admin.get(customer_url), **{"orders-0-total": "x"}))
    assert tabs(response) == [("", False), ("-orders", True)]
    response = admin.post(customer_url, form_data(admin.get(customer_url), name=""))
    assert tabs(response) == [("", True), ("-orders", False)]


def test_no_tabs(admin, order_url):
    assert tabs(admin.get(order_url)) == []


# Pages


@pytest.fixture
def orders(customer):
    """Twelve orders. The newest comes first."""
    return [
        Order.objects.create(number=str(n), customer=customer, placed=PLACED - datetime.timedelta(days=n))
        for n in range(12)
    ]


def shown(response) -> list[str]:
    [tab] = [tab["formset"] for tab in response.context["inline_tabs"] if tab["formset"]]
    return [form.instance.number for form in tab.formset.initial_forms]


def test_pages(admin, orders, customer_url):
    response = admin.get(customer_url)
    assert shown(response) == ["0", "1", "2", "3", "4"]
    page = group(response, "orders")
    assert '<span class="paginator-count">12 orders</span>' in page
    assert re.findall(r'<a href="([^"]*)"[^>]*>(\d)</a>', page) == [
        (f"?orders-page={number}#form-tab-orders", f"{number}") for number in range(1, 4)
    ]
    assert '<span class="badge" data-variant="secondary">12</span>' in text(response)
    response = admin.get(customer_url + "?orders-page=3&_changelist_filters=vip%3D1")
    assert shown(response) == ["10", "11"]
    assert "?orders-page=2&amp;_changelist_filters=vip%3D1#form-tab-orders" in group(response, "orders")
    assert shown(admin.get(customer_url + "?orders-page=99")) == ["10", "11"]
    assert shown(admin.get(customer_url + "?orders-page=x")) == ["0", "1", "2", "3", "4"]


def test_no_pages_for_a_few_objects(admin, order, customer_url):
    assert "inline-paginator" not in text(admin.get(customer_url))
    assert "inline-paginator" not in text(admin.get("/admin/shop/customer/add/"))


def test_saving_a_page_leaves_the_others(admin, orders, customer, customer_url):
    url = customer_url + "?orders-page=2"
    data = form_data(admin.get(url), **{"orders-0-total": "7", "orders-4-total": "8", "_continue": "1"})
    # In the meantime a new order moves the pages.
    Order.objects.create(number="new", customer=customer, placed=PLACED + datetime.timedelta(days=1))
    response = admin.post(url, data)
    assert response.status_code == 302
    assert response["Location"] == url
    totals = {order.number: int(order.total) for order in Order.objects.all()}
    assert {number for number, total in totals.items() if total} == {"5", "9"}
    assert (totals["5"], totals["9"], len(totals)) == (7, 8, 13)


def test_an_error_on_a_page(admin, orders, customer_url):
    url = customer_url + "?orders-page=2"
    response = admin.post(url, form_data(admin.get(url), **{"orders-1-total": "x"}))
    assert shown(response) == ["5", "6", "7", "8", "9"]
    assert 'aria-current="page">2</a>' in group(response, "orders")


@pytest.mark.parametrize("key", ["x", "", "999999"])
def test_forged_keys(admin, orders, customer, customer_url, key):
    stranger = Customer.objects.create(name="B", email="b@example.com", joined="2026-01-01")
    foreign = Order.objects.create(number="foreign", customer=stranger, placed=PLACED)
    data = form_data(admin.get(customer_url), **{"orders-0-id": key, "orders-1-id": foreign.pk})
    response = admin.post(customer_url, data | {"orders-1-total": "9"})
    assert response.status_code == 200
    foreign.refresh_from_db()
    assert foreign.total == 0


def test_new_rows_go_behind_the_last_page(admin, order, order_url, option):
    option(shop.OrderLineInline, per_page=2)
    pen = Product.objects.create(name="Pen", sku="pen", price=1)
    new = {"lines-TOTAL_FORMS": 3, "lines-2-product": pen.pk, "lines-2-quantity": 1, "lines-2-price": 1}
    response = admin.get(order_url)
    assert "#lines-group" in group(response, "lines")
    admin.post(order_url, form_data(response, **new, **{"lines-2-position": 0, "lines-2-order": order.pk}))
    assert products(order) == ["Teapot", "Lamp", "Knife", "Pen"]


# Stacked objects that fold


def test_objects_are_folded(admin, customer, customer_url):
    Subscription.objects.create(email=customer.email, newsletter="Offers", since=customer.joined)
    response = admin.get(customer_url)
    page = group(response, "shop-subscription")
    # One object, and the row that new ones are copied from
    assert re.findall(r'class="fold" aria-expanded="(\w+)"', page) == ["false", "true"]
    assert len(re.findall(r'class="inline-fields" hidden', page)) == 1
    data = form_data(response, **{"shop-subscription-0-newsletter": ""})
    page = group(admin.post(customer_url, data), "shop-subscription")
    assert re.findall(r'class="fold" aria-expanded="(\w+)"', page) == ["true", "true"]


# Without a foreign key


@pytest.fixture
def subscriptions(customer):
    for email in (customer.email, "other@example.com"):
        for name in ("Offers", "Events"):
            Subscription.objects.create(email=email, newsletter=name, since="2026-01-01")
    return Subscription.objects.filter(email=customer.email)


def names(queryset) -> list[str]:
    return sorted(queryset.values_list("newsletter", flat=True))


def new_subscription(number: int, total: int, name: str = "New books") -> dict:
    prefix = "shop-subscription"
    values = {"newsletter": name, "frequency": "weekly", "since": "2026-02-02"}
    return {f"{prefix}-TOTAL_FORMS": total} | {
        f"{prefix}-{number}-{key}": value for key, value in values.items()
    }


def test_nonrelated_objects(admin, subscriptions, customer_url):
    page = group(admin.get(customer_url), "shop-subscription")
    assert page.count('class="inline-related has_original"') == 2
    data = form_data(
        admin.get(customer_url), **new_subscription(2, 3), **{"shop-subscription-0-newsletter": "Fairs"}
    )
    assert admin.post(customer_url, data).status_code == 302
    assert names(subscriptions.all()) == ["Fairs", "New books", "Offers"]
    assert names(Subscription.objects.exclude(email="hana@example.com")) == ["Events", "Offers"]


def test_nonrelated_objects_of_a_new_parent(admin):
    url = "/admin/shop/customer/add/"
    data = form_data(admin.get(url), name="Bo", email="bo@example.com", joined="2026-02-02")
    admin.post(url, data | new_subscription(0, 1))
    assert names(Subscription.objects.filter(email="bo@example.com")) == ["New books"]


def test_delete_nonrelated_objects(admin, subscriptions, customer_url):
    protected = subscriptions[0]
    Delivery.objects.create(subscription=protected, issue=4)
    data = form_data(admin.get(customer_url))
    response = admin.post(customer_url, data | {"shop-subscription-0-DELETE": "on"})
    assert response.status_code == 200
    message = (
        f"Deleting subscription {protected} would require deleting the following protected related objects"
    )
    assert f"{message}: delivery Issue 4" in text(response)
    assert admin.post(customer_url, data | {"shop-subscription-1-DELETE": "on"}).status_code == 302
    assert list(subscriptions.all()) == [protected]


def test_save_as_new_copies_nonrelated_objects(admin, subscriptions, customer_url, monkeypatch):
    monkeypatch.setattr(django_admin.site._registry[Customer], "save_as", True)
    data = form_data(admin.get(customer_url), email="copy@example.com", _saveasnew="1")
    assert admin.post(customer_url, data).status_code == 302
    assert names(Subscription.objects.filter(email="copy@example.com")) == ["Events", "Offers"]
    assert names(subscriptions.all()) == ["Events", "Offers"]


def test_permissions_of_nonrelated_inlines(client, subscriptions, customer_url, django_user_model):
    user = django_user_model.objects.create_user("clerk", is_staff=True)
    client.force_login(user)

    def allow(*codenames):
        codenames = {"change_customer", *codenames}
        user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
        return client.get(customer_url)

    assert "shop-subscription-group" not in text(allow())
    assert "has_original" not in group(allow("add_subscription"), "shop-subscription")
    response = allow("view_subscription")
    assert group(response, "shop-subscription").count("has_original") == 2
    assert 'name="shop-subscription-0-newsletter"' not in text(response)
    # What the page does not offer is not saved either: new objects, deleting, and then changes.
    forged = {"shop-subscription-0-DELETE": "on"}
    data = form_data(allow("change_subscription"), **new_subscription(2, 3))
    client.post(customer_url, data | forged)
    assert names(subscriptions.all()) == ["Events", "Offers"]
    allow("view_subscription", "add_subscription")
    client.post(customer_url, data | {"shop-subscription-0-newsletter": "Forged"})
    assert names(subscriptions.all()) == ["Events", "New books", "Offers"]


def test_a_nonrelated_inline_without_fields(admin, subscriptions, customer_url, option):
    option(shop.SubscriptionInline, fields=None)
    response = admin.get(customer_url)
    for name in ("email", "newsletter", "frequency", "since"):
        assert f'name="shop-subscription-0-{name}"' in text(response)
    changes = {"shop-subscription-0-newsletter": "Fairs", "shop-subscription-2-email": "x@example.com"}
    assert (
        admin.post(customer_url, form_data(response, **new_subscription(2, 3), **changes)).status_code == 302
    )
    assert names(subscriptions.all()) == ["Fairs", "New books", "Offers"]


# Other kinds


def test_generic_inline(admin, order):
    product = Product.objects.first()
    url = f"/admin/shop/product/{product.pk}/change/"
    prefix = "shop-attachment-content_type-object_id"
    new = {
        f"{prefix}-TOTAL_FORMS": 1,
        f"{prefix}-0-title": "Manual",
        f"{prefix}-0-link": "https://example.com/m",
    }
    assert admin.post(url, form_data(admin.get(url), **new)).status_code == 302
    assert Attachment.objects.get().target == product
    assert '<span class="sr-only">Manual</span>' in group(admin.get(url), prefix)


def test_djangos_own_inlines_still_work(admin, order, order_url):
    Payment.objects.create(order=order, method="Card", amount=3, paid=PLACED)
    payments = group(admin.get(order_url), "payments")
    assert "<span>Card, 3" in payments
    assert "drag-handle" not in payments
    assert 'class="badge"' not in payments


def test_readonly_preprocess_fields(admin, order_url, option):
    option(
        shop.OrderLineInline,
        readonly_fields=["quantity"],
        readonly_preprocess_fields={"quantity": lambda x: f"{x} pcs"},
    )
    assert '<div class="readonly">1 pcs</div>' in group(admin.get(order_url), "lines")
