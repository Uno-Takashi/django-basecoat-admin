"""The filters with form fields."""

import datetime
import decimal
import re
import time
from types import SimpleNamespace

import django
import pytest
from django.contrib import admin as django_admin
from django.db import models
from django.db.models import Count
from django.utils.timezone import make_aware
from example.shop.models import Category, Customer, Order, OrderLine, Payment, Product

from basecoat_admin.contrib.filters import admin as filters

ORDERS = "/admin/shop/order/"
PRODUCTS = "/admin/shop/product/"
CUSTOMERS = "/admin/shop/customer/"


def text(response) -> str:
    return " ".join(response.content.decode().split())


def found(response) -> list[str]:
    assert response.status_code == 200, response.headers.get("Location")
    return sorted(str(obj) for obj in response.context["cl"].queryset)


@pytest.fixture
def option(monkeypatch):
    def option(model, **values):
        for name, value in values.items():
            monkeypatch.setattr(django_admin.site._registry[model], name, value)

    return option


@pytest.fixture
def shop(db):
    customers = [
        Customer.objects.create(
            name=name, email=f"{name}@example.com", joined=joined, country=country, vip=vip
        )
        for name, joined, country, vip in [
            ("Ann", "2024-01-10", "Italy", True),
            ("Bob", "2025-02-20", "Japan", False),
            ("Cid", "2026-03-30", "", False),
        ]
    ]
    for index, (status, day) in enumerate([("new", 1), ("paid", 2), ("sent", 3)]):
        Order.objects.create(
            number=f"N{index}",
            customer=customers[index],
            status=status,
            placed=make_aware(datetime.datetime(2026, 5, day, 12, 30)),
        )
    home, office = (
        Category.objects.create(name=name, position=n) for n, name in enumerate(["Home", "Office"])
    )
    for name, category, price, stock in [
        ("Cup", home, "4.50", 5),
        ("Lamp", home, "30", 0),
        ("Pen", office, "1.25", 9),
    ]:
        Product.objects.create(name=name, sku=name, category=category, price=price, stock=stock)
    return customers


# Choices


@pytest.mark.parametrize(
    ("filter_class", "query", "expected"),
    [
        (filters.ChoicesRadioFilter, "status__exact=paid", ["N1"]),
        (filters.ChoicesRadioFilter, "status__exact=", ["N0", "N1", "N2"]),
        (filters.ChoicesDropdownFilter, "status__exact=sent", ["N2"]),
        (filters.ChoicesCheckboxFilter, "status__exact=new&status__exact=sent", ["N0", "N2"]),
        (filters.MultipleChoicesDropdownFilter, "status__exact=&status__exact=new", ["N0"]),
    ],
)
def test_choices(admin, shop, option, filter_class, query, expected):
    option(Order, list_filter=[("status", filter_class)])
    assert found(admin.get(f"{ORDERS}?{query}")) == expected


@pytest.mark.parametrize(
    ("filter_class", "query", "expected"),
    [
        (filters.RelatedDropdownFilter, ["Home"], ["Cup", "Lamp"]),
        (filters.RelatedCheckboxFilter, ["Home", "Office"], ["Cup", "Lamp", "Pen"]),
        (filters.MultipleRelatedDropdownFilter, ["Office"], ["Pen"]),
        (filters.AutocompleteSelectFilter, ["Home"], ["Cup", "Lamp"]),
        (filters.AutocompleteSelectMultipleFilter, ["Office", "Home"], ["Cup", "Lamp", "Pen"]),
    ],
)
def test_related_objects(admin, shop, option, filter_class, query, expected):
    garden = Category.objects.create(name="Garden", position=9)
    Product.objects.create(name="Hose", sku="Hose", category=garden, price=1)
    option(Product, list_filter=[("category", filter_class)])
    ids = "&".join(f"category__id__exact={Category.objects.get(name=name).pk}" for name in query)
    response = admin.get(f"{PRODUCTS}?{ids}")
    assert found(response) == expected
    chosen = re.findall(r"<option[^>]* selected>([^<]*)<|<input[^>]* checked[^>]*> ([^<]*)<", text(response))
    assert set(query) <= {name.strip() for pair in chosen for name in pair}


