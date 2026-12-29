"""The options for lists of the theme's own admin class, and the display decorator."""

import datetime
import re

import django
import pytest
from django.contrib import admin as django_admin
from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.db.models import ImageField
from django.db.models.fields.files import ImageFieldFile
from django.template import engines
from django.utils.safestring import mark_safe
from django.utils.timezone import make_aware
from example.library.models import Book, Genre
from example.shop.models import Category, Customer, Order, OrderLine, Payment, Product

from basecoat_admin.decorators import display
from basecoat_admin.paginator import InfinitePaginator
from basecoat_admin.sections import BaseSection, TableSection, TemplateSection

ORDERS = "/admin/shop/order/"
CATEGORIES = "/admin/shop/category/"


def text(response) -> str:
    return " ".join(response.content.decode().split())


@pytest.fixture
def order(db):
    customer = Customer.objects.create(name="Hana Sato", email="hana@example.com", joined="2026-01-01")
    placed = make_aware(datetime.datetime(2026, 3, 1))
    order = Order.objects.create(number="2026-1", customer=customer, placed=placed, status="paid")
    lamp = Product.objects.create(name="Lamp", sku="L-1", price=10)
    OrderLine.objects.create(order=order, product=lamp, quantity=3, price=10)
    return order


@pytest.fixture
def option(monkeypatch):
    """`option(Order, list_fullwidth=True)` changes options for one test."""

    def option(model, **values):
        for name, value in values.items():
            monkeypatch.setattr(django_admin.site._registry[model], name, value)

    return option


# Sections


def test_sections(admin, order):
    page = text(admin.get(ORDERS))
    assert 'aria-controls="row-0-sections" aria-expanded="false" aria-label="Details: 2026-1"' in page
    assert '<tr class="row-sections" id="row-0-sections" hidden>' in page
    assert '<h3 class="table-title">Items</h3>' in page
    assert "<td>Lamp</td><td>3</td><td>10.00</td><td>30.00</td>" in page
    assert ">Sum</th>" in page
    assert "Not sent yet." in page
    assert "row-sections" not in text(admin.get(f"{ORDERS}?_popup=1"))


@pytest.fixture
def sees(client, django_user_model, order):
    """`sees("view_order")` is the list of orders for a user with these permissions."""
    user = django_user_model.objects.create_user("clerk", password="x", is_staff=True)
    client.force_login(user)

    def sees(*codenames):
        user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
        return text(client.get(ORDERS))

    return sees


def test_tables_are_for_those_who_may_view_the_related_objects(sees):
    page = sees("view_order")
    assert "2026-1" in page
    assert "Lamp" not in page
    assert "Not sent yet." in page
    for permission in ("view_orderline", "change_orderline"):
        assert "<td>Lamp</td>" in sees("view_order", permission)


def test_the_title_of_a_column_comes_from_its_method(admin, order, option):
    class Items(TableSection):
        related_name = "lines"
        fields = ["line_total"]

        def line_total(self, line):
            return line.price * line.quantity

    option(Order, list_sections=[Items])
    assert '<th scope="col">Line total</th>' in text(admin.get(ORDERS))


def test_the_admin_of_the_related_objects_decides(sees, option):
    class Payments(TableSection):
        verbose_name = "Paid so far"
        related_name = "payments"

    option(Order, list_sections=[Payments])
    assert "Paid so far" in sees("view_order", "view_payment")
    option(Payment, has_view_or_change_permission=lambda request, obj=None: False)
    page = sees("view_order", "view_payment")
    assert "Paid so far" not in page
    assert "data-row-sections" not in page  # Nothing could open.


def test_a_section_needs_no_base_class(sees, option):
    class Own:
        def __init__(self, request, instance):
            self.instance = instance

        def render(self):
            return f"Own section of {self.instance}"

    option(Order, list_sections=[Own])
    assert "Own section of 2026-1" in sees("view_order")


