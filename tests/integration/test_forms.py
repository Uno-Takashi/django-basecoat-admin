"""Forms of plain Django admin classes."""

import datetime
import re
from unittest import mock

import pytest
from django import VERSION, forms
from django.contrib import admin as django_admin
from django.contrib.admin.widgets import RelatedFieldWidgetWrapper
from django.contrib.auth.models import Permission
from django.utils.timezone import make_aware
from django.utils.translation import override
from example.library.models import Author, Book, Copy, Genre, Loan, Review


def text(response):
    return response.content.decode()


@pytest.fixture
def book(db):
    author = Author.objects.create(name="Jane Austen")
    book = Book.objects.create(title="Emma", slug="emma", author=author, price=10, published="1815-12-23")
    book.genres.add(Genre.objects.create(name="Classic"))
    Copy.objects.create(book=book, shelf="AUS-1")
    Review.objects.create(book=book, reviewer="Noor", rating=4, text="Fine")
    return book


@pytest.fixture
def form(admin, book):
    return text(admin.get(f"/admin/library/book/{book.pk}/change/"))


def test_fieldsets(form):
    assert form.count('<fieldset class="module aligned card') == 3
    assert "What <b>customers</b> see." in form
    assert "<details><summary>" in form
    assert 'class="form-row flex-container form-multiline field-price field-in_print"' in form
    assert 'class="form-row field-title"' in form


def test_widgets(form):
    for name, css_class in (("title", "vTextField input"), ("summary", "vLargeTextField textarea")):
        assert re.search(
            rf'name="{name}"[^>]*class="{css_class}"|class="{css_class}"[^>]*name="{name}"', form
        )
    assert re.search(r'<input type="radio" name="format" class="input" value="hardcover"', form)
    assert re.search(r'<input type="checkbox" name="in_print"[^>]*class="input"', form)
    assert 'class="btn related-widget-wrapper-link add-related"' in form
    assert 'data-href-template="/admin/library/author/__fk__/change/?_to_field=id&amp;_popup=1' in form
    assert "admin-autocomplete" in form


def test_help_and_labels(form):
    assert re.search(r'<label for="id_title" class="required">Title</label>', form)
    assert 'id="id_in_print_helptext">Can still be ordered' in form
    assert '<legend class="required">Format</legend>' in form
    assert re.search(r'<span class="field-label">Created</span>\s*<div class="readonly">', form)


def test_hooks_of_the_scripts(form):
    assert 'id="book_form"' in form
    assert 'id="django-admin-form-add-constants"' in form
    assert 'id="django-admin-prepopulated-fields-constants"' in form
    for prefix, kind in (("copies", "tabular"), ("reviews", "stacked")):
        assert re.search(
            rf'class="js-inline-admin-formset inline-group" id="{prefix}-group" data-inline-type="{kind}" '
            r'data-inline-formset="\{',
            form,
        )
        assert f'id="{prefix}-empty"' in form
        assert f'id="{prefix}-0"' in form
    assert re.search(r'<tr class="form-row has_original" id="copies-0">', form)
    assert re.search(r'class="inline-related has_original" id="reviews-0"', form)


def test_the_first_submit_button_saves(form):
    """The Enter key presses it."""
    form = form[form.index('id="book_form"') :]
    first = re.search(r'<(?:input|button) type="submit"[^>]*>', form)[0]
    assert 'name="_save"' in first


def test_save(admin, book):
    data = {
        "title": "Emma",
        "slug": "emma",
        "author": book.author_id,
        "format": "paperback",
        "price": "12.50",
        "published": "1815-12-23",
        "copies-TOTAL_FORMS": 2,
        "copies-INITIAL_FORMS": 1,
        "copies-0-id": book.copies.get().pk,
        "copies-0-book": book.pk,
        "copies-0-DELETE": "on",
        "copies-1-shelf": "AUS-2",
        "copies-1-book": book.pk,
        "reviews-TOTAL_FORMS": 0,
        "reviews-INITIAL_FORMS": 0,
        "_continue": "1",
    }
    url = f"/admin/library/book/{book.pk}/change/"
    html = text(admin.post(url, data, follow=True))
    assert "was changed successfully" in html
    assert list(book.copies.values_list("shelf", flat=True)) == ["AUS-2"]

    html = text(admin.post(url, {**data, "title": "", "price": "abc", "copies-1-shelf": ""}))
    assert 'class="alert errornote"' in html
    assert re.search(r'name="title"[^>]*aria-invalid="true"', html)
    assert html.count('data-invalid="true"') == 2
    assert "This field is required." in html
    assert "<title>Error: " in html


def test_add(admin, db):
    html = text(admin.get("/admin/library/book/add/"))
    assert 'data-model-name="book"' in html
    assert 'class="object-tools"' not in html
    assert "deletelink" not in html


def test_date_time_and_raw_id(admin, book):
    due = make_aware(datetime.datetime(2026, 5, 4, 18))
    loan = Loan.objects.create(copy=book.copies.get(), reader="Sam", due=due)
    html = text(admin.get(f"/admin/library/loan/{loan.pk}/change/"))
    assert re.search(r'name="due_0"[^>]*class="vDateField input"', html)
    assert re.search(r'name="due_1"[^>]*class="vTimeField input"', html)
    assert 'class="btn related-lookup"' in html
    assert re.search(r'<strong><a href="/admin/library/copy/\d+/change/">', html)