@pytest.mark.parametrize(
    "filter_class", [filters.AutocompleteSelectFilter, filters.AutocompleteSelectMultipleFilter]
)
@pytest.mark.parametrize("value", ["9" * 30, "x"])
def test_autocomplete_with_an_impossible_value(admin, shop, option, filter_class, value):
    option(Product, list_filter=[("category", filter_class)])
    response = admin.get(f"{PRODUCTS}?category__id__exact={value}", follow=True)
    assert response.status_code == 200


@pytest.mark.parametrize(
    ("key", "value", "possible"),
    [
        (models.SlugField(), "written before it was a slug", True),
        (models.UUIDField(), "8c2ad2a0-2f0c-4a53-b9a5-2f5b0f7d9a11", True),
        (models.UUIDField(), "x", False),
        (models.BigAutoField(primary_key=True), "9" * 30, False),
    ],
)
def test_keys_that_an_autocomplete_looks_for(db, key, value, possible):
    spec = filters.AutocompleteSelectFilter.__new__(filters.AutocompleteSelectFilter)
    spec.field = SimpleNamespace(target_field=key)
    assert spec._is_possible(value) is possible


def test_boolean_and_all_values(admin, shop, option):
    option(
        Customer,
        list_filter=[("vip", filters.BooleanRadioFilter), ("country", filters.AllValuesCheckboxFilter)],
    )
    assert found(admin.get(f"{CUSTOMERS}?vip__exact=0")) == ["Bob", "Cid"]
    page = admin.get(f"{CUSTOMERS}?country=Italy&country=Japan")
    assert found(page) == ["Ann", "Bob"]
    assert text(page).count('type="checkbox" name="country"') == 2  # The empty country is no choice.


def test_widgets(admin, shop, option):
    def page(filter_class, query="status__exact=paid"):
        option(Order, list_filter=[("status", filter_class)])
        return text(admin.get(f"{ORDERS}?{query}"))

    radio = page(filters.ChoicesRadioFilter)
    assert 'role="group" aria-label="status"' in radio
    assert re.search(
        r'<input type="radio" name="status__exact" class="input" value="paid" id="[^"]*" checked> Paid', radio
    )
    assert re.search(r'value="" id="[^"]*"> All', radio)
    assert re.search(r'value="" id="[^"]*" checked> All', page(filters.ChoicesRadioFilter, ""))
    select = page(filters.ChoicesDropdownFilter)
    assert re.search(r'<select name="status__exact" aria-label="status" class="select" id="[^"]*">', select)
    several = page(filters.MultipleChoicesDropdownFilter, "status__exact=paid&status__exact=new")
    assert '<span data-empty="All">New, Paid</span>' in several
    assert '<span data-empty="All">All</span>' in page(filters.MultipleChoicesDropdownFilter, "")


def test_counts(admin, shop, option):
    option(Order, list_filter=[("status", filters.ChoicesCheckboxFilter)])
    assert re.search(r"Cancelled \(0\)", text(admin.get(f"{ORDERS}?_facets=True")))
    assert re.search(r"Paid \(1\)", text(admin.get(f"{ORDERS}?_facets=True&status__exact=new")))
    option(
        Product,
        list_filter=[("category", filters.RelatedDropdownFilter), ("stock", filters.RangeNumericFilter)],
    )
    assert "Home (2)" in text(admin.get(f"{PRODUCTS}?_facets=True"))
    option(
        Customer,
        list_filter=[("vip", filters.BooleanRadioFilter), ("country", filters.AllValuesCheckboxFilter)],
    )
    page = text(admin.get(f"{CUSTOMERS}?_facets=True"))
    assert "No (2)" in page
    assert "Italy (1)" in page


# Own filters


def own(base, **attributes):
    class Size(base):
        title = "size"
        parameter_name = "size"

        def lookups(self, request, model_admin):
            return [("s", "Small"), ("l", "Large")]

        def queryset(self, request, queryset):
            values = self.value() if isinstance(self.value(), list) else [self.value()]
            if values in ([], [None]):
                return queryset
            names = {"s": ["Cup", "Pen"], "l": ["Lamp"]}
            return queryset.filter(name__in=[name for value in values for name in names[value]])

    return type(base.__name__, (Size,), attributes)


