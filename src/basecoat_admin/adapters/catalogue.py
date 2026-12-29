"""The `ModelCatalogue` port on top of an admin site."""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any

from django.contrib.admin import AdminSite
from django.contrib.admin.utils import quote
from django.http import HttpRequest
from django.urls import NoReverseMatch, reverse
from django.utils.text import capfirst

from ..domain.search import SearchResult


@dataclass(frozen=True, slots=True)
class SiteCatalogue:
    site: AdminSite
    request: HttpRequest

    def app_list(self) -> Iterable[Mapping[str, Any]]:
        return self.site.get_app_list(self.request)

    def search_records(self, term: str, only: Iterable[str] | None, limit: int) -> Iterator[SearchResult]:
        """At most `limit` records per model, only from models with search fields that the user may view."""
        for app in self.app_list():
            for entry in app["models"]:
                model = entry.get("model")  # The entries of a project may have none.
                if model and (only is None or model._meta.label_lower in only):
                    yield from self._records(model, term, limit)

    def _records(self, model: Any, term: str, limit: int) -> Iterator[SearchResult]:
        model_admin = self.site._registry.get(model)
        if (
            model_admin is None
            or not model_admin.has_view_or_change_permission(self.request)
            or not model_admin.get_search_fields(self.request)
        ):
            return
        queryset, may_repeat = model_admin.get_search_results(
            self.request, model_admin.get_queryset(self.request), term
        )
        if may_repeat:
            queryset = queryset.distinct()
        meta = model._meta
        for record in queryset[:limit]:
            try:
                link = reverse(
                    f"admin:{meta.app_label}_{meta.model_name}_change",
                    args=(quote(record.pk),),
                    current_app=self.site.name,
                )
            except NoReverseMatch:
                return
            yield SearchResult(str(record), str(capfirst(meta.verbose_name)), link, "file-text")
