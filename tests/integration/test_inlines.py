"""The options of the theme's own inlines."""

import datetime
import re
import time

import pytest
from django import VERSION
from django.contrib import admin as django_admin
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db.models import NOT_PROVIDED, Value
from django.db.models.expressions import DatabaseDefault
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

from basecoat_admin.admin import GenericTabularInline, TabularInline
from basecoat_admin.admin.inlines import OrderedFormSetMixin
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


def test_a_new_row_after_the_largest_number(admin, order, order_url):
    largest = OrderLine._meta.get_field("position").validators[-1].limit_value
    OrderLine.objects.filter(order=order).update(position=largest)
    data = form_data(admin.get(order_url)) | {"lines-TOTAL_FORMS": "4"}
    data |= {"lines-3-product": Product.objects.first().pk, "lines-3-quantity": "1", "lines-3-price": "1"}
    data["lines-3-position"] = "0"
    response = admin.post(order_url, data)
    assert response.status_code == 302, [f.formset.errors for f in response.context["inline_admin_formsets"]]
    assert set(OrderLine.objects.filter(order=order).values_list("position", flat=True)) == {largest}


@pytest.fixture
def field(monkeypatch):
    """Changes a field of a model. Django keeps what it has read of the default and the validators."""

    def field(model, name, **values):
        found = model._meta.get_field(name)
        if "default" in values:
            monkeypatch.setattr(found, "default", values["default"])
            monkeypatch.setitem(found.__dict__, "_get_default", lambda: values["default"])
        if "db_default" in values:
            monkeypatch.setattr(found, "default", NOT_PROVIDED)
            monkeypatch.setattr(found, "db_default", values["db_default"])
            default = DatabaseDefault(values["db_default"], found)
            monkeypatch.setitem(found.__dict__, "_get_default", lambda: default)
        if "validators" in values:
            monkeypatch.setitem(found.__dict__, "validators", values["validators"])
        monkeypatch.setattr(found, "blank", values.get("blank", found.blank))

    return field


@pytest.mark.parametrize(
    ("name", "options", "expected"),
    [
        ("position", {}, [0, 1]),
        ("position", {"default": 1, "validators": [MinValueValidator(1)]}, [1, 2]),
        ("price", {"default": 0}, [0, 1]),
        ("position", {"default": None, "blank": True, "validators": [MinValueValidator(5)]}, [5, 6]),
    ],
)
def test_the_first_rows_of_an_object(admin, order, order_url, option, field, name, options, expected):
    field(OrderLine, name, **options)
    fields = {"position": ["product", "quantity", "price"], "price": ["product", "quantity"]}
    option(shop.OrderLineInline, ordering_field=name, fields=fields[name])
    order.lines.all().delete()
    product = Product.objects.first().pk
    data = form_data(admin.get(order_url)) | {"lines-TOTAL_FORMS": "2"}
    for row in ("lines-0", "lines-1"):
        data |= {f"{row}-product": product, f"{row}-quantity": "1", f"{row}-price": "0"}
        default = options.get("default", 0)
        data[f"{row}-{name}"] = "" if default is None else str(default)
    response = admin.post(order_url, data)
    assert response.status_code == 302, [f.formset.errors for f in response.context["inline_admin_formsets"]]
    assert list(order.lines.order_by("pk").values_list(name, flat=True)) == expected


DATABASE_DEFAULTS = [(Value(5), [5, 6]), (Value("5"), [5, 6]), (Value(2) + Value(3), [0, 1])]


@pytest.mark.parametrize("is_shown_only", [False, True])
@pytest.mark.parametrize(("default", "expected"), DATABASE_DEFAULTS)
def test_the_first_rows_with_a_default_of_the_database(
    admin, order, order_url, option, field, default, expected, is_shown_only
):
    if is_shown_only and VERSION < (6, 1):
        pytest.skip("Django cannot show such a field")
    field(OrderLine, "position", db_default=default, blank=True)
    fields = ["product", "quantity", "price", "position"]
    option(shop.OrderLineInline, ordering_field="position", fields=fields)
    option(shop.OrderLineInline, readonly_fields=["position"] if is_shown_only else [])
    order.lines.all().delete()
    data = form_data(admin.get(order_url)) | {"lines-TOTAL_FORMS": "2"}
    for row in ("lines-0", "lines-1"):
        data |= {f"{row}-product": Product.objects.first().pk, f"{row}-quantity": "1", f"{row}-price": "0"}
        data[f"{row}-position"] = ""
    assert admin.post(order_url, data).status_code == 302
    assert list(order.lines.order_by("pk").values_list("position", flat=True)) == expected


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


