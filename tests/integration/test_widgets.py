"""The widgets that projects choose themselves."""

import json

import pytest
from django import forms
from django.http import QueryDict
from django.template import engines
from example.shop.models import Category, Product

from basecoat_admin.adapters.styling import style_widget
from basecoat_admin.contrib.forms.widgets import ArrayWidget
from basecoat_admin.widgets import (
    AdminColorInputWidget,
    AdminExpandableTextareaWidget,
    AdminPrefixSuffixInputWidget,
    AdminRadioCardsWidget,
    AdminTextInputWidget,
    BooleanSwitchWidget,
)


def render(widget, value=None, name="x", **attrs) -> str:
    style_widget(widget)
    return " ".join(widget.render(name, value, attrs).split())


def test_simple_widgets():
    assert 'type="checkbox" name="x" role="switch" class="input"' in render(BooleanSwitchWidget(), True)
    assert 'class="vTextField input"' in render(AdminTextInputWidget())
    area = render(AdminExpandableTextareaWidget({"rows": 4}), "a")
    assert 'rows="4"' in area
    assert "data-autogrow" in area
    assert 'class="vLargeTextField textarea"' in area


def test_radio_cards():
    html = render(AdminRadioCardsWidget({"class": "own"}, choices=[("a", "A"), ("b", "B")]), "b", id="id_x")
    assert '<div id="id_x" class="choices radio-cards own">' in html
    assert html.count("checked") == 1


def test_colour():
    widget = AdminColorInputWidget()
    widget.is_required = True
    assert render(widget, "#ff0000", id="id_x") == '<input type="color" name="x" value="#ff0000" id="id_x">'
    # A browser cannot leave this field empty, so an empty value has to be visible.
    assert 'name="x-none" class="input" checked> No colour' in render(widget, "")
    widget.is_required = False
    assert 'name="x-none" class="input"> No colour' in render(widget, "#ff0000")
    assert 'name="x-none" class="input" checked> No colour' in render(widget)


def test_answer_of_a_colour():
    class Form(forms.Form):
        colour = forms.CharField(required=False, widget=AdminColorInputWidget)

    def answer(data, initial=""):
        form = Form(QueryDict(data), initial={"colour": initial})
        assert form.is_valid()
        return form.cleaned_data["colour"], form.has_changed()

    assert answer("colour=%23000000&colour-none=on") == ("", False)
    assert answer("colour=%23000000") == ("#000000", True)
    assert answer("colour=%23ff0000&colour-none=on", "#ff0000") == ("", True)
    assert answer("colour=%23ff0000", "#ff0000") == ("#ff0000", False)


# Text beside a field


def test_prefix_and_suffix():
    widget = AdminPrefixSuffixInputWidget({"prefix": "<€>", "suffix_icon": "percent", "class": "own"})
    html = render(widget, "3", id="id_x")
    assert '<span data-align="start">&lt;€&gt;</span>' in html
    assert '<span data-align="end"><svg' in html
    assert '<input type="text" name="x" value="3" class="own" id="id_x">' in html


def test_only_a_suffix():
    html = render(AdminPrefixSuffixInputWidget({"suffix": "g"}))
    assert (
        html
        == '<div class="input-group"> <input type="text" name="x"> <span data-align="end">g</span> </div>'
    )


# Lists


def values(html: str) -> list[str]:
    return [part.split('"')[0] for part in html.split(' value="')[1:]]


@pytest.mark.parametrize(
    ("value", "expected"),
    [("a,b", ["a", "b"]), (["a", "b"], ["a", "b"]), (("a",), ["a"]), ("", []), (None, [])],
)
def test_array(value, expected):
    html = render(ArrayWidget(), value, id="id_x")
    assert values(html) == expected
    # One empty field at least, for the script to copy
    assert html.count('type="text" name="x"') == max(len(expected), 1)
    assert html.count('class="input"') == max(len(expected), 1)
    assert '<div class="array" id="id_x">' in html


def test_array_with_choices():
    html = render(ArrayWidget(choices=[("a", "A"), ("b", "B")]), ["b"])
    assert html.count("<select") == 1
    assert '<option value="b" selected>B</option>' in html
    assert '<option value="">' in html
    assert 'type="number"' in render(ArrayWidget(forms.NumberInput), [1])


