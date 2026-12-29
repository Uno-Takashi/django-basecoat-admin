"""Deletion, history, users and the pages around passwords."""

import re

import pytest
from django import VERSION
from django.contrib.admin import ModelAdmin, site
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.auth.models import AnonymousUser, Permission, User
from django.contrib.auth.tokens import default_token_generator
from django.contrib.contenttypes.models import ContentType
from django.shortcuts import render
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.utils.translation import override
from example.library.models import Author, Book, Copy

from basecoat_admin import compat

pytestmark = pytest.mark.django_db

BOOKS = "/admin/library/book/"


def text(response) -> str:
    return response.content.decode()


@pytest.fixture
def book() -> Book:
    author = Author.objects.create(name="Jane Austen")
    return Book.objects.create(title="Emma", slug="emma", author=author, price=10, published="1815-12-23")


def test_delete_confirmation(admin, book):
    Copy.objects.create(book=book, shelf="A-1")
    page = text(admin.get(f"{BOOKS}{book.pk}/delete/"))
    assert f"“{book}”" in page
    assert "delete-confirmation" in page
    assert "Copies: 1" in page
    assert re.search(r'<ul id="deleted-objects"><li>Book: <a href="[^"]+">Emma</a><ul>', page)
    assert "admin/js/cancel.js" in page
    assert "cancel-link" in page

    admin.post(f"{BOOKS}{book.pk}/delete/", {"post": "yes"})
    assert not Book.objects.exists()


def test_delete_keeps_the_popup(admin, book):
    page = text(admin.get(f"{BOOKS}{book.pk}/delete/?_popup=1&_to_field=id"))
    assert '<input type="hidden" name="_popup" value="1">' in page
    assert '<input type="hidden" name="_to_field" value="id">' in page


def test_delete_escapes_the_name(admin, book):
    Book.objects.update(title="<b>Emma</b> & 100%")
    page = text(admin.get(f"{BOOKS}{book.pk}/delete/"))
    assert "“&lt;b&gt;Emma&lt;/b&gt; &amp; 100%”" in page
    assert "<b>Emma" not in page


def test_delete_of_protected_objects(admin, book):
    page = text(admin.get(f"/admin/library/author/{book.author.pk}/delete/"))
    assert "would require deleting the following protected related objects" in page
    assert '<ul id="deleted-objects"><li>Book: ' in page
    assert 'name="post"' not in page


def test_delete_without_permission_for_related_objects(client, book):
    Copy.objects.create(book=book, shelf="A-1")
    user = User.objects.create_user("clerk", password="x", is_staff=True)
    user.user_permissions.set(Permission.objects.filter(codename__in=["view_book", "delete_book"]))
    client.force_login(user)
    page = text(client.get(f"{BOOKS}{book.pk}/delete/"))
    assert "your account doesn't have permission to delete the following types of objects" in page
    assert 'name="post"' not in page


def test_delete_selected(admin, book):
    chosen = {"action": "delete_selected", "_selected_action": [book.pk], "index": "0"}
    page = text(admin.post(BOOKS, chosen))
    assert "Are you sure you want to delete the selected book?" in page
    assert f'<input type="hidden" name="_selected_action" value="{book.pk}">' in page
    admin.post(BOOKS, {**chosen, "post": "yes"})
    assert not Book.objects.exists()


@pytest.mark.parametrize(("limit", "shown", "rest"), [(None, 4, None), (2, 2, 2), (0, 0, None)])
def test_long_lists_of_objects_are_shortened(admin, book, monkeypatch, limit, shown, rest):
    if not hasattr(ModelAdmin, "delete_confirmation_max_display"):
        pytest.skip("needs Django 6.1")
    monkeypatch.setattr(site._registry[Book], "delete_confirmation_max_display", limit)
    for number in range(3):
        Copy.objects.create(book=book, shelf=f"A-{number}")
    page = text(admin.get(f"{BOOKS}{book.pk}/delete/"))
    objects = re.search(r'<ul id="deleted-objects">.*?</ul>\s*</section>', page, re.S)
    assert bool(objects) is (limit != 0)
    if objects:
        assert objects[0].count("<li>") == shown + bool(rest)
    assert (f"…and {rest} more objects." in page) is bool(rest)


def log(book, count: int) -> None:
    user = User.objects.get(username="boss")
    kind = ContentType.objects.get_for_model(Book)
    LogEntry.objects.bulk_create(
        LogEntry(
            user=user, content_type=kind, object_id=book.pk, action_flag=CHANGE, change_message=f"No. {n}"
        )
        for n in range(count)
    )