@pytest.mark.parametrize(
    ("base", "query", "expected"),
    [
        (filters.RadioFilter, "size=l", ["Lamp"]),
        (filters.RadioFilter, "size=", ["Cup", "Hose", "Lamp", "Pen"]),
        (filters.DropdownFilter, "size=s", ["Cup", "Pen"]),
        (filters.CheckboxFilter, "size=s&size=l", ["Cup", "Lamp", "Pen"]),
        (filters.CheckboxFilter, "", ["Cup", "Hose", "Lamp", "Pen"]),
        (filters.MultipleDropdownFilter, "size=l", ["Lamp"]),
    ],
)
def test_own_filters(admin, shop, option, base, query, expected):
    Product.objects.create(name="Hose", sku="Hose", price=1)  # Has no size.
    option(Product, list_filter=[own(base)])
    assert found(admin.get(f"{PRODUCTS}?{query}")) == expected
    page = text(admin.get(f"{PRODUCTS}?{query}&_facets=True"))
    assert "Small (2)" in page
    assert "Large (1)" in page


def test_own_filter_without_all(admin, shop, option):
    option(Product, list_filter=[own(filters.RadioFilter, all_option=None)])
    assert 'name="size" class="input" value=""' not in text(admin.get(PRODUCTS))


def test_text(admin, shop, option):
    class Sku(filters.TextFilter):
        title = "SKU"
        parameter_name = "code"

        def queryset(self, request, queryset):
            return queryset.filter(sku=self.value()) if self.value() else queryset

    option(Product, list_filter=[Sku, ("name", filters.FieldTextFilter)])
    assert found(admin.get(f"{PRODUCTS}?code=Pen")) == ["Pen"]
    assert found(admin.get(f"{PRODUCTS}?code=")) == ["Cup", "Lamp", "Pen"]
    page = admin.get(f"{PRODUCTS}?name__icontains=P")
    assert found(page) == ["Cup", "Lamp", "Pen"]
    assert '<input type="text" name="name__icontains" value="P" aria-label="name"' in text(page)
    assert found(admin.get(f"{PRODUCTS}?name__icontains=am&code=")) == ["Lamp"]


# Numbers


@pytest.mark.parametrize(
    ("filter_class", "query", "expected"),
    [
        (filters.RangeNumericFilter, "price_from=4.5", ["Cup", "Lamp"]),
        (filters.RangeNumericFilter, "price_from=&price_to=4.50", ["Cup", "Pen"]),
        (filters.RangeNumericFilter, "price_from=2&price_to=5", ["Cup"]),
        (filters.RangeNumericFilter, "price_from=x&price_to=2", ["Pen"]),
        (filters.SingleNumericFilter, "price=30", ["Lamp"]),
        (filters.SingleNumericFilter, "price=x", ["Cup", "Lamp", "Pen"]),
        (filters.SliderNumericFilter, "price_to=5", ["Cup", "Pen"]),
    ],
)
def test_numbers(admin, shop, option, filter_class, query, expected):
    option(Product, list_filter=[("price", filter_class)])
    response = admin.get(f"{PRODUCTS}?{query}")
    assert found(response) == expected
    assert ("Enter a number." in text(response)) == ("x" in query)


def test_slider(admin, shop, option):
    option(Product, list_filter=[("price", filters.SliderNumericFilter)])
    page = text(admin.get(f"{PRODUCTS}?price_from=2"))
    slider = 'name="price_from" value="2" min="1.25" max="30.00" step="0.01" data-idle="1.25" class="input"'
    assert slider in page
    assert 'name="price_to" value="30.00"' in page
    assert '<output for="filter_price_to">30.00</output>' in page
    Product.objects.exclude(name="Pen").delete()
    assert 'type="range"' not in text(admin.get(PRODUCTS))  # Nothing to choose from


def test_slider_steps(admin, shop, option):
    class Fives(filters.SliderNumericFilter):
        STEP = 5

    option(Product, list_filter=[("stock", Fives)])
    assert 'step="5"' in text(admin.get(PRODUCTS))
    option(Product, list_filter=[("stock", filters.SliderNumericFilter)])
    assert 'step="1"' in text(admin.get(PRODUCTS))