def test_tables_of_every_kind_of_relation(rf, django_user_model, db):
    request = rf.get("/")
    request.user = django_user_model.objects.create_user("clerk", is_staff=True)
    site = django_admin.site

    def allowed(model, name):
        section = type("Section", (TableSection,), {"related_name": name})
        return section.has_permission(request, site.get_model_admin(model))

    assert not allowed(Book, "genres")
    assert not allowed(Genre, "books")
    assert not allowed(Order, "lines")
    assert allowed(Order, "an_own_property")


def test_rows_have_no_queries_of_their_own(admin, order, django_assert_num_queries):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    with CaptureQueriesContext(connection) as one:
        admin.get(ORDERS)
    for number in range(4):
        customer = Customer.objects.create(
            name=f"C{number}", email=f"{number}@example.com", joined="2026-01-01"
        )
        other = Order.objects.create(number=f"X-{number}", customer=customer, placed=order.placed)
        product = Product.objects.create(name=f"P{number}", sku=f"P{number}", price=1)
        OrderLine.objects.create(order=other, product=product, price=1)
    with django_assert_num_queries(len(one)):
        admin.get(ORDERS)


def test_section_classes(rf, order):
    class Own(TableSection):
        related_name = "lines"
        fields = ("quantity", "note")

        def note(self, line):
            return "<b>"

    html = Own(rf.get("/"), order).render()
    assert ">Note</th>" in html
    assert "<td>&lt;b&gt;</td>" in html
    with pytest.raises(NotImplementedError):
        BaseSection(rf.get("/"), order).render()

    class Page(TemplateSection):
        template_name = "shop/note.html"

        def get_context_data(self, request, instance):
            return {"note": f"{request.path} {instance}"}

    assert "Note: / 2026-1" in Page(rf.get("/"), order).render()


# Order of rows


@pytest.fixture
def categories(db):
    return [Category.objects.create(name=name, position=n * 10) for n, name in enumerate(["Home", "Office"])]


def test_ordering_field(admin, categories):
    page = text(admin.get(CATEGORIES))
    assert 'data-ordering-field="position" data-direction="asc"' in page
    assert page.count('class="drag-handle"') == 2
    assert '<td hidden class="field-position"><input type="number"' in page
    assert re.search(r'<th scope="col" class="sortable column-position[^"]*" hidden', page)
    data = {
        "form-TOTAL_FORMS": 2,
        "form-INITIAL_FORMS": 2,
        "form-0-id": categories[0].pk,
        "form-0-position": 10,
        "form-1-id": categories[1].pk,
        "form-1-position": 0,
        "_save": "Save",
    }
    admin.post(CATEGORIES, data)
    assert [category.name for category in Category.objects.all()] == ["Office", "Home"]


def test_ordering_field_with_columns_for_the_request(admin, categories, option):
    option(Category, get_list_display=lambda request: ["name"])
    page = text(admin.get(CATEGORIES))
    assert page.count('class="drag-handle"') == 2
    assert page.count('<td hidden class="field-position"><input type="number"') == 2


def test_rows_move_only_when_sorted_by_the_field(admin, categories, option):
    assert "drag-handle" not in text(admin.get(f"{CATEGORIES}?o=1"))
    assert 'data-direction="desc"' in text(admin.get(f"{CATEGORIES}?o=-2"))
    option(Category, hide_ordering_field=False)
    page = text(admin.get(CATEGORIES))
    assert '<td class="field-position">' in page


def test_rows_do_not_move_without_permission(client, django_user_model, categories):
    from django.contrib.auth.models import Permission

    user = django_user_model.objects.create_user("clerk", password="x", is_staff=True)
    user.user_permissions.set(Permission.objects.filter(codename="view_category"))
    client.force_login(user)
    assert "drag-handle" not in text(client.get(CATEGORIES))


@pytest.mark.skipif(django.VERSION < (6, 1), reason="Checks the permission for each row since Django 6.1")
def test_only_rows_that_may_be_changed_have_a_handle(admin, categories, monkeypatch):
    model_admin = django_admin.site._registry[Category]
    monkeypatch.setattr(
        model_admin, "has_change_permission", lambda request, obj=None: obj is None or obj.name != "Home"
    )
    page = text(admin.get(CATEGORIES))
    assert page.count("drag-handle") == Category.objects.count() - 1
    assert "Move: Home" not in page


