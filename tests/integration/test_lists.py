"""Lists of plain Django admin classes."""

import re

import pytest
from django import VERSION
from django.contrib import admin as django_admin
from django.template import Context, Template
from example.library.models import Author, Book, Genre

LIST = "/admin/library/book/"


def text(response):
    return response.content.decode()


@pytest.fixture
def books(db):
    author = Author.objects.create(name="Jane Austen")
    return [
        Book.objects.create(
            title=title,
            slug=title.lower(),
            author=author,
            price=10 + n,
            in_print=n % 2 == 0,
            published=f"{1815 + n}-12-20",
        )
        for n, title in enumerate(("Emma", "Persuasion", "Sanditon"))
    ]


def test_table(admin, books):
    html = text(admin.get(LIST))
    assert '<table id="result_list" class="table">' in html
    assert 'id="action-toggle" class="input"' in html
    assert html.count('class="action-select input"') == 3
    assert re.search(r'name="form-0-price"[^>]*class="[^"]*\binput\b', html)
    assert "icon-yes" in html
    assert 'name="_save"' in html


def test_hooks_of_the_scripts(admin, books):
    """What Django's actions.js looks for."""
    html = text(admin.get(LIST))
    assert 'id="changelist-form"' in html
    assert re.search(r'<button type="submit"[^>]*name="index" value="0"', html)
    assert re.search(r'<button type="submit"[^>]*name="index" value="1"', html)
    assert 'data-actions-icnt="3"' in html
    assert 'class="select-across"' in html
    assert re.search(r'<input type="submit" name="_save"', html)
    assert "admin/js/actions.js" in html
    assert 'data-filter-title="format"' in html


def test_selecting_all_pages(admin, books, monkeypatch):
    monkeypatch.setattr(django_admin.site._registry[Book], "list_per_page", 2)
    html = text(admin.get(LIST))
    assert 'class="question hidden"' in html
    assert "Select all 3 books" in html
    assert re.search(r'<a href="\?p=2" class="btn"[^>]*>2</a>', html)
    assert 'rel="next"' in html
    assert 'rel="prev"' not in html
    last = text(admin.get(LIST, {"p": 2}))
    assert 'rel="prev"' in last
    assert 'rel="next"' not in last


def test_run_an_action(admin, books):
    response = admin.post(
        LIST,
        {"action": "out_of_print", "_selected_action": [books[0].pk], "index": "0", "select_across": "0"},
        follow=True,
    )
    assert "1 books are out of print." in text(response)
    assert not Book.objects.get(pk=books[0].pk).in_print


def editable(books, price):
    data = {"form-TOTAL_FORMS": 1, "form-INITIAL_FORMS": 1, "_save": "1"}
    return {**data, "form-0-id": books[0].pk, "form-0-price": price}


def test_edit_in_the_list(admin, books):
    url = f"{LIST}?id={books[0].pk}"
    response = admin.post(url, editable(books, "3.50"), follow=True)
    assert "1 book was changed successfully." in text(response)
    html = text(admin.post(url, editable(books, "abc")))
    assert 'class="alert errornote"' in html
    assert 'class="errorlist"' in html
    assert re.search(r'name="form-0-price"[^>]*aria-invalid="true"', html)


def test_sorting(admin, books):
    html = text(admin.get(LIST, {"o": "2.-1"}))
    assert html.count('aria-sort="ascending"') == 1
    assert html.count('aria-sort="descending"') == 1
    assert html.count('class="sortremove"') == 2
    assert 'class="sortpriority"' in html


def test_search(admin, books):
    html = text(admin.get(LIST, {"q": "Emma", "in_print__exact": "1"}))
    assert 'value="Emma" id="searchbar"' in html
    assert '<input type="hidden" name="in_print__exact" value="1">' in html
    assert "1 result" in html
    assert 'aria-describedby="searchbar_helptext"' in html


def test_nothing_found(admin, books):
    html = text(admin.get(LIST, {"q": "nothing"}))
    assert 'class="empty"' in html
    assert "Nothing matches" in html
    assert 'id="result_list"' not in html


def test_filters(admin, books):
    html = text(admin.get(LIST, {"in_print__exact": "1"}))
    assert "Clear all filters" in html
    assert "Show counts" in html
    assert re.search(
        r'<li class="selected"><a href="[^"]*in_print__exact=1[^"]*" aria-current="true">Yes', html
    )
    assert "Hide counts" in text(admin.get(LIST, {"_facets": "True"}))


