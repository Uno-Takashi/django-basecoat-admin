import re

import pytest
from django import VERSION, forms
from django.contrib.admin.widgets import AdminDateWidget
from django.template import Context, Template
from django.utils.safestring import mark_safe

from basecoat_admin import compat


class DateForm(forms.Form):
    day = forms.DateField(widget=AdminDateWidget)

    class Media:
        css = {"all": ["own.css"]}


class Request:
    csp_nonce = "from-the-request"


def render(source, **context):
    return Template("{% load basecoat_admin %}" + source).render(Context(context))


def test_nonce_from_django():
    assert render("{% nonce %}", csp_nonce="abc") == 'nonce="abc"'


def test_nonce_from_django_csp():
    assert render("{% nonce %}", request=Request()) == 'nonce="from-the-request"'


def test_no_nonce_without_a_policy():
    assert render("{% nonce %}") == ""


def test_media_gets_the_nonce_on_every_tag():
    html = render("{% media_with_nonce form.media %}", form=DateForm(), csp_nonce="a&b")
    assert html.count("<script") >= 2
    assert html.count("<link") == 1
    assert html.count('nonce="a&amp;b"') == html.count("<script") + html.count("<link")


def test_media_without_a_nonce_is_unchanged():
    form = DateForm()
    assert render("{% media_with_nonce form.media %}", form=form) == str(form.media)
    assert render("{% media_with_nonce media %}", media="") == ""


def test_icon():
    html = render('{% icon "person" "size-4" %}')
    assert html.startswith("<svg ")
    assert 'class="size-4"' in html
    assert 'aria-hidden="true"' in html
    assert render("{% icon None %}") == ""
    assert render('{% icon "no-such-icon" %}') == render('{% icon "circle" %}')


def test_icon_escapes_the_class():
    assert "<script>" not in render("{% icon 'x' css %}", css='"><script>')


def test_empty_objects_get_a_placeholder():
    assert compat.object_display("") == "-"
    assert compat.object_display("Book") == "Book"


NESTED = ["Author: <b>", ["Book: 1", ["Copy: 1", "Copy: 2"], "Book: 2"], mark_safe("<a>x</a>")]


def test_nested_list():
    html = compat.nested_list(NESTED)
    assert html.count("<li>") == html.count("</li>") == 6
    assert html.count("<ul>") == 2
    assert "&lt;b&gt;" in html
    assert "<a>x</a>" in html


def test_nested_list_is_shortened():
    html = compat.nested_list(NESTED, 2)
    assert "Book: 1" in html
    assert "Copy" not in html
    assert "…and 4 more objects." in html
    assert compat.nested_list(NESTED, 0) == ""


@pytest.mark.skipif(VERSION < (6, 1), reason="Django 6.1 has this built in")
@pytest.mark.parametrize("limit", [None, 1, 3, 100])
def test_nested_list_counts_like_django(limit):
    from django.contrib.admin.templatetags.admin_filters import truncated_unordered_list

    def text(html):
        return re.sub(r"\s+", "", html).replace("<ul></ul>", "")

    assert text(compat.nested_list(NESTED, limit)) == text(truncated_unordered_list(NESTED, limit))