# Pages without a count


def test_infinite_paginator(admin, order):
    for number in range(15):
        Payment.objects.create(order=order, method=f"Card {number}", amount=1, paid=order.placed)
    page = text(admin.get("/admin/shop/payment/"))
    assert "Next page" in page
    assert "Previous page" not in page
    assert "9999999999" not in page
    assert "Select all payments" in page
    page = text(admin.get("/admin/shop/payment/?p=2"))
    assert "Next page" not in page
    assert 'href="?p=1" rel="prev"' in page


def test_the_history_without_a_count(admin, order, option):
    kind = ContentType.objects.get_for_model(Order)
    user = get_user_model().objects.get()
    entry = {"user": user, "content_type": kind, "object_id": order.pk, "object_repr": "x", "action_flag": 2}
    LogEntry.objects.bulk_create(LogEntry(**entry) for _ in range(150))
    option(Order, paginator=InfinitePaginator)
    first, second = (text(admin.get(f"{ORDERS}{order.pk}/history/?p={page}")) for page in (1, 2))
    assert 'href="?p=2" rel="next"' in first
    assert 'rel="prev"' not in first
    assert 'href="?p=1" rel="prev"' in second
    assert 'rel="next"' not in second
    assert "9999999999" not in first + second


def test_an_empty_page_of_the_history_leads_back(admin, order, option):
    kind = ContentType.objects.get_for_model(Order)
    user = get_user_model().objects.get()
    entry = {"user": user, "content_type": kind, "object_id": order.pk, "object_repr": "x", "action_flag": 2}
    LogEntry.objects.bulk_create(LogEntry(**entry) for _ in range(100))
    option(Order, paginator=InfinitePaginator)
    page = text(admin.get(f"{ORDERS}{order.pk}/history/?p=2"))
    assert 'href="?p=1" rel="prev"' in page
    assert "have a change history" not in page


def test_an_autocomplete_without_a_count_comes_to_an_end(admin, order, option):
    option(Customer, paginator=InfinitePaginator)
    Customer.objects.bulk_create(
        Customer(name=f"C{n}", email=f"{n}@example.com", joined="2026-01-01") for n in range(24)
    )
    url = "/admin/autocomplete/?app_label=shop&model_name=order&field_name=customer&term=&page="
    answers = [admin.get(f"{url}{page}").json() for page in (1, 2)]
    assert [len(answer["results"]) for answer in answers] == [20, 5]
    assert [answer["pagination"]["more"] for answer in answers] == [True, False]


def test_infinite_paginator_does_not_count(admin, order, django_assert_num_queries):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    with CaptureQueriesContext(connection) as queries:
        admin.get("/admin/shop/payment/")
    assert not [query for query in queries if "COUNT(" in query["sql"] and "shop_payment" in query["sql"]]


# Templates and layout


def test_templates_around_the_list(admin, order, option):
    page = text(admin.get("/admin/shop/customer/"))
    assert page.index("Customers are created by the shop.") < page.index('id="changelist"')
    option(Customer, list_before_template=None, list_after_template="shop/customers_before.html")
    page = text(admin.get("/admin/shop/customer/"))
    assert page.index("Customers are created by the shop.") > page.index('id="changelist"')
    assert "Customers are created" not in text(admin.get("/admin/shop/customer/?_popup=1"))


def test_layout_options(admin, order, option):
    page = text(admin.get(ORDERS))
    assert '<dialog class="sheet" id="changelist-filter-sheet"' in page
    assert "fullwidth" not in page
    option(Order, list_filter_sheet=False, list_fullwidth=True, show_add_link=False)
    page = text(admin.get(ORDERS))
    assert "changelist-filter-sheet" not in page
    assert 'change-list fullwidth"' in page
    assert "addlink" not in page


# Cells


