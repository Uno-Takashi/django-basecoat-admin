"""Filters for numbers and dates. What cannot be read filters nothing, and the field says why."""

import datetime
import decimal
import math
from collections.abc import Iterator, Mapping
from functools import cached_property
from typing import Any

from django import forms
from django.conf import settings
from django.contrib import admin
from django.core.validators import EMPTY_VALUES
from django.db import models
from django.http import HttpRequest
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy

from .base import FormFieldFilter, InputFilter
from .widgets import DateInput, SliderInput, TimeInput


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
        return _range_names(self.parameter)

    def lookups_from(self, values: Mapping[str, Any]) -> dict[str, Any]:
        return _range_lookups(self.parameter, self.parameter, values)

    def queryset(self, request: HttpRequest, queryset: models.QuerySet) -> models.QuerySet:
        return queryset.filter(**self.lookups_from(valid_values(self.get_form())))


def valid_values(form: forms.Form) -> dict[str, Any]:
    form.is_valid()
    return {name: value for name, value in form.cleaned_data.items() if value not in EMPTY_VALUES}


def _range_names(parameter: str) -> list[str]:
    return [f"{parameter}_from", f"{parameter}_to"]


_NUMBERS_FROM_TO = (pgettext_lazy("number", "From"), pgettext_lazy("number", "To"))
_DATES_FROM_TO = (pgettext_lazy("date", "From"), pgettext_lazy("date", "To"))


def _range_fields(
    parameter: str, labels: tuple[Any, Any], field: type[forms.Field], **options: Any
) -> dict[str, forms.Field]:
    return {
        name: field(label=label, required=False, **options)
        for name, label in zip(_range_names(parameter), labels, strict=True)
    }


def _range_lookups(lookup: str, parameter: str, values: Mapping[str, Any]) -> dict[str, Any]:
    ends = zip(("gte", "lte"), _range_names(parameter), strict=True)
    return {f"{lookup}__{end}": values[name] for end, name in ends if name in values}


class NumberField(forms.DecimalField):
    """Without a limit, a short text such as `1E+999999` is a number that takes minutes to calculate with."""

    def __init__(self, **options: Any) -> None:
        super().__init__(max_digits=100, **options)


def _number_field(field: models.Field | None) -> type[forms.Field]:
    if isinstance(field, models.IntegerField):
        return forms.IntegerField
    return forms.FloatField if isinstance(field, models.FloatField) else NumberField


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
        return _range_fields(self.parameter, _NUMBERS_FROM_TO, _number_field(self.field))


class RangeNumericListFilter(InputFilter):
    """A range over an annotation. `parameter_name` is the name of the annotation."""

    def __init__(self, request: HttpRequest, params: Any, model: Any, model_admin: Any) -> None:
        super().__init__(request, params, model, model_admin)
        for name in self.expected_parameters():
            if name in params:
                self.used_parameters[name] = params.pop(name)

    def expected_parameters(self) -> list[str]:
        return _range_names(self.parameter_name)

    def get_fields(self, changelist: Any = None) -> dict[str, forms.Field]:
        return _range_fields(self.parameter_name, _NUMBERS_FROM_TO, NumberField)

    def queryset(self, request: HttpRequest, queryset: models.QuerySet) -> models.QuerySet:
        values = valid_values(self.get_form())
        return queryset.filter(**_range_lookups(self.parameter_name, self.parameter_name, values))


class SliderNumericFilter(RangeNumericFilter):
    """Two sliders between the smallest and the largest value. `STEP` sets their steps."""

    STEP: Any = None

    def __init__(
        self, field: Any, request: HttpRequest, params: Any, model: Any, model_admin: Any, field_path: str
    ) -> None:
        super().__init__(field, request, params, model, model_admin, field_path)
        self.model_admin = model_admin

    @property
    def _decimal_places(self) -> int | None:
        """A field may leave them open from Django 6.1 on."""
        return getattr(self.field, "decimal_places", None)

    @cached_property
    def bounds(self) -> tuple[Any, Any]:
        queryset = self.model_admin.get_queryset(self.request).order_by()
        found = queryset.aggregate(low=models.Min(self.parameter), high=models.Max(self.parameter))
        if self._decimal_places is not None:
            # SQLite calculates with floats and answers 6.90000000000000.
            digits = decimal.Decimal(10) ** -self._decimal_places
            exact = decimal.Context(prec=decimal.MAX_PREC)
            return tuple(
                value if value is None else value.quantize(digits, context=exact) for value in found.values()
            )
        return found["low"], found["high"]

    @property
    def ends(self) -> tuple[Any, Any]:
        """The bounds, the upper one on a whole step. A slider cannot stand between two steps."""
        low, high = self.bounds
        if not self.STEP:
            return low, high
        first, last, step = (decimal.Decimal(str(value)) for value in (low, high, self.STEP))
        return low, first + math.ceil((last - first) / step) * step

    @property
    def step(self) -> Any:
        if self.STEP:
            return self.STEP
        if (places := self._decimal_places) is not None:
            return f"{10**-places:.{places}f}"
        return 1 if isinstance(self.field, models.IntegerField) else "any"

    def has_output(self) -> bool:
        low, high = self.bounds
        return low != high

    def choices(self, changelist: Any) -> Iterator[dict[str, Any]]:
        low, high = self.ends
        names = self.expected_parameters()
        data = dict(zip(names, (low, high), strict=True)) | valid_values(self.get_form())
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
        return _range_fields(self.parameter, _DATES_FROM_TO, forms.DateField, widget=DateInput)


def _moment(day: datetime.date, time: datetime.time) -> datetime.datetime | None:
    """In UTC if the project uses time zones. `None` beyond the first and the last day that Python knows."""
    moment = datetime.datetime.combine(day, time)
    if not settings.USE_TZ:
        return moment
    try:
        return timezone.make_aware(moment).astimezone(datetime.timezone.utc)
    except OverflowError:
        return None


class RangeDateTimeFilter(TypedFilter):
    """Without a time, the days count from their beginning to their end."""

    model_fields = (models.DateTimeField,)

    def expected_parameters(self) -> list[str]:
        return [f"{self.parameter}_{end}_{part}" for end in ("from", "to") for part in (0, 1)]

    def lookups_from(self, values: Mapping[str, Any]) -> dict[str, Any]:
        lookups = {}
        for end, lookup, default in (("from", "gte", datetime.time.min), ("to", "lte", datetime.time.max)):
            day = values.get(f"{self.parameter}_{end}_0")
            time = values.get(f"{self.parameter}_{end}_1", default)
            if day and (moment := _moment(day, time)):
                lookups[f"{self.parameter}__{lookup}"] = moment
        return lookups

    def get_fields(self, changelist: Any = None) -> dict[str, forms.Field]:
        fields: dict[str, forms.Field] = {}
        for end, label in zip(("from", "to"), _DATES_FROM_TO, strict=True):
            widget = TimeInput({"aria-label": f"{label}, {_('Time')}"})
            fields[f"{self.parameter}_{end}_0"] = forms.DateField(
                label=label, required=False, widget=DateInput
            )
            fields[f"{self.parameter}_{end}_1"] = forms.TimeField(label="", required=False, widget=widget)
        return fields
