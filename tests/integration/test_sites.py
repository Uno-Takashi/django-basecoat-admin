"""Several admin sites in one project, and the pages that belong to a site instead of a model."""

import datetime
import re

import pytest
from django.contrib import admin as django_admin
from django.contrib.admin import AdminSite
from django.contrib.auth.models import Permission
from django.urls import include, path
from django.utils.timezone import make_aware
from example.library.admin import BookAdmin
from example.library.models import Book
from example.shop.admin import OrderAdmin
from example.shop.models import Customer, Order

from basecoat_admin.sites import BasecoatAdminSite


@pytest.fixture
def mount(settings):
    """`mount(back=site)` makes the sites available below `/back/` and so on, and nothing else."""

    def mount(**sites):
        class Addresses:
            urlpatterns = [
                path("i18n/", include("django.conf.urls.i18n")),
                *(path(f"{name}/", site.urls) for name, site in sites.items()),
            ]

        settings.ROOT_URLCONF = Addresses

    return mount


@pytest.fixture
def order(db):
    customer = Customer.objects.create(name="Hana", email="hana@example.com", joined="2026-01-01")
    placed = make_aware(datetime.datetime(2026, 3, 1))
    return Order.objects.create(number="2026-1", customer=customer, placed=placed)


def test_a_plain_site_can_live_beside_the_theme(admin, configure, mount):
    configure(THEME_ACCENT="teal")
    site = AdminSite()
    site.register(Book, BookAdmin)
    mount(plain=site)
    for url in ("/plain/", "/plain/library/book/", "/plain/library/book/add/"):
        response = admin.get(url)
        assert response.status_code == 200
        assert "basecoat_admin/css/vega.css" in response.text
        # Only the theme's own site has these addresses.
        assert "theme.css" not in response.text
        assert 'id="command"' not in response.text


def test_links_stay_in_the_second_site(admin, configure, mount, order):
    configure(THEME_ACCENT="teal", COMMAND={"search_models": True})
    second = BasecoatAdminSite(name="second")
    second.register(Order, OrderAdmin)
    second.register(Customer)
    mount(admin=django_admin.site, second=second)
    url = f"/second/shop/order/{order.pk}/"
    for address in ("/second/shop/order/", f"{url}change/", f"{url}send/"):
        page = admin.get(address).text
        links = re.findall(r'(?:href|action|formaction|data-url)="(/[^"]*)"', page)
        assert "/second/basecoat/search/" in links
        others = {link for link in links if not link.startswith(("/second/", "/static/", "/i18n/"))}
        assert others == {"/"}  # "View site"
        assert any(link.startswith("/second/basecoat/theme.css?v=") for link in links)
    assert f'formaction="{url}mark_paid/"' in admin.get("/second/shop/order/").text
    assert f'href="{url}change/"' in admin.get("/second/basecoat/search/", {"s": "2026"}).text
    assert admin.post(f"{url}mark_paid/").headers["Location"] == f"{url}change/"


@pytest.fixture
def report(configure, mount):
    configure(SITE_VIEWS=[("report/", "report", "example.shop.views.OrderReport")])
    mount(admin=BasecoatAdminSite())
    return "/admin/report/"


def test_own_page_of_a_site(client, django_user_model, report, db):
    clerk = django_user_model.objects.create_user("clerk", is_staff=True)
    client.force_login(clerk)
    assert client.get(report).status_code == 403
    clerk.user_permissions.add(Permission.objects.get(codename="view_order"))
    response = client.get(report)
    assert "<h1>Report</h1>" in response.text
    assert 'id="sidebar"' in response.text


def test_sign_in_with_the_middleware_that_asks_everyone(client, db, configure, settings):
    configure(THEME_ACCENT="teal")
    settings.MIDDLEWARE = [*settings.MIDDLEWARE, "django.contrib.auth.middleware.LoginRequiredMiddleware"]
    page = client.get("/admin/login/")
    assert page.status_code == 200
    [address] = re.findall(r'href="([^"]*theme\.css[^"]*)"', page.text)
    assert client.get(address).status_code == 200
    assert client.get("/admin/").status_code == 302


def test_own_pages_are_only_for_users_of_the_admin(client, django_user_model, order, settings, configure):
    """The permission alone is not enough."""
    customer = django_user_model.objects.create_user("customer")
    customer.user_permissions.set(Permission.objects.filter(codename__in=["view_order", "change_order"]))
    client.force_login(customer)
    orders = "/admin/shop/order/"
    for url in (
        f"{orders}report/",
        f"{orders}export_csv/",
        f"{orders}{order.pk}/mark_paid/",
        "/admin/basecoat/search/?s=order",
    ):
        for response in (client.get(url), client.post(url)):
            assert response.status_code == 302, url
            assert response.headers["Location"].startswith("/admin/login/"), url
    order.refresh_from_db()
    assert order.status == Order.Status.NEW


def test_own_page_of_a_site_is_only_for_users_of_the_admin(client, django_user_model, report, db):
    customer = django_user_model.objects.create_user("customer")
    customer.user_permissions.add(Permission.objects.get(codename="view_order"))
    client.force_login(customer)
    assert client.get(report).headers["Location"].startswith("/admin/login/")