def test_view_only(client, django_user_model, book):
    clerk = django_user_model.objects.create_user("clerk", is_staff=True)
    clerk.user_permissions.add(Permission.objects.get(codename="view_book"))
    client.force_login(clerk)
    html = text(client.get(f"/admin/library/book/{book.pk}/change/"))
    assert 'class="btn closelink"' in html
    assert 'name="_save"' not in html
    assert 'class="readonly">Emma</div>' in html


def test_popup(admin, db):
    html = text(admin.get("/admin/library/author/add/?_popup=1&_to_field=id"))
    assert '<input type="hidden" name="_popup" value="1">' in html
    assert 'id="sidebar"' not in html


def test_the_user_form_of_django(admin, superuser):
    html = text(admin.get(f"/admin/auth/user/{superuser.pk}/change/"))
    assert 'class="vTextField input"' in html
    html = text(admin.get("/admin/auth/user/add/"))
    assert re.search(r'name="password1"[^>]*class="input"', html)


def test_values_are_escaped(admin, book):
    Author.objects.filter(pk=book.author_id).update(name="<img src=x onerror=alert(1)>")
    Copy.objects.update(shelf="<b>shelf</b>")
    html = text(admin.get(f"/admin/library/book/{book.pk}/change/"))
    assert "<img src=x" not in html
    assert "<b>shelf</b>" not in html


@pytest.mark.skipif(VERSION < (6, 0), reason="Django has a policy since 6.0")
def test_every_asset_has_the_nonce(form):
    assert all("nonce=" in tag for tag in re.findall(r"<(?:script|link)[^>]*>", form))


def test_nothing_is_inline(form):
    assert "<style" not in form
    assert not re.search(r"<[^>]+\s(on[a-z]+|style)\s*=", form)


def test_choices_with_groups(db):
    from django import forms

    from basecoat_admin.adapters.styling import style_widget

    widget = forms.CheckboxSelectMultiple(
        choices=[("Fruit", [("a", "<Apple>")]), ("b", "Bread")], attrs={"data-x": "1", "disabled": True}
    )
    style_widget(widget)
    html = widget.render("food", ["b"], {"id": "id_food"})
    assert "<legend>Fruit</legend>" in html
    assert "&lt;Apple&gt;" in html
    assert re.search(r'name="food" class="input" value="b" data-x="1" disabled id="id_food_1" checked', html)


@pytest.mark.skipif(VERSION < (6, 1), reason="Actions above forms are new in Django 6.1")
def test_actions_above_the_form(admin, book, monkeypatch):
    from django.contrib import admin as django_admin
    from django.contrib.admin import ActionLocation

    @django_admin.action(description="Print a label", location=ActionLocation.CHANGE_FORM)
    def print_label(modeladmin, request, queryset):
        modeladmin.message_user(request, f"Printed {queryset.get()}")

    monkeypatch.setattr(django_admin.site._registry[Book], "actions", [print_label])
    url = f"/admin/library/book/{book.pk}/change/"
    html = text(admin.get(url))
    assert "Print a label" in html
    assert re.search(rf'<input type="hidden" name="_selected_action" value="{book.pk}">', html)
    first = re.search(r'<(?:input|button) type="submit"[^>]*>', html[html.index('id="book_form"') :])[0]
    assert 'name="_save"' in first
    done = admin.post(
        url, {"CHANGE_FORM-action": "print_label", "_selected_action": book.pk, "index": "0"}, follow=True
    )
    assert "Printed Emma" in text(done)


def test_fields_in_tables_have_a_name(admin, book):
    html = admin.get(f"/admin/library/book/{book.pk}/change/").text
    assert re.search(r'<input[^>]*name="copies-0-shelf"[^>]*aria-label="Shelf"', html)
    assert re.search(r'<input[^>]*name="copies-0-DELETE"[^>]*aria-label="Delete"', html)


def test_a_field_for_a_file_has_a_name(admin):
    html = admin.get("/admin/library/book/add/").text
    [field] = re.findall(r'<input[^>]*name="cover"[^>]*>', html)
    # Since Django 6.0 the field is a group with a legend.
    assert ('aria-label="Cover"' if VERSION >= (6, 0) else 'id="id_cover"') in field
    assert ('<label for="id_cover"' in html) == (VERSION < (6, 0))


def test_labels_only_lead_to_fields_that_exist(admin, superuser):
    html = admin.get(f"/admin/auth/user/{superuser.pk}/change/").text
    assert "algorithm" in html  # The summary of the password has no field.
    ids = set(re.findall(r' id="([^"]+)"', html))
    assert set(re.findall(r'<label for="([^"]*)"', html)) <= ids


def test_names_of_related_objects_with_quotation_marks():
    field = Book._meta.get_field("author")
    widget = RelatedFieldWidgetWrapper(
        forms.Select(), field.remote_field, django_admin.site, can_add_related=True, can_change_related=True
    )
    with override("ru"), mock.patch.object(Author._meta, "verbose_name", 'A "&" B'):
        html = widget.render("author", None, {"id": "id_author"})
    titles = re.findall(r'title="([^"]*)"', html)
    assert titles == re.findall(r'<span class="sr-only">([^<]*)</span>', html)
    assert len(titles) == 2
    assert all("A &quot;&amp;&quot; B" in title for title in titles)
    assert "&amp;_popup=1" in html
