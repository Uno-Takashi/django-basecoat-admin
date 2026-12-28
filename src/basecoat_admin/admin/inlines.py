from collections.abc import Callable, Mapping
from functools import cached_property
from typing import Any

from django.contrib import admin
from django.contrib.admin.utils import flatten_fieldsets
from django.contrib.contenttypes.admin import GenericStackedInline as DjangoGenericStackedInline
from django.contrib.contenttypes.admin import GenericTabularInline as DjangoGenericTabularInline
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.core.paginator import Page, Paginator
from django.db.models import Max, Model, QuerySet
from django.http import HttpRequest


class PaginatedFormSetMixin:
    """Shows one page of the related objects. `extend_formset` fills the attributes in."""

    request: HttpRequest
    per_page: int

    @property
    def page_parameter(self) -> str:
        return f"{self.prefix}-page"

    @cached_property
    def page(self) -> Page:
        number = self.request.GET.get(self.page_parameter)
        return Paginator(super().get_queryset(), self.per_page).get_page(number)

    def get_queryset(self) -> QuerySet:
        if not hasattr(self, "_page_queryset"):
            queryset = super().get_queryset()
            if self.is_bound:
                # Exactly the rows of the submitted page, even if others came or went since.
                self._page_queryset = queryset.filter(pk__in=self._posted_keys())
            else:
                start = (self.page.number - 1) * self.per_page
                self._page_queryset = queryset[start : start + self.per_page]
        return self._page_queryset

    def _posted_keys(self) -> list[Any]:
        key = self.model._meta.pk
        to_python = self._get_to_python(key)
        keys = []
        for number in range(self.initial_form_count()):
            try:
                keys.append(to_python(self.data.get(f"{self.add_prefix(number)}-{key.name}")))
            except ValidationError:  # Not from our form. Django reports it.
                continue
        return [key for key in keys if key is not None]


class OrderedFormSetMixin:
    """New objects go to the end, unless the user gave them another position."""

    ordering_field: str
    _last_position: Any = None

    def save_new(self, form: Any, commit: bool = True) -> Model:
        if self.ordering_field not in form.changed_data and not self.save_as_new:
            self._last_position = self._next_position()
            setattr(form.instance, self.ordering_field, self._last_position)
        return super().save_new(form, commit)

    def _next_position(self) -> Any:
        if self._last_position is not None:
            return self._last_position + 1
        name = self.ordering_field
        positions = [getattr(form.instance, name) for form in self.initial_forms]
        # The objects on other pages too
        positions.append(self._siblings().order_by().aggregate(last=Max(name))["last"])
        return max((position for position in positions if position is not None), default=-1) + 1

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