@pytest.mark.parametrize("key", ["x", "", "999999", "9" * 30])
def test_forged_keys(admin, orders, customer, customer_url, key):
    stranger = Customer.objects.create(name="B", email="b@example.com", joined="2026-01-01")
    foreign = Order.objects.create(number="foreign", customer=stranger, placed=PLACED)
    data = form_data(admin.get(customer_url), **{"orders-0-id": key, "orders-1-id": foreign.pk})
    response = admin.post(customer_url, data | {"orders-1-total": "9"})
    assert response.status_code == 200
    foreign.refresh_from_db()
    assert foreign.total == 0


def test_a_forged_number_of_rows(admin, orders, customer_url):
    data = form_data(admin.get(customer_url)) | {"orders-INITIAL_FORMS": "3000000"}
    started = time.monotonic()
    assert admin.post(customer_url, data).status_code in (200, 302)
    assert time.monotonic() - started < 1
    assert Order.objects.count() == len(orders)


def test_keys_that_their_field_would_refuse(admin, orders, customer, customer_url, field):
    """Django does not check a key that is stored."""

    def refuse(key):
        raise ValidationError("No")

    field(Order, "id", validators=[refuse])
    response = admin.post(customer_url, form_data(admin.get(customer_url), **{"orders-0-total": "77"}))
    assert response.status_code == 302
    assert customer.orders.filter(total=77).count() == 1


@pytest.mark.parametrize("part", ["slice", "extra"])
def test_pages_of_a_queryset_that_cannot_be_ordered(
    client, subscriptions, customer_url, option, django_user_model, part
):
    def queryset(self, customer):
        found = Subscription.objects.filter(email=customer.email)
        return found.order_by("pk")[:2] if part == "slice" else found.extra(order_by=["id"])

    option(shop.SubscriptionInline, get_form_queryset=queryset, per_page=5)
    viewer = django_user_model.objects.create_user("viewer", password="x", is_staff=True)
    names = ["view_customer", "view_subscription"]
    viewer.user_permissions.set(Permission.objects.filter(codename__in=names))
    client.force_login(viewer)
    page = text(client.get(customer_url))
    if part == "slice" or VERSION < (6, 1):  # Since then Django itself gives the second one another order.
        assert page.index("Offers") < page.index("Events")


def first_of(customer):
    return Subscription.objects.filter(email=customer.email).order_by("pk")[:1]


def last_of(customer):
    return Subscription.objects.filter(email=customer.email).order_by("-pk")[:1]


def both_of(customer):
    subscriptions = Subscription.objects.filter(email=customer.email).order_by()
    news = subscriptions.filter(newsletter="News")
    return news.union(subscriptions.exclude(newsletter="News")).order_by("pk")


@pytest.mark.parametrize("part", [first_of, both_of])
@pytest.mark.parametrize("ordering_field", [None, "since"])
def test_saving_a_part_of_a_queryset(admin, subscriptions, customer_url, option, ordering_field, part):
    option(shop.SubscriptionInline, get_form_queryset=lambda self, customer: part(customer))
    option(shop.SubscriptionInline, ordering_field=ordering_field)
    option(shop.SubscriptionInline, per_page=5)
    response = admin.post(
        customer_url, form_data(admin.get(customer_url), **{"shop-subscription-0-newsletter": "Books"})
    )
    assert response.status_code == 302
    assert names(subscriptions) == ["Books", "Events"]


def test_a_row_that_has_left_the_part_since(admin, customer, subscriptions, customer_url, option):
    option(shop.SubscriptionInline, get_form_queryset=lambda self, customer: last_of(customer), per_page=5)
    data = form_data(admin.get(customer_url), **{"shop-subscription-0-newsletter": "Books"})
    Subscription.objects.create(email=customer.email, newsletter="Later", since="2026-02-01")
    assert admin.post(customer_url, data).status_code == 302
    assert "Books" in Subscription.objects.filter(email=customer.email).values_list("newsletter", flat=True)


