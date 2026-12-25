"""Widgets with a look of their own. Ordinary widgets need no replacement: the theme styles them by itself."""

from collections.abc import Mapping
from typing import Any

from django import forms
from django.contrib.admin import widgets


class AdminTextInputWidget(widgets.AdminTextInputWidget):
    """The usual text field, for projects that name it."""


class BooleanSwitchWidget(forms.CheckboxInput):
    """A switch instead of a checkbox."""

    def __init__(self, attrs: Mapping[str, Any] | None = None, check_test: Any = None) -> None:
        super().__init__({"role": "switch", **(attrs or {})}, check_test)


class AdminColorInputWidget(forms.TextInput):
    """The browser's own colour picker. Its value looks like `#4f46e5`.

    A browser cannot leave this field empty and sends black instead. A box beside it stands for "no colour".
    """

    input_type = "color"
    template_name = "admin/widgets/basecoat_color.html"

    def _none(self, name: str) -> str:
        return f"{name}-none"

    def get_context(self, name: str, value: Any, attrs: dict[str, Any] | None) -> dict[str, Any]:
        context = super().get_context(name, value, attrs)
        if not value or not self.is_required:
            context["widget"]["none"] = {"name": self._none(name), "checked": not value}
        return context

    def value_from_datadict(self, data: Any, files: Any, name: str) -> Any:
        return "" if self._none(name) in data else super().value_from_datadict(data, files, name)


class AdminExpandableTextareaWidget(widgets.AdminTextareaWidget):
    """Starts with two lines and grows with its content."""

    def __init__(self, attrs: Mapping[str, Any] | None = None) -> None:
        super().__init__({"rows": 2, "data-autogrow": "", **(attrs or {})})


class AdminPrefixSuffixInputWidget(forms.TextInput):
    """A text field with fixed text or an icon at its sides: `{"prefix": "€", "suffix_icon": "percent"}`."""

    template_name = "admin/widgets/basecoat_affix.html"
    _KEYS = ("prefix", "suffix", "prefix_icon", "suffix_icon")

    def __init__(self, attrs: Mapping[str, Any] | None = None) -> None:
        attrs = dict(attrs or {})
        self.affixes = {key: attrs.pop(key) for key in self._KEYS if key in attrs}
        super().__init__(attrs)

    def get_context(self, name: str, value: Any, attrs: dict[str, Any] | None) -> dict[str, Any]:
        context = super().get_context(name, value, attrs)
        widget = context["widget"]
        # The frame belongs to the group around the field.
        classes = [part for part in widget["attrs"].get("class", "").split() if part != "input"]
        widget["attrs"]["class"] = " ".join(classes) or False
        widget.update(self.affixes)
        return context


class AdminRadioCardsWidget(forms.RadioSelect):
    """Radio buttons as cards."""

    template_name = "admin/widgets/radio.html"

    def __init__(self, attrs: Mapping[str, Any] | None = None, choices: Any = ()) -> None:
        attrs = dict(attrs or {})
        attrs["class"] = f"radio-cards {attrs.get('class', '')}".strip()
        super().__init__(attrs, choices)
