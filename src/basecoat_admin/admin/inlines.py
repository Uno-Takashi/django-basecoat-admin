from collections.abc import Callable, Mapping
from functools import cached_property
from typing import Any

from django.contrib import admin
from django.contrib.admin.utils import flatten_fieldsets
from django.contrib.contenttypes.admin import GenericStackedInline as DjangoGenericStackedInline
from django.contrib.contenttypes.admin import GenericTabularInline as DjangoGenericTabularInline
from django.contrib.contenttypes.models import ContentType
from django.core import checks
from django.core.exceptions import FieldDoesNotExist, ValidationError
from django.core.paginator import Page, Paginator
from django.core.validators import MinValueValidator
from django.db.models import Model, QuerySet
from django.db.models.expressions import DatabaseDefault
from django.forms.formsets import DEFAULT_MAX_NUM
from django.http import HttpRequest


class PaginatedFormSetMixin:
    """Shows one page of the related objects. `extend_formset` fills the attributes in."""

    request: HttpRequest
    per_page: int

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if self.min_num or self.max_num != DEFAULT_MAX_NUM:
            elsewhere = self._count_elsewhere()
            self.min_num = max(self.min_num - elsewhere, 0)
            if self.max_num != DEFAULT_MAX_NUM:
                self.max_num = max(self.max_num - elsewhere, 0)

    def _count_elsewhere(self) -> int:
        """The rows on the other pages. They count for `min_num` and `max_num`, but not for a copy."""
        if self.save_as_new:
            return 0
        here = self._count_posted() if self.is_bound else len(self.page)
        return max(self.page.paginator.count - here, 0)

    def _count_posted(self) -> int:
        """Django limits only the total. A larger number of saved rows is not from our form."""
        return min(self.initial_form_count(), self.total_form_count())

    @property
    def page_parameter(self) -> str:
        return f"{self.prefix}-page"

    @cached_property
    def page(self) -> Page:
        number = self.request.GET.get(self.page_parameter)
        return Paginator(self._ordered_queryset(), self.per_page).get_page(number)

    def _ordered_queryset(self) -> QuerySet:
        """With the key at last, so that equal rows do not change between the pages."""
        queryset = super().get_queryset()
        if queryset.query.is_sliced or queryset.query.extra_order_by:
            return queryset
        return queryset.order_by(*(queryset.query.order_by or queryset.model._meta.ordering), "pk")

    def get_queryset(self) -> QuerySet:
        if not hasattr(self, "_page_queryset"):
            queryset = self._ordered_queryset()
            if self.is_bound:
                # Exactly the rows of the submitted page, even if others came or went since.
                keys = self._posted_keys()
                if queryset.query.combinator:  # Django cannot filter it.
                    self._page_queryset = [obj for obj in queryset if obj.pk in keys]
                else:
                    queryset = queryset.all()
                    queryset.query.clear_limits()
                    self._page_queryset = queryset.filter(pk__in=keys)
            else:
                start = (self.page.number - 1) * self.per_page
                self._page_queryset = queryset[start : start + self.per_page]
        return self._page_queryset

    def _posted_keys(self) -> list[Any]:
        field = self.model._meta.pk
        to_python = self._get_to_python(field)
        keys = []
        for number in range(self._count_posted()):
            try:
                keys.append(to_python(self.data.get(f"{self.add_prefix(number)}-{field.name}")))
            except ValidationError:  # Not from our form. Django reports it.
                continue
        return [key for key in keys if key is not None and not self._is_too_large(key)]

    @staticmethod
    def _is_too_large(key: Any) -> bool:
        """SQLite has no such numbers."""
        return isinstance(key, int) and not -(2**63) <= key < 2**63


