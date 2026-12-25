"""Filters with form fields, for `list_filter`. Names and parameters are those of django-unfold.

They share one form with a button, so several can be set at once, and they mix with Django's own filters.
"""

import datetime
import decimal
from collections.abc import Iterator, Mapping
from functools import cached_property
from typing import Any

from django import forms
from django.conf import settings
from django.contrib import admin
from django.contrib.admin.widgets import AutocompleteSelect, AutocompleteSelectMultiple
from django.core.validators import EMPTY_VALUES
from django.db import models
from django.http import HttpRequest
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .widgets import DateInput, DropdownCheckboxes, SliderInput, TimeInput

__all__ = [
    "AllValuesCheckboxFilter",
    "AutocompleteSelectFilter",
    "AutocompleteSelectMultipleFilter",
    "BooleanRadioFilter",
    "CheckboxFilter",
    "ChoicesCheckboxFilter",
    "ChoicesDropdownFilter",
    "ChoicesRadioFilter",
    "DropdownFilter",
    "FieldTextFilter",
    "MultipleChoicesDropdownFilter",
    "MultipleDropdownFilter",
    "MultipleRelatedDropdownFilter",
    "RadioFilter",
    "RangeDateFilter",
    "RangeDateTimeFilter",
    "RangeNumericFilter",
    "RangeNumericListFilter",
    "RelatedCheckboxFilter",
    "RelatedDropdownFilter",
    "SingleNumericFilter",
    "SliderNumericFilter",
    "TextFilter",
]


def _given(values: Any) -> list[Any]:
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
        given = {name: _given(values) for name, values in self.used_parameters.items()}
        self.used_parameters = {name: values for name, values in given.items() if values}


# One of several values, or some of them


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
        given = _given(self.used_parameters.get(self.parameter))
        return given if self.multiple else (given[-1] if given else None)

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

    def value(self) -> Any:
        given = _given(self.used_parameters.get(self.lookup_kwarg))
        return given if self.multiple else (given[-1] if given else None)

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


# Text


class TextFilter(FormFilter, admin.SimpleListFilter):
    """An own filter with `queryset()`, as a text field."""

    def has_output(self) -> bool:
        return True

    def lookups(self, request: HttpRequest, model_admin: Any) -> tuple[()]:
        return ()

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

    def value(self) -> str | None:
        return (_given(self.used_parameters.get(self.lookup_kwarg)) or [None])[-1]

    def get_fields(self, changelist: Any = None) -> dict[str, forms.Field]:
        widget = forms.TextInput({"aria-label": self.title})
        return {self.lookup_kwarg: forms.CharField(label="", required=False, widget=widget)}


# Numbers and dates. What cannot be read filters nothing, and the field says why.


class TypedFilter(FormFieldFilter, admin.FieldListFilter):
    parameter_name: str | None = None
    model_fields: tuple[type[models.Field], ...] = ()

    def __init__(self, field: Any, *args: Any, **kwargs: Any) -> None:
        if not isinstance(field, self.model_fields):
            raise TypeError(f"{type(self).__name__} does not support {type(field).__name__}.")
        super().__init__(field, *args, **kwargs)

    @property
    def parameter(self) -> str:
        return self.parameter_name or self.field_path

    def expected_parameters(self) -> list[str]:
        return [f"{self.parameter}_from", f"{self.parameter}_to"]

    def lookups_from(self, values: Mapping[str, Any]) -> dict[str, Any]:
        return _range_lookups(self.parameter, self.parameter, values)

    def queryset(self, request: HttpRequest, queryset: models.QuerySet) -> models.QuerySet:
        return queryset.filter(**self.lookups_from(_valid_values(self.get_form())))


def _valid_values(form: forms.Form) -> dict[str, Any]:
    form.is_valid()
    return {name: value for name, value in form.cleaned_data.items() if value not in EMPTY_VALUES}


def _range_lookups(lookup: str, parameter: str, values: Mapping[str, Any]) -> dict[str, Any]:
    ends = {"gte": f"{parameter}_from", "lte": f"{parameter}_to"}
    return {f"{lookup}__{end}": values[name] for end, name in ends.items() if name in values}


def _number_field(field: models.Field | None) -> type[forms.Field]:
    if isinstance(field, models.IntegerField):
        return forms.IntegerField
    return forms.FloatField if isinstance(field, models.FloatField) else forms.DecimalField


_NUMBERS = (models.DecimalField, models.IntegerField, models.FloatField)


class SingleNumericFilter(TypedFilter):
    model_fields = _NUMBERS

    def expected_parameters(self) -> list[str]:
        return [self.parameter]

    def lookups_from(self, values: Mapping[str, Any]) -> dict[str, Any]:
        return dict(values)

    def get_fields(self, changelist: Any = None) -> dict[str, forms.Field]:
        widget = forms.NumberInput({"aria-label": self.title})
        return {self.parameter: _number_field(self.field)(label="", required=False, widget=widget)}


class RangeNumericFilter(TypedFilter):
    model_fields = _NUMBERS

    def get_fields(self, changelist: Any = None) -> dict[str, forms.Field]:
        field_class = _number_field(self.field)
        return {
            f"{self.parameter}_from": field_class(label=_("From"), required=False),
            f"{self.parameter}_to": field_class(label=_("To"), required=False),
        }


