"""Filters with a text field."""

from typing import Any

from django import forms
from django.contrib import admin

from .base import FormFieldFilter, InputFilter


class TextFilter(InputFilter):
    """An own filter with `queryset()`, as a text field."""

    def value(self) -> str | None:
        return super().value() or None

    def get_fields(self, changelist: Any = None) -> dict[str, forms.Field]:
        widget = forms.TextInput({"aria-label": self.title})
        return {self.parameter_name: forms.CharField(label="", required=False, widget=widget)}


class FieldTextFilter(FormFieldFilter, admin.FieldListFilter):
    """Finds a text anywhere in a field."""

    @property
    def lookup_kwarg(self) -> str:
        return f"{self.field_path}__icontains"

    def expected_parameters(self) -> list[str]:
        return [self.lookup_kwarg]

    def get_fields(self, changelist: Any = None) -> dict[str, forms.Field]:
        widget = forms.TextInput({"aria-label": self.title})
        return {self.lookup_kwarg: forms.CharField(label="", required=False, widget=widget)}