def test_places_of_the_filters(admin, books, monkeypatch):
    sheet, filters = '<dialog class="sheet" id="changelist-filter-sheet"', 'id="changelist-filter"'
    html = text(admin.get(LIST))
    assert 'data-open-dialog="changelist-filter-sheet"' in html
    # Beside the list. The script moves them into the sheet when there is no room.
    assert html.index('filter-panel">') < html.index(filters) < html.index(sheet)
    monkeypatch.setattr(django_admin.site._registry[Book], "list_filter_sheet", True, raising=False)
    html = text(admin.get(LIST))
    assert 'data-open-dialog="changelist-filter-sheet"' in html
    assert 'filter-panel">' not in html
    assert html.index(sheet) < html.index(filters)


def test_date_hierarchy(admin, books):
    html = text(admin.get(LIST))
    assert re.search(r'<a href="\?published__year=1815"', html)
    assert 'class="btn date-back"' in text(admin.get(LIST, {"published__year": 1815}))


def test_names_are_escaped(admin, db):
    Genre.objects.create(name="<script>alert(1)</script>")
    Genre.objects.create(name='class="action-select"')
    html = text(admin.get("/admin/library/genre/"))
    assert "<script>alert(1)" not in html
    assert "class=&quot;action-select&quot;" in html


def test_a_popup_list(admin, books):
    html = text(admin.get(LIST, {"_popup": "1", "_to_field": "id"}))
    assert f'data-popup-opener="{books[0].pk}"' in html
    assert "_popup=1" in html


def test_tabs(admin, configure, db):
    configure(
        TABS=[
            {
                "models": ["library.author", {"name": "library.genre", "detail": True}],
                "items": [
                    {"title": "All authors", "link": "/admin/library/author/"},
                    {"title": "All genres", "link": "/admin/library/genre/"},
                ],
            }
        ]
    )
    html = text(admin.get("/admin/library/author/"))
    assert re.search(r'<a href="/admin/library/author/" aria-current="page">All authors</a>', html)
    assert "All authors" not in text(admin.get("/admin/library/genre/"))
    assert "All authors" not in text(admin.get("/admin/library/author/?_popup=1"))


def test_tabs_on_forms_and_own_pages(admin, superuser, rf, configure):
    link = {"title": "All genres", "link": "/admin/library/genre/"}
    configure(
        TABS=[
            {"models": [{"name": "library.genre", "detail": True}], "items": [link]},
            {"page": "report", "items": [{"title": "By week", "link": "/week/"}]},
        ]
    )
    assert "All genres" in text(admin.get("/admin/library/genre/add/"))
    assert "All genres" not in text(admin.get("/admin/library/author/add/"))
    request = rf.get("/week/")
    request.user = superuser
    context = Context(django_admin.site.each_context(request))
    page = Template('{% load basecoat_admin %}{% tab_list "report" %}').render(context)
    assert '<a href="/week/" aria-current="page">By week</a>' in page
    assert "All genres" not in page
    assert "By week" not in Template('{% load basecoat_admin %}{% tab_list "x" %}').render(context)


def test_the_list_without_permission_to_add(client, django_user_model, books):
    from django.contrib.auth.models import Permission

    clerk = django_user_model.objects.create_user("clerk", is_staff=True)
    clerk.user_permissions.add(Permission.objects.get(codename="view_book"))
    client.force_login(clerk)
    html = text(client.get(LIST))
    assert "addlink" not in html
    assert 'name="_save"' not in html
    assert "Emma" in html


@pytest.mark.skipif(VERSION < (6, 0), reason="Django has a policy since 6.0")
def test_every_asset_has_the_nonce(admin, books):
    html = text(admin.get(LIST))
    assert all("nonce=" in tag for tag in re.findall(r"<(?:script|link)[^>]*>", html))


def test_nothing_is_inline(admin, books):
    html = text(admin.get(LIST))
    assert "<style" not in html
    assert not re.search(r"<[^>]+\s(on[a-z]+|style)\s*=", html)


def test_a_list_in_a_template_of_a_project(admin, books, monkeypatch, settings, tmp_path):
    """It knows only the tags of Django."""
    (tmp_path / "list.html").write_text(
        """{% extends "admin/base_site.html" %}{% load admin_list %}
{% block content %}{% result_list cl %}{% endblock %}"""
    )
    settings.TEMPLATES = [{**options, "DIRS": [tmp_path, *options["DIRS"]]} for options in settings.TEMPLATES]
    monkeypatch.setattr(django_admin.site._registry[Book], "change_list_template", "list.html")
    html = text(admin.get(LIST))
    assert 'id="result_list"' in html
    assert "Persuasion" in html