def test_cells(admin, order):
    page = text(admin.get(ORDERS))
    assert '<td class="field-display_status"><span class="badge" data-variant="success">Paid</span>' in page
    page = text(admin.get("/admin/shop/customer/"))
    assert '<span class="avatar" aria-hidden="true"><span>HS</span></span>' in page
    assert "<strong>Hana Sato</strong><small>hana@example.com</small>" in page
    assert f'<li><a href="/admin/shop/order/{order.pk}/change/">2026-1</a></li>' in page


@pytest.mark.parametrize(
    ("options", "value", "expected"),
    [
        ({"label": True}, "New", '<span class="badge" data-variant="secondary">New</span>'),
        ({"label": "danger"}, "<b>", '<span class="badge" data-variant="destructive">&lt;b&gt;</span>'),
        ({"label": {"a": "warning"}}, ("a", "A"), '<span class="badge" data-variant="warning">A</span>'),
        ({"image": True}, "/a.png", '<img class="display-image" src="/a.png" alt="" loading="lazy">'),
        ({"header": True}, ["Ann"], '<span class="display-header"><span><strong>Ann</strong></span></span>'),
        ({"dropdown": True}, {"title": "None", "items": []}, "None"),
        ({"wrapper_class": "wide"}, "x", '<div class="wide">x</div>'),
        ({"boolean": True}, False, "False"),  # Django draws the icon.
        ({"label": True}, "", None),
        ({"label": True}, 0, '<span class="badge" data-variant="secondary">0</span>'),
        ({"label": True}, None, None),
    ],
)
def test_display(options, value, expected):
    result = display(**options)(lambda: value)()
    assert (result if result is None else str(result).strip()) == expected


def test_an_image_field_without_a_file():
    """As it comes from the database: `null=True` gives `None` for the name, `blank=True` an empty text."""
    for name in (None, ""):
        file = ImageFieldFile(None, ImageField(), name)
        assert display(image=True)(lambda file=file: file)() is None


def test_display_header_with_a_picture():
    picture = {"path": "/ann.png", "squared": True}
    html = str(display(header=True)(lambda: ["Ann", None, "A", picture])())
    assert '<span class="avatar squared"><img src="/ann.png" alt="" loading="lazy"></span>' in html
    assert "small" not in html


def test_display_dropdown_with_finished_html():
    value = {"title": "More", "content": mark_safe("<p>Own</p>"), "items": [{"title": "unused"}]}
    html = str(display(dropdown=True)(lambda: value)())
    assert "<p>Own</p>" in html
    assert "unused" not in html


def test_large_sizes_have_no_separators(settings):
    settings.USE_THOUSAND_SEPARATOR = True
    value = {"title": "More", "items": [{"title": "One"}], "max_height": 1200, "width": 1000}
    html = str(display(dropdown=True)(lambda: value)())
    assert 'data-max-height="1200" data-width="1000"' in html
    template = engines["django"].from_string(
        "{% include 'basecoat_admin/components/table.html' with height=1200 %}"
    )
    assert 'data-max-height="1200"' in template.render({})


def test_display_keeps_the_options_of_django():
    @display(description="Name", ordering="name", empty_value="none", label=True)
    def name(self, obj):
        """Docs."""

    assert (name.short_description, name.admin_order_field, name.empty_value_display) == (
        "Name",
        "name",
        "none",
    )
    assert name.__doc__ == "Docs."
    assert display(boolean=True)(lambda: True).boolean is True
    with pytest.raises(ValueError, match="mutually exclusive"):
        display(boolean=True, empty_value="none")
    with pytest.raises(ValueError, match="only one of"):
        display(label=True, image=True)


def test_section_columns_may_have_the_names_of_its_options(rf, order, monkeypatch):
    class Own(TableSection):
        related_name = "lines"
        fields = ("quantity", "height")
        height = 200

    monkeypatch.setattr(OrderLine, "height", 30, raising=False)
    html = Own(rf.get("/"), order).render()
    assert ">Height</th>" in html
    assert "<td>30</td>" in html
    assert 'data-max-height="200"' in html