def test_history(admin, book):
    url = f"{BOOKS}{book.pk}/history/"
    assert "have a change history" in text(admin.get(url))
    log(book, 1)
    page = text(admin.get(url))
    assert "No. 0" in page
    assert "1 entry" in " ".join(page.split())
    assert 'href="?p=' not in page


def test_history_with_pages(admin, book):
    log(book, 150)
    page = text(admin.get(f"{BOOKS}{book.pk}/history/?p=2"))
    assert re.search(r'<a href="" [^>]*aria-current="page">2</a>', page)
    assert 'href="?p=1"' in page
    assert "150 entries" in " ".join(page.split())


def test_new_user(admin):
    page = text(admin.get("/admin/auth/user/add/"))
    assert "you’ll be able to edit more user options" in page
    assert "admin/css/unusable_password_field.css" in page
    assert 'id="id_usable_password"' in page


def test_password_of_a_user(admin, superuser):
    url = f"/admin/auth/user/{superuser.pk}/password/"
    page = text(admin.get(url))
    assert page.index('id="id_usable_password"') < page.index('id="id_password1"')
    assert 'name="set-password"' in page
    assert 'name="unset-password"' in page
    assert "Please correct" in text(admin.post(url, {"usable_password": "true"}))

    superuser.set_unusable_password()
    superuser.save()
    admin.force_login(superuser)
    page = text(admin.get(url))
    assert "<strong>enable</strong>" in page
    assert 'name="unset-password"' not in page


@pytest.mark.parametrize("address", ["", "done/"])
def test_password_reset_of_somebody_who_is_signed_in(admin, address):
    assert " outside" in text(admin.get(f"/admin/password_reset/{address}"))


def test_a_popup_answers_its_opener(admin):
    response = admin.post("/admin/library/genre/add/?_popup=1", {"name": "Poetry", "_popup": "1"})
    page = text(response)
    assert 'id="django-admin-popup-response-constants"' in page
    assert "admin/js/popup_response.js" in page
    assert "Poetry" in page
    if VERSION >= (6, 0):
        assert re.search(r'<script [^>]*nonce="[^"]+"', page)


def test_password_reset(client, superuser):
    page = text(client.get("/admin/password_reset/"))
    assert 'class="outside ' in page
    assert re.search(r'<input type="email"[^>]*class="input"', page)
    assert "Please correct" not in page
    response = client.post("/admin/password_reset/", {"email": "nobody@example.com"}, follow=True)
    assert "emailed you instructions" in text(response)

    key = {
        "uidb64": urlsafe_base64_encode(force_bytes(superuser.pk)),
        "token": default_token_generator.make_token(superuser),
    }
    response = client.get(reverse("password_reset_confirm", kwargs=key), follow=True)
    page = text(response)
    assert "Enter new password" in page
    assert 'name="new_password2"' in page
    new = {"new_password1": "a-good-one-7", "new_password2": "a-good-one-7"}
    assert "Password reset complete" in text(client.post(response.redirect_chain[-1][0], new, follow=True))
    assert client.login(username="boss", password="a-good-one-7")
    assert "link was invalid" in text(client.get("/reset/MQ/x-y/"))


def test_logout(admin):
    page = text(admin.post("/admin/logout/"))
    assert "Thanks for spending some quality time" in page
    assert "Log in again" in page
    assert 'id="sidebar"' not in page


@pytest.mark.parametrize("name", ["404", "500", "invalid_setup"])
def test_error_pages(rf, name):
    from django.template.loader import render_to_string

    page = render_to_string(f"admin/{name}.html", {"title": "Problem"}, rf.get("/"))
    assert "basecoat_admin/css/" in page


def test_texts_that_differ_between_versions():
    with override("ja"):
        assert compat.django_text("Not in any catalogue", "Home") == "ホーム"
        assert compat.django_text("Home", "Delete") == "ホーム"
    assert compat.django_text("Newest", "Older") == "Newest"


@pytest.mark.parametrize(
    ("context", "is_staff", "is_outside"),
    [({}, True, False), ({}, False, True), ({"has_permission": False}, True, True)],
)
def test_the_width_of_a_page_without_the_variables_of_the_admin(rf, superuser, context, is_staff, is_outside):
    request = rf.get("/")
    request.user = superuser if is_staff else AnonymousUser()
    page = render(request, "admin/base_site.html", context)
    assert ('class="outside ' in text(page)) is is_outside
