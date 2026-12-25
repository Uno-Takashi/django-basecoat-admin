import json
import math
from typing import Any

from django import forms
from django.forms import BoundField
from django.utils.choices import flatten_choices
from django.utils.translation import gettext


def _number(text: str) -> int | float | str:
    """What is no number stays a text, for the validation of the field."""
    for read in (int, float):
        try:
            number = read(text)
        except ValueError:
            continue
        return number if math.isfinite(number) else text
    return text


class ArrayWidget(forms.MultiWidget):
    """One field per value, for PostgreSQL's `ArrayField`. `choices` turns the fields into selects.

    With `as_json=True` it edits a list in a `JSONField`. The values are texts, those of
    `choices`, or numbers with `forms.NumberInput`.
    """

    template_name = "admin/widgets/basecoat_array.html"
    use_fieldset = True

    def __init__(
        self, widget_class: type[forms.Widget] | None = None, *, as_json: bool = False, **kwargs: Any
    ) -> None:
        self.as_json = as_json
        self.choices = kwargs.pop("choices", None)
        self.widget_class = widget_class
        self.values: list[Any] | None = None
        super().__init__([self._part()], attrs=kwargs.pop("attrs", None))

    def bind(self, field: BoundField) -> None:
        """Take the values from the form: `ArrayField` joins them with commas, even if one has a comma."""
        value = field.initial
        if field.form.is_bound:
            value = field.field.bound_data(field.data, value)
        self.values = value if isinstance(value, list) and not self.as_json else None

    def _part(self) -> forms.Widget:
        if self.widget_class is not None:
            return self.widget_class()
        if self.choices is not None:
            return forms.Select(choices=[("", "---------"), *self.choices])
        return forms.TextInput()

    def decompress(self, value: Any) -> list[Any]:
        if isinstance(value, str) and self.as_json:
            try:
                value = json.loads(value)
            except json.JSONDecodeError:
                value = [value]
            return value if isinstance(value, list) else [value]
        if isinstance(value, str):
            return value.split(",") if value else []
        return list(value or ())

    def get_context(self, name: str, value: Any, attrs: dict[str, Any] | None) -> dict[str, Any]:
        values = self.decompress(value) if self.values is None else self.values
        styled = self.widgets[0].attrs
        self.widgets = [self._part() for _ in range(max(len(values), 1))]
        for widget in self.widgets:
            widget.is_required = False
            widget.attrs = {"aria-label": gettext("Value"), **widget.attrs, **styled}
        self.widgets_names = [""] * len(self.widgets)
        return super().get_context(name, values, {**(attrs or {}), "required": False})

    def value_from_datadict(self, data: Any, files: Any, name: str) -> Any:
        values = data.getlist(name) if hasattr(data, "getlist") else data.get(name) or []
        values = [value for value in values if value.strip()]
        return json.dumps([self._typed(value) for value in values]) if self.as_json else values

    def _typed(self, text: str) -> Any:
        """JSON knows the difference between a number and a text."""
        if self.widget_class is not None:
            return _number(text) if issubclass(self.widget_class, forms.NumberInput) else text
        return next((value for value, _ in flatten_choices(self.choices or ()) if str(value) == text), text)

    def value_omitted_from_data(self, data: Any, files: Any, name: str) -> bool:
        return name not in data
