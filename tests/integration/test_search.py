"""The endpoint of the command search and its dialog."""

import re

import pytest
from django.contrib import admin as django_admin
from django.contrib.auth.models import Permission
from example.shop.models import Customer, Order, OrderLine, Product

from basecoat_admin.dataclasses import SearchResult

URL = "/admin/basecoat/search/"


def results(client, term: str) -> list[tuple[str, str, str]]:
    response = client.get(URL, {"s": term})
    assert response.status_code == 200
    pattern = (
        r'<a role="option" href="([^"]*)">.*?<span class="command-title">([^<]*)</span>'
        r'(?:<span class="command-description">([^<]*)</span>)?</a>'
    )
    return [(title, description, link) for link, title, description in re.findall(pattern, response.text)]


@pytest.fixture
def records(db):
    customer = Customer.objects.create(name="Tea <House>", email="tea@example.com", joined="2026-01-01")
    product = Product.objects.create(name="Teapot", sku="T1", price=3)
    return customer, product


@pytest.fixture
def clerk(client, django_user_model):
    """`clerk("view_product")` signs in with these permissions."""

    def sign_in(*codenames):
        user = django_user_model.objects.create_user("clerk", is_staff=True)
        user.user_permissions.set(Permission.objects.filter(codename__in=codenames))
        client.force_login(user)
        return client

    return sign_in


def test_models(admin, records):
    assert results(admin, " ORDER ") == [("Orders", "Shop", "/admin/shop/order/")]
    assert ("Customers", "Shop", "/admin/shop/customer/") in results(admin, "shop")
    assert results(admin, "tea") == []  # Records only when the settings say so
    assert results(admin, "") == []


def test_records(admin, records, configure):
    customer, product = records
    configure(COMMAND={"search_models": True})
    assert results(admin, "tea") == [
        ("Tea &lt;House&gt;", "Customer", f"/admin/shop/customer/{customer.pk}/change/"),
        ("Teapot", "Product", f"/admin/shop/product/{product.pk}/change/"),
    ]
    configure(COMMAND={"search_models": ["shop.Product"]})
    assert [title for title, *_ in results(admin, "tea")] == ["Teapot"]
    configure(COMMAND={"search_models": lambda request: ["shop.customer"]})
    assert [title for title, *_ in results(admin, "tea")] == ["Tea &lt;House&gt;"]


def test_only_what_the_user_may_see(clerk, records, configure):
    configure(COMMAND={"search_models": True})
    client = clerk("view_product")
    assert [title for title, *_ in results(client, "tea")] == ["Teapot"]
    assert [title for title, *_ in results(client, "shop")] == ["Products"]
    assert results(client, "customer") == []


def test_records_come_from_the_queryset_of_the_admin(admin, db, configure, monkeypatch):
    configure(COMMAND={"search_models": ["shop.product"]})
    Product.objects.bulk_create(Product(name=f"Tea {n:02}", sku=f"T{n:02}", price=1) for n in range(25))
    model_admin = django_admin.site._registry[Product]
    monkeypatch.setattr(model_admin, "get_queryset", lambda request: Product.objects.exclude(sku="T00"))
    found = [title for title, *_ in results(admin, "tea")]
    assert len(found) == 20
    assert "Tea 00" not in found
    assert results(admin, "tea 00") == []


def test_a_record_is_found_once(admin, records, configure, monkeypatch):
    customer, teapot = records
    order = Order.objects.create(number="N1", customer=customer, placed="2026-01-01T00:00Z")
    for product in (teapot, Product.objects.create(name="Tea cup", sku="T2", price=1)):
        OrderLine.objects.create(order=order, product=product, price=1)
    monkeypatch.setattr(django_admin.site._registry[Order], "search_fields", ["lines__product__name"])
    configure(COMMAND={"search_models": ["shop.order"]})
    assert [title for title, *_ in results(admin, "tea")] == ["N1"]


def test_own_results(admin, configure):
    configure(COMMAND={"search_callback": lambda request, term: [SearchResult(f"{request.user}: {term}")]})
    assert results(admin, "x") == [("boss: x", "", "")]


def test_entries_of_the_navigation_without_a_model(admin, records, configure, monkeypatch):
    site = django_admin.site
    entry = {"name": "Sales", "object_name": "Sales", "admin_url": "/sales/", "view_only": True}
    app = {"name": "Reports", "app_label": "reports", "app_url": "/r/", "has_module_perms": True}
    apps = site.get_app_list
    monkeypatch.setattr(
        site, "get_app_list", lambda request, label=None: [{**app, "models": [entry]}, *apps(request, label)]
    )
    for models in (True, ["shop.product"]):
        configure(COMMAND={"search_models": models})
        assert "Teapot" in [title for title, *_ in results(admin, "teapot")]
    assert ("Sales", "Reports", "/sales/") in results(admin, "sales")


def test_only_for_staff(client, db):
    response = client.get(URL, {"s": "x"})
    assert response.status_code == 302
    assert "/login/" in response["Location"]


def test_answers_are_not_kept(admin):
    assert "no-store" in admin.get(URL)["Cache-Control"]


def test_dialog(admin, superuser, configure):
    page = admin.get("/admin/").text
    assert 'data-open-dialog="command"' in page
    assert f'data-url="{URL}"' in page
    assert "data-history" not in page
    configure(COMMAND={"show_history": True})
    assert f'data-history="basecoat-admin.history.{superuser.pk}"' in admin.get("/admin/").text


def test_no_dialog_on_other_pages(client, admin):
    assert 'id="command"' not in admin.get("/admin/shop/product/add/?_popup=1").text
    client.logout()
    assert 'id="command"' not in client.get("/admin/login/").text
