"""Adds Basecoat's classes to the widgets of a form, whatever admin class it comes from."""

from django import forms
from django.contrib.admin.widgets import AutocompleteMixin, FilteredSelectMultiple, RelatedFieldWidgetWrapper

from ..domain.widgets import WidgetKind, merge_classes, style_for

# The template of these widgets puts `class` on the surrounding element too, so they get their own template.
_CHOICE_TEMPLATES = {
    "django/forms/widgets/radio.html",
    "django/forms/widgets/checkbox_select.html",
}
_CHOICES = "admin/widgets/radio.html"
_NOT_TEXT = {"button", "color", "hidden", "image", "radio", "range", "reset", "submit"}


def kind_of(widget: forms.Widget) -> WidgetKind:
    if widget.is_hidden or isinstance(widget, AutocompleteMixin | FilteredSelectMultiple):
        return WidgetKind.OTHER  # Select2 and the dual list build their own markup.
    if isinstance(widget, forms.RadioSelect | forms.CheckboxSelectMultiple):
        return WidgetKind.OTHER
    if isinstance(widget, forms.CheckboxInput):
        return WidgetKind.CHECKBOX
    if isinstance(widget, forms.FileInput):
        return WidgetKind.FILE
    if isinstance(widget, forms.Textarea):
        return WidgetKind.TEXTAREA
    if isinstance(widget, forms.Select):
        return WidgetKind.SELECT
    if isinstance(widget, forms.widgets.Input) and widget.input_type not in _NOT_TEXT:
        return WidgetKind.INPUT
    return WidgetKind.OTHER


def name_widget(widget: forms.Widget, label: object) -> None:
    """A name for a field in a table, where only the head of the column says what it is."""
    if isinstance(widget, RelatedFieldWidgetWrapper):
        widget = widget.widget
    if not isinstance(widget, forms.RadioSelect | forms.CheckboxSelectMultiple):  # Their choices have names.
        widget.attrs.setdefault("aria-label", str(label))


def style_widget(widget: forms.Widget) -> None:
    """Safe to call on the widgets of a form instance: Django copies them for every form."""
    if isinstance(widget, RelatedFieldWidgetWrapper):
        style_widget(widget.widget)
        # The wrapper keeps a copy of the attributes and passes nothing on, so the inner widget is enough.
        return
    if isinstance(widget, forms.MultiWidget):
        for part in widget.widgets:
            style_widget(part)
        return
    if widget.template_name in _CHOICE_TEMPLATES:
        widget.template_name = _CHOICES
    style = style_for(kind_of(widget))
    if style.css_class:
        widget.attrs["class"] = merge_classes(widget.attrs.get("class"), style.css_class)
    for name, value in style.attrs.items():
        widget.attrs.setdefault(name, value)