class RangeNumericListFilter(FormFilter, admin.SimpleListFilter):
    """A range over an annotation. `parameter_name` is the name of the annotation."""

    def __init__(self, request: HttpRequest, params: Any, model: Any, model_admin: Any) -> None:
        super().__init__(request, params, model, model_admin)
        for name in self.expected_parameters():
            if name in params:
                self.used_parameters[name] = params.pop(name)

    def has_output(self) -> bool:
        return True

    def lookups(self, request: HttpRequest, model_admin: Any) -> tuple[()]:
        return ()

    def expected_parameters(self) -> list[str]:
        return [f"{self.parameter_name}_from", f"{self.parameter_name}_to"]

    def get_fields(self, changelist: Any = None) -> dict[str, forms.Field]:
        return {
            f"{self.parameter_name}_from": forms.DecimalField(label=_("From"), required=False),
            f"{self.parameter_name}_to": forms.DecimalField(label=_("To"), required=False),
        }

    def queryset(self, request: HttpRequest, queryset: models.QuerySet) -> models.QuerySet:
        values = _valid_values(self.get_form())
        return queryset.filter(**_range_lookups(self.parameter_name, self.parameter_name, values))


class SliderNumericFilter(RangeNumericFilter):
    """Two sliders between the smallest and the largest value. `STEP` sets their steps."""

    STEP: Any = None

    def __init__(
        self, field: Any, request: HttpRequest, params: Any, model: Any, model_admin: Any, field_path: str
    ) -> None:
        super().__init__(field, request, params, model, model_admin, field_path)
        self.model_admin = model_admin

    @cached_property
    def bounds(self) -> tuple[Any, Any]:
        queryset = self.model_admin.get_queryset(self.request).order_by()
        found = queryset.aggregate(low=models.Min(self.parameter), high=models.Max(self.parameter))
        if isinstance(self.field, models.DecimalField):  # SQLite counts with floats: 6.90000000000000
            digits = decimal.Decimal(10) ** -self.field.decimal_places
            return tuple(value if value is None else value.quantize(digits) for value in found.values())
        return found["low"], found["high"]

    @property
    def step(self) -> Any:
        if self.STEP:
            return self.STEP
        if isinstance(self.field, models.DecimalField):
            return f"{10**-self.field.decimal_places:.{self.field.decimal_places}f}"
        return "any" if isinstance(self.field, models.FloatField) else 1

    def has_output(self) -> bool:
        low, high = self.bounds
        return low != high

    def choices(self, changelist: Any) -> Iterator[dict[str, Any]]:
        low, high = self.bounds
        names = self.expected_parameters()
        data = dict(zip(names, (low, high), strict=True)) | _valid_values(self.get_form())
        form = self.get_form(changelist, data)
        for name, idle in zip(names, (low, high), strict=True):
            # At its end a slider filters nothing, and the script leaves it out of the address.
            form.fields[name].widget = SliderInput(
                {"min": low, "max": high, "step": self.step, "data-idle": idle, "class": "input"}
            )
        yield {"form": form}


class RangeDateFilter(TypedFilter):
    model_fields = (models.DateField,)

    def lookups_from(self, values: Mapping[str, Any]) -> dict[str, Any]:
        has_time = isinstance(self.field, models.DateTimeField)
        return _range_lookups(
            f"{self.parameter}__date" if has_time else self.parameter, self.parameter, values
        )

    def get_fields(self, changelist: Any = None) -> dict[str, forms.Field]:
        return {
            f"{self.parameter}_from": forms.DateField(label=_("From"), required=False, widget=DateInput),
            f"{self.parameter}_to": forms.DateField(label=_("To"), required=False, widget=DateInput),
        }


class RangeDateTimeFilter(TypedFilter):
    """Without a time, the days count from their beginning to their end."""

    model_fields = (models.DateTimeField,)

    def expected_parameters(self) -> list[str]:
        return [f"{self.parameter}_{end}_{part}" for end in ("from", "to") for part in (0, 1)]

    def lookups_from(self, values: Mapping[str, Any]) -> dict[str, Any]:
        lookups = {}
        for end, lookup, default in (("from", "gte", datetime.time.min), ("to", "lte", datetime.time.max)):
            if day := values.get(f"{self.parameter}_{end}_0"):
                moment = datetime.datetime.combine(day, values.get(f"{self.parameter}_{end}_1", default))
                try:
                    if settings.USE_TZ:
                        moment = timezone.make_aware(moment).astimezone(datetime.UTC)
                except OverflowError:  # The first and the last day that Python knows
                    continue
                lookups[f"{self.parameter}__{lookup}"] = moment
        return lookups

    def get_fields(self, changelist: Any = None) -> dict[str, forms.Field]:
        fields: dict[str, forms.Field] = {}
        for end, label in (("from", _("From")), ("to", _("To"))):
            widget = TimeInput({"aria-label": f"{label}, {_('Time')}"})
            fields[f"{self.parameter}_{end}_0"] = forms.DateField(
                label=label, required=False, widget=DateInput
            )
            fields[f"{self.parameter}_{end}_1"] = forms.TimeField(label="", required=False, widget=widget)
        return fields