class ArrayFormField(forms.CharField):
    """Joins the values like the form field of PostgreSQL's `ArrayField`, which needs psycopg."""

    def prepare_value(self, value):
        return ",".join(map(str, value)) if isinstance(value, list) else value

    def to_python(self, value):
        return value


@pytest.mark.parametrize("submitted", [False, True])
def test_array_keeps_values_with_a_comma(submitted):
    class Form(forms.Form):
        tags = ArrayFormField(widget=ArrayWidget)

    stored, sent = ["new", "a,b"], ["c,d", ""]
    form = Form({"tags": sent} if submitted else None, initial={"tags": stored})
    template = engines["django"].from_string("{% load basecoat_admin %}{{ form.tags|styled }}")
    assert values(template.render({"form": form})) == (["c,d"] if submitted else stored)
    # Without values
    assert values(template.render({"form": Form()})) == []


def test_answer_of_an_array():
    data = QueryDict("x=a&x=&x=b,c&x=+")
    assert ArrayWidget().value_from_datadict(data, {}, "x") == ["a", "b,c"]
    assert ArrayWidget(as_json=True).value_from_datadict(data, {}, "x") == '["a", "b,c"]'
    assert ArrayWidget().value_from_datadict({"x": ["a"]}, {}, "x") == ["a"]
    assert ArrayWidget().value_from_datadict({}, {}, "x") == []
    assert ArrayWidget().value_omitted_from_data(QueryDict("y=1"), {}, "x")
    assert not ArrayWidget().value_omitted_from_data(QueryDict("x="), {}, "x")


def test_answer_of_an_array_keeps_the_type_of_json():
    def answer(widget, query):
        return json.loads(widget.value_from_datadict(QueryDict(query), {}, "x"))

    numbers = ArrayWidget(forms.NumberInput, as_json=True)
    assert answer(numbers, "x=38&x=-1.5&x=&x=1e2&x=many&x=1e999") == [38, -1.5, 100.0, "many", "1e999"]
    assert [type(value) for value in answer(numbers, "x=38&x=1.5")] == [int, float]
    assert answer(ArrayWidget(as_json=True), "x=38") == ["38"]
    choices = [(1, "One"), ("More", [(2, "Two"), ("3", "Three")])]
    assert answer(ArrayWidget(choices=choices, as_json=True), "x=1&x=2&x=3&x=4") == [1, 2, "3", "4"]
    # An untouched field is no change.
    field = forms.JSONField(widget=numbers)
    assert not field.has_changed([38, 39], numbers.value_from_datadict(QueryDict("x=38&x=39"), {}, "x"))


@pytest.mark.parametrize(("value", "expected"), [('["a", "b"]', ["a", "b"]), ('"a"', ["a"]), ("a,", ["a,"])])
def test_array_of_json(value, expected):
    assert values(render(ArrayWidget(as_json=True), value)) == expected


# In the admin


@pytest.fixture
def product(db):
    category = Category.objects.create(name="Tea")
    return Product.objects.create(
        name="Pot", sku="P1", price="28.50", category=category, tags=["gift", "a,b"]
    )


def test_form_of_a_product(admin, product):
    url = f"/admin/shop/product/{product.pk}/change/"
    html = " ".join(admin.get(url).content.decode().split())
    assert '<span data-align="start">€</span> <input type="text" name="price" value="28.50"' in html
    assert html.count('type="text" name="tags"') == 2
    assert 'name="tags" value="a,b" aria-label="Value" class="input"' in html
    # A widget with several fields cannot have one label.
    assert "<legend>Tags</legend>" in html
    prefix = "shop-attachment-content_type-object_id"
    data = {"name": "", "sku": "P1", "price": "30", "stock": 1, "sold": "shop", "tags": ["new", "", "a,b"]}
    data |= {f"{prefix}-TOTAL_FORMS": 0, f"{prefix}-INITIAL_FORMS": 0}
    # The values survive a mistake.
    html = " ".join(admin.post(url, data).content.decode().split())
    assert html.count('type="text" name="tags"') == 2
    assert 'name="tags" value="new" aria-label="Value" class="input"' in html
    assert admin.post(url, data | {"name": "Teapot"}).status_code == 302
    product.refresh_from_db()
    assert (product.tags, product.sold, product.price) == (["new", "a,b"], "shop", 30)
    admin.post(url, data | {"name": "Teapot", "tags": [""]})
    product.refresh_from_db()
    assert product.tags == []