def test_the_titles_of_combined_querysets_after_a_mistake(
    admin, customer, subscriptions, customer_url, option
):
    option(shop.SubscriptionInline, get_form_queryset=lambda self, customer: both_of(customer), per_page=1)
    address = f"{customer_url}?shop-subscription-page=2"
    page = admin.post(address, form_data(admin.get(address), name=""))
    (inline,) = [
        inline for inline in page.context["inline_admin_formsets"] if inline.formset.model is Subscription
    ]
    shown = [(row.original, row.form.instance) for row in inline if row.original]
    assert shown
    assert all(original == instance for original, instance in shown)


def test_a_new_row_beside_combined_querysets(admin, order, order_url, option):
    order.lines.update(position=7)
    lines = order.lines.order_by()
    both = lines.filter(quantity=1).union(lines.exclude(quantity=1))
    option(shop.OrderLineInline, ordering_field="position")
    option(OrderedFormSetMixin, _siblings=lambda self: both)
    data = form_data(admin.get(order_url)) | {"lines-TOTAL_FORMS": "4"}
    pen = Product.objects.create(name="Pen", sku="pen", price=1)
    new = {"product": pen.pk, "quantity": "1", "price": "1", "position": "0"}
    data |= {f"lines-3-{name}": value for name, value in new.items()}
    assert admin.post(order_url, data).status_code == 302
    assert order.lines.get(product=pen).position == 8


def test_equal_rows_have_a_fixed_place(admin, orders, customer, customer_url, option):
    option(shop.OrderInline, ordering=["status"])
    formset = admin.get(customer_url).context["inline_admin_formsets"][-1].formset
    for ordered in (formset.page.object_list, formset.get_queryset()):
        assert ordered.query.order_by[:2] == ("status", "pk")


def test_the_largest_number_of_rows_counts_all_pages(admin, orders, customer_url, option):
    count = Order.objects.count()
    for more in (0, 2):
        option(shop.OrderInline, max_num=count + more, extra=5)
        for number in (1, 2, 3):
            response = admin.get(f"{customer_url}?orders-page={number}")
            [formset] = [
                i.formset for i in response.context["inline_admin_formsets"] if i.formset.prefix == "orders"
            ]
            assert len(formset.extra_forms) == more


@pytest.mark.parametrize("number", [1, 2])
@pytest.mark.parametrize("least", [2, 3])
def test_the_least_number_of_rows_counts_all_pages(admin, order, order_url, option, number, least):
    option(shop.OrderLineInline, per_page=2, min_num=least, validate_min=True)
    url = f"{order_url}?lines-page={number}"
    data = form_data(admin.get(url))
    assert data["lines-TOTAL_FORMS"] == str(3 - number)
    assert admin.post(url, data).status_code == 302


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


@pytest.fixture
def clients_with_a_key(monkeypatch):
    """Like a model whose key is a UUID, a new customer has one before it is saved."""
    monkeypatch.setattr(Customer._meta.pk, "_get_default", lambda: 4711, raising=False)
    monkeypatch.setattr(Customer._meta.pk, "default", 4711)


def test_a_new_object_has_no_rows_yet(admin, order, clients_with_a_key, monkeypatch):
    class Lines(LinesWithoutKey):
        show_count = True

        def get_form_queryset(self, customer):
            return OrderLine.objects.all()

    monkeypatch.setattr(django_admin.site._registry[Customer], "inlines", [Lines])
    page = group(admin.get("/admin/shop/customer/add/"), "shop-orderline")
    assert 'name="shop-orderline-INITIAL_FORMS" value="0"' in page
    assert "Teapot</" not in page.split("<select")[0]
    assert 'class="badge"' not in page


def test_a_row_that_someone_else_has_deleted(admin, order, order_url, monkeypatch):
    monkeypatch.setattr(django_admin.site._registry[Order], "inlines", [LinesWithoutKey])
    data = form_data(admin.get(order_url), **{"shop-orderline-0-DELETE": "on"})
    order.lines.first().delete()
    assert admin.post(order_url, data).status_code in (200, 302)
    assert products(order) == ["Lamp", "Knife"]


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


@pytest.mark.parametrize("base", [TabularInline, GenericTabularInline, NonrelatedTabularInline])
def test_an_unknown_ordering_field_is_reported(base):
    class Inline(base):
        model = Attachment if base is GenericTabularInline else OrderLine
        ordering_field = "positon"

    [error] = Inline(Order, django_admin.site).check()
    assert error.id == "basecoat_admin.E014"
    assert "'positon'" in error.msg
