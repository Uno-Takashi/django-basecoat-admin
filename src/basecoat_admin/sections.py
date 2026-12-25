"""Content that opens below a row of a list."""

from typing import Any

from django.contrib.admin.utils import display_for_field, display_for_value, label_for_field, lookup_field
from django.db.models import Model
from django.http import HttpRequest
from django.template.loader import render_to_string

from .compat import EMPTY_VALUE


class BaseSection:
    def __init__(self, request: HttpRequest, instance: Model) -> None:
        self.request = request
        self.instance = instance

    def render(self) -> str:
        raise NotImplementedError(f"{type(self).__name__} must implement render().")


class TableSection(BaseSection):
    """A table of related objects.

    Use `prefetch_related(related_name)` in the admin's queryset, or every row of the list costs a query.
    """

    related_name: str
    fields: tuple[str, ...] | list[str] = ()
    verbose_name: Any = None
    height: int | None = None

    def _method(self, name: str) -> Any:
        """The section's own method for a column. The options of a section may have the name of a field."""
        method = None if hasattr(TableSection, name) else getattr(self, name, None)
        return method if callable(method) else None

    def _header(self, name: str, model: type[Model]) -> Any:
        method = self._method(name)
        return getattr(method, "short_description", name) if method else label_for_field(name, model)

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
