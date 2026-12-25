"""The page around the content, with plain Django admin classes and no settings."""

import re

import pytest
from django import VERSION
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.auth.models import Permission
from django.urls import reverse

INLINE_HANDLER = re.compile(r"<[^>]+\son[a-z]+\s*=", re.IGNORECASE)
INLINE_STYLE = re.compile(r"<[^>]+\sstyle\s*=", re.IGNORECASE)


def text(response):
    return response.content.decode()


def test_home_page(admin):
    html = text(admin.get("/admin/"))
    assert "basecoat_admin/css/vega.css" in html
    assert "admin/css/base.css" not in html
    assert '<aside id="sidebar"' in html
    assert 'href="/admin/library/book/add/"' in html


def test_the_theme_stylesheet_is_only_linked_when_needed(admin, configure):
    assert "basecoat/theme.css" not in text(admin.get("/admin/"))
    configure(THEME_ACCENT="teal")
    assert re.search(r'href="/admin/basecoat/theme\.css\?v=[0-9a-f]{12}"', text(admin.get("/admin/")))


def test_the_current_model_is_marked(admin):
    html = text(admin.get("/admin/library/author/"))
    assert re.findall(r'<a href="([^"]+)" aria-current="page">', html) == ["/admin/library/author/"]


@pytest.mark.parametrize("url", ["/admin/login/", "/admin/password_reset/", "/admin/password_reset/done/"])
def test_pages_before_the_login(client, db, configure, url):
    configure(STYLE="nova", THEME_ACCENT="teal")
    html = text(client.get(url))
    assert "basecoat_admin/css/nova.css" in html
    assert "basecoat/theme.css?v=" in html
    assert 'id="sidebar"' not in html
    assert 'class="outside' in html


def test_login(client, superuser):
    response = client.post("/admin/login/", {"username": "boss", "password": "wrong", "next": "/admin/"})
    html = text(response)
    assert 'data-variant="destructive"' in html
    assert "Please enter the correct username" in html
    response = client.post("/admin/login/?next=/admin/auth/", {"username": "boss", "password": "secret"})
    assert response.headers["Location"] == "/admin/auth/"


def test_password_change(admin):
    assert "Your new password" not in text(admin.get("/admin/password_change/done/"))
    html = text(admin.post("/admin/password_change/", {"old_password": "nope"}))
    assert html.count('data-invalid="true"') == 3
    done = admin.post(
        "/admin/password_change/",
        {"old_password": "secret", "new_password1": "Xk29-fjQ1", "new_password2": "Xk29-fjQ1"},
    )
    assert done.headers["Location"] == "/admin/password_change/done/"


def test_messages_have_a_tone(admin):
    response = admin.post("/admin/library/genre/add/", {"name": "Essay"}, follow=True)
    html = text(response)
    assert 'class="alert success" data-variant="success"' in html
    assert "was added successfully" in html


def test_a_user_without_permissions_sees_an_explanation(client, django_user_model, db):
    client.force_login(django_user_model.objects.create_user("clerk", is_staff=True))
    html = text(client.get("/admin/"))
    assert "permission to view or edit anything" in html
    assert "Books" not in html


def test_view_only_models(client, django_user_model, db):
    clerk = django_user_model.objects.create_user("clerk", is_staff=True)
    clerk.user_permissions.add(Permission.objects.get(codename="view_book"))
    client.force_login(clerk)
    html = text(client.get("/admin/"))
    assert "View" in html
    assert "/admin/library/book/add/" not in html


def test_recent_actions_are_escaped(admin, superuser):
    from example.library.models import Genre

    genre = Genre.objects.create(name="<b>Bold</b>")
    LogEntry.objects.log_actions(superuser.pk, [genre], CHANGE, "x")
    html = text(admin.get("/admin/"))
    assert "&lt;b&gt;Bold&lt;/b&gt;" in html
    assert "<b>Bold</b>" not in html


def test_popups_have_no_frame(admin):
    html = text(admin.get("/admin/library/author/?_popup=1"))
    assert 'class="popup' in html
    assert 'id="sidebar"' not in html
    assert 'id="header"' not in html


def test_the_sidebar_can_be_turned_off(admin, monkeypatch):
    from django.contrib import admin as django_admin

    monkeypatch.setattr(django_admin.site, "enable_nav_sidebar", False, raising=False)
    html = text(admin.get("/admin/"))
    assert 'id="sidebar"' not in html
    assert 'id="branding"' in html
    assert 'id="toggle-nav-sidebar"' not in html


def test_right_to_left(admin):
    html = text(admin.get("/admin/", headers={"accept-language": "ar"}))
    assert 'lang="ar" dir="rtl"' in html


@pytest.mark.parametrize("url", ["/admin/", "/admin/library/", "/admin/login/", "/admin/password_change/"])
def test_nothing_is_inline(admin, client, url):
    html = text(admin.get(url))
    assert not INLINE_HANDLER.search(html)
    assert not INLINE_STYLE.search(html)
    assert "<style" not in html
    assert all("src=" in tag for tag in re.findall(r"<script[^>]*>", html))


@pytest.mark.skipif(VERSION < (6, 0), reason="Django has a policy since 6.0")
def test_every_asset_has_the_nonce(admin):
    response = admin.get("/admin/")
    nonce = re.search(r"'nonce-([^']+)'", response["Content-Security-Policy"])[1]
    tags = re.findall(r"<(?:script|link)[^>]*>", text(response))
    assert tags
    assert all(f'nonce="{nonce}"' in tag for tag in tags)


def test_logout_page(admin):
    response = admin.post(reverse("admin:logout"))
    assert "Log in again" in text(response)
    assert 'id="sidebar"' not in text(response)
