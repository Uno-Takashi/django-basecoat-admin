"""Content that opens below a row of a list."""

from typing import Any

from django.contrib.admin.utils import display_for_field, display_for_value, label_for_field, lookup_field
from django.contrib.auth import get_permission_codename
from django.db.models import ForeignObjectRel, Model
from django.forms.utils import pretty_name
from django.http import HttpRequest
from django.template.loader import render_to_string

from .compat import EMPTY_VALUE


class BaseSection:
    def __init__(self, request: HttpRequest, instance: Model) -> None:
        self.request = request
        self.instance = instance

    @classmethod
    def has_permission(cls, request: HttpRequest, model_admin: Any) -> bool:
        """Whether the user gets this section in the list of `model_admin`."""
        return True

    def render(self) -> str:
        raise NotImplementedError(f"{type(self).__name__} must implement render().")


def _may_view(request: HttpRequest, model: type[Model], site: Any) -> bool:
    if site.is_registered(model):
        return site.get_model_admin(model).has_view_or_change_permission(request)
    opts = model._meta
    return any(
        request.user.has_perm(f"{opts.app_label}.{get_permission_codename(action, opts)}")
        for action in ("view", "change")
    )


class TableSection(BaseSection):
    """A table of related objects, for users who may view them.

    Use `prefetch_related(related_name)` in the admin's queryset, or every row of the list costs a query.
    """

    related_name: str
    fields: tuple[str, ...] | list[str] = ()
    verbose_name: Any = None
    height: int | None = None

    @classmethod
    def has_permission(cls, request: HttpRequest, model_admin: Any) -> bool:
        for field in model_admin.opts.get_fields():
            name = field.get_accessor_name() if isinstance(field, ForeignObjectRel) else field.name
            if name == cls.related_name:
                return _may_view(request, field.related_model, model_admin.admin_site)
        return True

    def _method(self, name: str) -> Any:
        """The section's own method for a column. The options of a section may have the name of a field."""
        method = None if hasattr(TableSection, name) else getattr(self, name, None)
        return method if callable(method) else None

    def _header(self, name: str, model: type[Model]) -> Any:
        method = self._method(name)
        if method:
            return getattr(method, "short_description", pretty_name(name))
        return label_for_field(name, model)

    def _cell(self, name: str, instance: Model) -> Any:
        if method := self._method(name):
            return method(instance)
        field, _attr, value = lookup_field(name, instance)
        if field is None:
            return display_for_value(value, EMPTY_VALUE)
        return display_for_field(value, field, EMPTY_VALUE)

    def render(self) -> str:
        related = getattr(self.instance, self.related_name)
        table = {
            "headers": [self._header(name, related.model) for name in self.fields],
            "rows": [[self._cell(name, item) for name in self.fields] for item in related.all()],
        }
        return render_to_string(
            "basecoat_admin/components/table.html",
            {"table": table, "title": self.verbose_name, "height": self.height},
            request=self.request,
        )


class TemplateSection(BaseSection):
    template_name: str

    def get_context_data(self, request: HttpRequest, instance: Model) -> dict[str, Any]:
        return {}

    def render(self) -> str:
        context = {**self.get_context_data(self.request, self.instance), "instance": self.instance}
        return render_to_string(self.template_name, context, request=self.request)
