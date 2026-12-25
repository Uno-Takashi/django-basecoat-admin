"""Basecoat's classes on the widgets of any form."""

import pytest
from django import forms
from django.contrib.admin import widgets as admin_widgets

from basecoat_admin.adapters.styling import style_widget


@pytest.mark.parametrize(
    ("widget", "expected"),
    [
        (forms.TextInput(), "input"),
        (forms.NumberInput(), "input"),
        (forms.EmailInput(), "input"),
        (forms.URLInput(), "input"),
        (forms.PasswordInput(), "input"),
        (forms.SearchInput(), "input"),
        (forms.TelInput(), "input"),
        (forms.DateInput(), "input"),
        (forms.FileInput(), "input"),
        (forms.CheckboxInput(), "input"),
        (forms.Textarea(), "textarea"),
        (forms.Select(), "select"),
        (forms.SelectMultiple(), "select"),
        (forms.NullBooleanSelect(), "select"),
        (admin_widgets.AdminTextInputWidget(), "vTextField input"),
        (admin_widgets.AdminIntegerFieldWidget(), "vIntegerField input"),
        (forms.TextInput({"class": "input own"}), "input own"),
        (forms.HiddenInput(), None),
        (forms.ColorInput(), None),
        (forms.TextInput({"type": "range"}), None),
        (admin_widgets.FilteredSelectMultiple("x", False), None),
    ],
)
def test_classes(widget, expected):
    style_widget(widget)
    style_widget(widget)  # Twice makes no difference.
    assert widget.attrs.get("class") == expected


def test_parts_of_a_split_widget():
    widget = admin_widgets.AdminSplitDateTime()
    style_widget(widget)
    assert [part.attrs["class"] for part in widget.widgets] == ["vDateField input", "vTimeField input"]


def test_widgets_that_render_themselves_are_left_alone():
    widget = forms.Widget()  # Without a template
    style_widget(widget)
    assert widget.attrs == {}
