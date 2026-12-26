"""What all filters share: they have form fields, and the list puts them into one form with a button."""

from collections.abc import Iterator
from typing import Any

from django import forms
from django.contrib import admin
from django.core.validators import EMPTY_VALUES
from django.http import HttpRequest


def given_values(values: Any) -> list[Any]:
    """The values that filter something. A form also sends its empty fields."""
    return [
        value for value in (values if isinstance(values, list) else [values]) if value not in EMPTY_VALUES
    ]


class FormFilter:
    """Base of all filters here. The list puts filters with `has_form` into its form."""

    template = "basecoat_admin/filters/fields.html"
    has_form = True

    def get_fields(self, changelist: Any = None) -> dict[str, forms.Field]:
        raise NotImplementedError

    def get_form(self, changelist: Any = None, data: Any = None) -> forms.Form:
        form = forms.Form(self.request.GET if data is None else data, auto_id="filter_%s")
        form.fields.update(self.get_fields(changelist))
        return form

    def choices(self, changelist: Any) -> Iterator[dict[str, Any]]:
        yield {"form": self.get_form(changelist)}


class FormFieldFilter(FormFilter):
    """For filters of a model field."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        given = {name: given_values(values) for name, values in self.used_parameters.items()}
        self.used_parameters = {name: values for name, values in given.items() if values}


class InputFilter(FormFilter, admin.SimpleListFilter):
    """Base of own filters without a list of choices."""

    def has_output(self) -> bool:
        return True

    def lookups(self, request: HttpRequest, model_admin: Any) -> tuple[()]:
        return ()