@pytest.mark.skipif(django.VERSION < (6, 1), reason="A `DecimalField` needs its places before Django 6.1")
def test_slider_for_numbers_with_any_number_of_places(admin, shop, option, monkeypatch):
    option(Product, list_filter=[("price", filters.SliderNumericFilter)])
    monkeypatch.setattr(Product._meta.get_field("price"), "decimal_places", None)
    page = text(admin.get(PRODUCTS))
    assert re.search(r'name="price_from" value="1\.250*" min="1\.250*" max="30\.?0*" step="any"', page)


def test_slider_for_very_large_numbers(admin, shop, option, monkeypatch):
    option(Product, list_filter=[("price", filters.SliderNumericFilter)])
    price = Product._meta.get_field("price")
    monkeypatch.setattr(price, "max_digits", 38)
    monkeypatch.setattr(price, "decimal_places", 18)
    monkeypatch.setattr(price, "context", decimal.Context(prec=38))
    Product.objects.filter(name="Pen").update(price=20_000_000_000)
    assert 'max="20000000000.000000000000000000"' in text(admin.get(PRODUCTS))


@pytest.mark.parametrize(
    ("field", "step", "end"), [("stock", 5, "10"), ("price", "2.5", "31.25"), ("price", 0.25, "30.00")]
)
def test_a_slider_ends_on_a_whole_step(admin, shop, option, field, step, end):
    """Otherwise the browser moves it back, and the largest value is left out."""
    option(Product, list_filter=[(field, type("Steps", (filters.SliderNumericFilter,), {"STEP": step}))])
    page = text(admin.get(PRODUCTS))
    assert f'max="{end}"' in page
    assert f'data-idle="{end}"' in page


@pytest.mark.parametrize("number", ["1E+999999", "1E+999999999", "-1E+999999", "9" * 101])
def test_a_number_that_would_take_minutes(admin, shop, option, number):
    class Lines(filters.RangeNumericListFilter):
        title = "lines"
        parameter_name = "line_count"

    counted = Order.objects.annotate(line_count=Count("lines"))
    option(Order, list_filter=[Lines], get_queryset=lambda request: counted)
    option(Product, list_filter=[("price", filters.RangeNumericFilter)])
    started = time.monotonic()
    for url in (f"{ORDERS}?line_count_from={number}", f"{PRODUCTS}?price_from={number}"):
        page = admin.get(url.replace("+", "%2B"))
        assert "no more than 100 digits" in text(page)
    assert time.monotonic() - started < 3


def test_range_of_an_annotation(admin, shop, option):
    class Lines(filters.RangeNumericListFilter):
        title = "lines"
        parameter_name = "line_count"

    product = Product.objects.get(name="Cup")
    for number, times in (("N1", 1), ("N2", 2)):
        for _ in range(times):
            OrderLine.objects.create(order=Order.objects.get(number=number), product=product, price=1)
    option(Order, list_filter=[Lines])
    model_admin = django_admin.site._registry[Order]
    counted = model_admin.get_queryset
    option(Order, get_queryset=lambda request: counted(request).annotate(line_count=Count("lines")))
    assert found(admin.get(f"{ORDERS}?line_count_from=1")) == ["N1", "N2"]
    assert found(admin.get(f"{ORDERS}?line_count_from=1&line_count_to=1")) == ["N1"]
    assert found(admin.get(f"{ORDERS}?line_count_to=")) == ["N0", "N1", "N2"]


def test_wrong_fields(admin, shop, option):
    option(Product, list_filter=[("name", filters.RangeNumericFilter)])
    with pytest.raises(TypeError, match="RangeNumericFilter does not support CharField"):
        admin.get(PRODUCTS)


