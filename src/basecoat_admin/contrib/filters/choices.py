"""Filters with a choice of values."""

from collections.abc import Iterator
from functools import cached_property
from typing import Any

from django import forms
from django.contrib import admin
from django.contrib.admin.widgets import AutocompleteSelect, AutocompleteSelectMultiple
from django.core.exceptions import ValidationError
from django.core.validators import EMPTY_VALUES
from django.db.models import IntegerField
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from .base import FormFieldFilter, FormFilter, given_values
from .widgets import DropdownCheckboxes


class ChoiceFilter(FormFilter):
    multiple = False
    widget: type[forms.Widget] = forms.RadioSelect
    all_option: tuple[str, Any] | None = ("", _("All"))

    @property
    def parameter(self) -> str:
        return getattr(self, "lookup_kwarg", None) or self.parameter_name

    def options(self) -> Iterator[tuple[Any, Any, str]]:
        """Value, text and the name of its count."""
        raise NotImplementedError

    def value(self) -> Any:
        """The chosen value or `None`; a list if there can be several."""
        values = given_values(self.used_parameters.get(self.parameter))
        if self.multiple:
            return values
        return values[-1] if values else None

    def get_fields(self, changelist: Any = None) -> dict[str, forms.Field]:
        options = [option for option in self.options() if option[0] not in EMPTY_VALUES]
        if changelist is not None and changelist.add_facets:
            counts = self.get_facet_queryset(changelist)
            choices = [(value, f"{text} ({counts.get(key, '-')})") for value, text, key in options]
        else:
            choices = [(value, text) for value, text, _key in options]
        if self.all_option and not self.multiple:
            choices.insert(0, self.all_option)
        field_class = forms.MultipleChoiceField if self.multiple else forms.ChoiceField
        widget = self.widget(attrs={"aria-label": self.title} if self.widget is forms.Select else None)
        return {self.parameter: field_class(label="", required=False, choices=choices, widget=widget)}


class RadioFilter(ChoiceFilter, admin.SimpleListFilter):
    """An own filter with `lookups()` and `queryset()`, as radio buttons."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if self.parameter in self.used_parameters:
            self.used_parameters[self.parameter] = self.request.GET.getlist(self.parameter)

    def options(self) -> Iterator[tuple[Any, Any, str]]:
        for index, (value, text) in enumerate(self.lookup_choices):
            yield value, text, f"{index}__c"


class CheckboxFilter(RadioFilter):
    """`value()` is a list."""

    multiple = True
    widget = forms.CheckboxSelectMultiple


class DropdownFilter(RadioFilter):
    widget = forms.Select


class MultipleDropdownFilter(RadioFilter):
    """`value()` is a list."""

    multiple = True
    widget = DropdownCheckboxes


class ChoicesRadioFilter(ChoiceFilter, FormFieldFilter, admin.ChoicesFieldListFilter):
    def options(self) -> Iterator[tuple[Any, Any, str]]:
        for index, (value, text) in enumerate(self.field.flatchoices):
            yield value, text, f"{index}__c"


class ChoicesCheckboxFilter(ChoicesRadioFilter):
    multiple = True
    widget = forms.CheckboxSelectMultiple


class ChoicesDropdownFilter(ChoicesRadioFilter):
    widget = forms.Select


class MultipleChoicesDropdownFilter(ChoicesRadioFilter):
    multiple = True
    widget = DropdownCheckboxes


class BooleanRadioFilter(ChoiceFilter, FormFieldFilter, admin.BooleanFieldListFilter):
    def options(self) -> Iterator[tuple[Any, Any, str]]:
        texts = dict(self.field.flatchoices)
        yield "1", texts.get(True, _("Yes")), "true__c"
        yield "0", texts.get(False, _("No")), "false__c"


class RelatedCheckboxFilter(ChoiceFilter, FormFieldFilter, admin.RelatedFieldListFilter):
    multiple = True
    widget = forms.CheckboxSelectMultiple

    def options(self) -> Iterator[tuple[Any, Any, str]]:
        for value, text in self.lookup_choices:
            yield value, text, f"{value}__c"


class RelatedDropdownFilter(RelatedCheckboxFilter):
    multiple = False
    widget = forms.Select


class MultipleRelatedDropdownFilter(RelatedCheckboxFilter):
    widget = DropdownCheckboxes


class AllValuesCheckboxFilter(ChoiceFilter, FormFieldFilter, admin.AllValuesFieldListFilter):
    multiple = True
    widget = forms.CheckboxSelectMultiple

    def options(self) -> Iterator[tuple[Any, Any, str]]:
        for index, value in enumerate(self.lookup_choices):
            yield value, value, f"{index}__c"


class AutocompleteSelectFilter(FormFieldFilter, admin.RelatedFieldListFilter):
    """Searches the related objects. Their admin needs `search_fields`."""

    multiple = False

    def __init__(
        self, field: Any, request: HttpRequest, params: Any, model: Any, model_admin: Any, field_path: str
    ) -> None:
        self.model_admin = model_admin
        super().__init__(field, request, params, model, model_admin, field_path)

    def has_output(self) -> bool:
        return True

    def field_choices(self, field: Any, request: HttpRequest, model_admin: Any) -> list[tuple[Any, Any]]:
        return []

    @cached_property
    def widget(self) -> Any:
        attrs = {"aria-label": self.title}
        if getattr(self.model_admin, "list_filter_sheet", False):
            attrs["data-dropdown-parent"] = "#changelist-filter-results"  # The page below is inert.
        widget_class = AutocompleteSelectMultiple if self.multiple else AutocompleteSelect
        return widget_class(self.field, self.model_admin.admin_site, attrs=attrs)

    @property
    def media(self) -> forms.Media:
        return self.widget.media

    def get_form(self, changelist: Any = None, data: Any = None) -> forms.Form:
        """Without values that no object can have, such as a number that the database cannot store."""
        data = (self.request.GET if data is None else data).copy()
        values = data.getlist(self.lookup_kwarg)
        data.setlist(self.lookup_kwarg, [value for value in values if self._is_possible(value)])
        return super().get_form(changelist, data)

    def _is_possible(self, value: str) -> bool:
        key = self.field.target_field
        while key.is_relation:
            key = key.target_field
        try:
            value = key.to_python(value)
            if isinstance(key, IntegerField):
                key.run_validators(value)
        except ValidationError:
            return False
        return True

    def get_fields(self, changelist: Any = None) -> dict[str, forms.Field]:
        field_class = forms.ModelMultipleChoiceField if self.multiple else forms.ModelChoiceField
        field = field_class(
            self.field.remote_field.model._default_manager.all(),
            label="",
            required=False,
            to_field_name=self.field.target_field.name,
            widget=self.widget,
        )
        return {self.lookup_kwarg: field}


class AutocompleteSelectMultipleFilter(AutocompleteSelectFilter):
    multiple = True