class OrderedFormSetMixin:
    """New objects go to the end, unless the user gave them another position."""

    ordering_field: str
    _last_position: Any = None

    def save_new(self, form: Any, commit: bool = True) -> Model:
        if self.ordering_field not in form.changed_data and not self.save_as_new:
            self._last_position = self._next_position(form.instance)
            setattr(form.instance, self.ordering_field, self._last_position)
        return super().save_new(form, commit)

    def _next_position(self, obj: Model) -> Any:
        if self._last_position is not None:
            return self._after(self._last_position)
        name = self.ordering_field
        positions = [getattr(form.instance, name) for form in self.initial_forms]
        # The objects on other pages too
        positions += self._siblings().values_list(name, flat=True)
        known = [position for position in positions if position is not None]
        return self._after(max(known)) if known else self._first(obj)

    def _first(self, obj: Model) -> Any:
        """The default of the field, or the smallest number from 0 that it takes."""
        field = self.model._meta.get_field(self.ordering_field)
        value = getattr(obj, field.name)
        if value is None:
            value = field.get_default()
        if isinstance(value, DatabaseDefault):
            value = getattr(value.expression, "value", None)
        if value is None:
            least = [check.limit_value for check in field.validators if isinstance(check, MinValueValidator)]
            value = max([0, *(limit() if callable(limit) else limit for limit in least)])
        return field.to_python(value)

    def _after(self, position: Any) -> Any:
        field = self.model._meta.get_field(self.ordering_field)
        try:
            following = field.to_python(position + 1)
            field.run_validators(following)
        except ValidationError:  # The field has no larger number.
            return position
        return following

    def _siblings(self) -> QuerySet:
        """All objects of the parent. The formset's own queryset is empty for users who may only add."""
        if hasattr(self, "inline"):  # Without a foreign key
            return self.inline.get_form_queryset(self.instance)
        if hasattr(self, "fk"):
            parent = {self.fk.name: self.instance}
        else:
            content_type = ContentType.objects.get_for_model(
                self.instance, for_concrete_model=self.for_concrete_model
            )
            parent = {self.ct_field.name: content_type, self.ct_fk_field.name: self.instance.pk}
        return self.model._default_manager.using(self.queryset.db).filter(**parent)


class InlineMixin:
    """The options that all inlines share."""

    collapsible = False
    """Objects of a stacked inline are folded up. (The class `collapse` folds the inline as a whole.)"""
    hide_ordering_field = False
    ordering_field: str | None = None
    per_page: int | None = None
    readonly_preprocess_fields: Mapping[str, str | Callable[[Any], Any]] = {}
    show_count = False
    """A badge with the number of objects, or with the result of `get_count(request, obj)`."""
    show_title = True
    tab = False

    def check(self, **kwargs: Any) -> list[checks.CheckMessage]:
        return [*super().check(**kwargs), *self._check_ordering_field()]

    def _check_ordering_field(self) -> list[checks.CheckMessage]:
        try:
            if self.ordering_field:
                self.opts.get_field(self.ordering_field)
        except FieldDoesNotExist:
            message = f"'ordering_field' refers to {self.ordering_field!r}, no field of {self.opts.label}."
            return [checks.Error(message, obj=type(self), id="basecoat_admin.E014")]
        return []

    def get_ordering(self, request: HttpRequest) -> Any:
        ordering = super().get_ordering(request)
        return ordering or ((self.ordering_field, "pk") if self.ordering_field else ())

    def get_fieldsets(self, request: HttpRequest, obj: Model | None = None) -> Any:
        fieldsets = super().get_fieldsets(request, obj)
        name = self.ordering_field
        if not name or not fieldsets or name in flatten_fieldsets(fieldsets):
            return fieldsets
        *others, (title, options) = fieldsets
        return [*others, (title, {**options, "fields": [*options["fields"], name]})]

    def formfield_for_dbfield(self, db_field: Any, request: HttpRequest, **kwargs: Any) -> Any:
        field = super().formfield_for_dbfield(db_field, request, **kwargs)
        if field and self.hide_ordering_field and db_field.name == self.ordering_field:
            field.widget = field.hidden_widget()
        return field

    def get_formset(self, request: HttpRequest, obj: Model | None = None, **kwargs: Any) -> Any:
        return self.extend_formset(super().get_formset(request, obj, **kwargs), request, obj)

    def extend_formset(self, formset: Any, request: HttpRequest, obj: Model | None) -> Any:
        """Add ordering, pagination and the counter to a formset class."""
        bases: list[Any] = []
        extra: dict[str, Any] = {}
        if self.ordering_field:
            bases.append(OrderedFormSetMixin)
            extra["ordering_field"] = self.ordering_field
        if self.per_page and obj is not None:
            bases.append(PaginatedFormSetMixin)
            extra |= {"request": request, "per_page": self.per_page}
        if self.show_count and obj is not None:
            if hasattr(self, "get_count"):
                extra["basecoat_count"] = self.get_count(request, obj)
            if hasattr(self, "get_count_variant"):
                extra["basecoat_count_variant"] = self.get_count_variant(request, obj)
        return type(formset.__name__, (*bases, formset), extra) if extra else formset


class TabularInline(InlineMixin, admin.TabularInline):
    pass


class StackedInline(InlineMixin, admin.StackedInline):
    pass


class GenericTabularInline(InlineMixin, DjangoGenericTabularInline):
    pass


class GenericStackedInline(InlineMixin, DjangoGenericStackedInline):
    pass