# Dates


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("joined_from=2025-01-01", ["Bob", "Cid"]),
        ("joined_from=2025-02-20&joined_to=2025-02-20", ["Bob"]),
        ("joined_from=&joined_to=2024-12-31", ["Ann"]),
        ("joined_from=soon", ["Ann", "Bob", "Cid"]),
    ],
)
def test_dates(admin, shop, option, query, expected):
    option(Customer, list_filter=[("joined", filters.RangeDateFilter)])
    response = admin.get(f"{CUSTOMERS}?{query}")
    assert found(response) == expected
    assert ("Enter a valid date." in text(response)) == ("soon" in query)


def test_date_of_a_moment(admin, shop, option):
    option(Order, list_filter=[("placed", filters.RangeDateFilter)])
    assert found(admin.get(f"{ORDERS}?placed_from=2026-05-02&placed_to=2026-05-02")) == ["N1"]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("placed_from_0=2026-05-02&placed_from_1=12:30", ["N1", "N2"]),
        ("placed_from_0=2026-05-02&placed_from_1=12:31", ["N2"]),
        ("placed_from_0=2026-05-02&placed_from_1=", ["N1", "N2"]),
        ("placed_to_0=2026-05-02", ["N0", "N1"]),
        ("placed_to_0=2026-05-02&placed_to_1=01:00", ["N0"]),
        ("placed_to_1=01:00", ["N0", "N1", "N2"]),
        ("placed_from_0=0001-01-01&placed_to_0=9999-12-31", ["N0", "N1", "N2"]),
    ],
)
def test_moments(admin, shop, option, settings, query, expected):
    settings.TIME_ZONE = "Asia/Tokyo"
    for order in Order.objects.all():
        order.placed = make_aware(order.placed.replace(tzinfo=None))
        order.save()
    option(Order, list_filter=[("placed", filters.RangeDateTimeFilter)])
    response = admin.get(f"{ORDERS}?{query}")
    assert found(response) == expected
    assert '<input type="time" name="placed_from_1"' in text(response)


# The form


def test_the_form_keeps_the_rest_of_the_address(admin, shop):
    page = text(admin.get(f"{CUSTOMERS}?q=a&o=2&vip__exact=1&country=Italy&country=Japan&p=1"))
    form = re.search(r'<form id="changelist-filter-form" method="get">.*?</form>', page)[0]
    assert set(re.findall(r'<input type="hidden" name="([^"]*)" value="([^"]*)">', form)) == {
        ("q", "a"),
        ("o", "2"),
        ("vip__exact", "1"),
    }
    assert '<button type="submit" form="changelist-filter-form"' in page
    search = re.search(r'<form id="changelist-search".*?</form>', page)[0]
    assert re.findall(r'name="country" value="(\w+)"', search) == ["Italy", "Japan"]


def test_django_s_own_filters_need_no_form(admin, shop, option):
    option(Customer, list_filter=["vip", "country"])
    assert "changelist-filter-form" not in text(admin.get(CUSTOMERS))


def test_filters_in_a_plain_admin(admin, monkeypatch):
    from example.library.models import Book

    monkeypatch.setattr(
        django_admin.site._registry[Book], "list_filter", [("title", filters.FieldTextFilter)]
    )
    assert 'name="title__icontains"' in text(admin.get("/admin/library/book/"))


def test_autocomplete(admin, shop, option):
    page = text(admin.get(ORDERS))
    select = re.search(r'<select name="customer__id__exact".*?</select>', page)[0]
    assert 'data-model-name="order"' in select
    assert 'data-dropdown-parent="#changelist-filter-results"' in select
    assert "Ann" not in select
    assert page.count("admin/js/autocomplete.js") == 1
    option(Order, list_filter_sheet=False)
    assert "data-dropdown-parent" not in text(admin.get(ORDERS))
    option(Order, list_filter=[])
    assert "admin/js/autocomplete.js" not in text(admin.get(ORDERS))


def test_ranges_over_several_relations(admin, shop, option):
    for order in Order.objects.all():
        Payment.objects.create(order=order, method=order.number, amount=1, paid=order.placed)
    option(Payment, list_filter=[("order__customer__joined", filters.RangeDateFilter)])
    response = admin.get("/admin/shop/payment/?order__customer__joined_from=2025-01-01")
    assert found(response) == ["N1, 1.00", "N2, 1.00"]
    assert admin.get("/admin/shop/payment/?order__customer__name_from=x").status_code == 400
