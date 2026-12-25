"""Adds Basecoat's classes to the widgets of a form, whatever admin class it comes from."""

from django import forms
from django.contrib.admin.widgets import AutocompleteMixin, FilteredSelectMultiple, RelatedFieldWidgetWrapper

# The template of these widgets puts `class` on the surrounding element too, so they get their own template.
_CHOICE_TEMPLATES = {
    "django/forms/widgets/radio.html",
    "django/forms/widgets/checkbox_select.html",
}
_CHOICES = "admin/widgets/radio.html"
_NOT_FIELDS = {None, "button", "color", "hidden", "image", "radio", "range", "reset", "submit"}


def merge_classes(current: str | None, added: str) -> str:
    """Add classes, keeping the order and dropping repetitions."""
    return " ".join(dict.fromkeys(f"{current or ''} {added}".split()))


def css_class(widget: forms.Widget) -> str:
    """Basecoat's class for a widget. Select2, the dual list and groups of choices have their own markup."""
    if widget.is_hidden or isinstance(
        widget, AutocompleteMixin | FilteredSelectMultiple | forms.RadioSelect | forms.CheckboxSelectMultiple
    ):
        return ""
    if isinstance(widget, forms.Textarea):
        return "textarea"
    if isinstance(widget, forms.Select):
        return "select"
    return "input" if getattr(widget, "input_type", None) not in _NOT_FIELDS else ""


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
    if getattr(widget, "template_name", None) in _CHOICE_TEMPLATES:
        widget.template_name = _CHOICES
    if added := css_class(widget):
        widget.attrs["class"] = merge_classes(widget.attrs.get("class"), added)
