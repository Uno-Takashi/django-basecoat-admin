from typing import Any

from django import forms


class DropdownCheckboxes(forms.CheckboxSelectMultiple):
    """Checkboxes that open below a line with the chosen values. A `<select multiple>` needs the Ctrl key."""

    template_name = "basecoat_admin/filters/dropdown_checkboxes.html"

    def get_context(self, name: str, value: Any, attrs: dict[str, Any] | None) -> dict[str, Any]:
        context = super().get_context(name, value, attrs)
        options = [option for _group, options, _index in context["widget"]["optgroups"] for option in options]
        context["chosen"] = [option["label"] for option in options if option["selected"]]
        return context


class SliderInput(forms.NumberInput):
    input_type = "range"


class DateInput(forms.DateInput):
    """The date field of the browser. It always sends ISO dates."""

    input_type = "date"

    def __init__(self, attrs: dict[str, Any] | None = None) -> None:
        super().__init__(attrs, format="%Y-%m-%d")


class TimeInput(forms.TimeInput):
    input_type = "time"
