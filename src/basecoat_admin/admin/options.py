import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from django.contrib import admin
from django.contrib.admin.options import IS_POPUP_VAR
from django.contrib.admin.views.main import ChangeList
from django.db.models import Model
from django.http import HttpRequest, HttpResponse
from django.urls import URLPattern, URLResolver, path

from ..paginator import InfinitePaginator
from ..sections import BaseSection
from .actions import ActionsMixin
from .checks import BasecoatModelAdminChecks

_RANGE_END = re.compile(r"_(?:from|to)(?:_[01])?$")


class ModelAdmin(ActionsMixin, admin.ModelAdmin):
    """`admin.ModelAdmin` with more options. None of them is needed for the look."""

    checks_class = BasecoatModelAdminChecks

    custom_urls: Iterable[tuple[str, str, Any]] = ()

    # Lists
    list_filter_sheet = True
    list_fullwidth = False
    list_before_template: str | None = None
    list_after_template: str | None = None
    list_sections: Iterable[type[BaseSection]] = ()
    list_sections_classes = ""
    ordering_field: str | None = None
    hide_ordering_field = False
    show_add_link = True

    # Forms
    compressed_fields = False
    conditional_fields: Mapping[str, str] = {}
    readonly_preprocess_fields: Mapping[str, str | Callable[[Any], Any]] = {}
    warn_unsaved_form = False
    change_form_before_template: str | None = None
    change_form_after_template: str | None = None
    change_form_outer_before_template: str | None = None
    change_form_outer_after_template: str | None = None

    def __init__(self, model: type[Model], admin_site: admin.AdminSite) -> None:
        super().__init__(model, admin_site)
        if self.ordering_field:
            for option in ("list_display", "list_editable"):
                names = getattr(self, option)
                if self.ordering_field not in names:
                    setattr(self, option, [*names, self.ordering_field])
        if issubclass(self.paginator, InfinitePaginator):
            self.show_full_result_count = False

    def lookup_allowed(self, lookup: str, value: Any, request: HttpRequest) -> bool:
        """Also knows the parameters of filters for ranges, which are no lookups: `customer__joined_from`."""
        field = _RANGE_END.sub("", lookup)
        allowed = super().lookup_allowed
        return allowed(lookup, value, request) or (field != lookup and allowed(field, value, request))

    def get_changelist(self, request: HttpRequest, **kwargs: Any) -> type[ChangeList]:
        """The ordering field is always a column, also when `get_list_display` returns other ones."""
        changelist, field = super().get_changelist(request, **kwargs), self.ordering_field
        if not field:
            return changelist

        class OrderedChangeList(changelist):
            def __init__(
                self, request: HttpRequest, model: type[Model], list_display: Any, *args: Any, **kwargs: Any
            ) -> None:
                if field not in list_display:
                    list_display = [*list_display, field]
                super().__init__(request, model, list_display, *args, **kwargs)

        return OrderedChangeList

    def get_custom_urls(self) -> Iterable[tuple[str, str, Any]]:
        """`(route, name, view)` for every custom view."""
        return self.custom_urls or ()

    def get_urls(self) -> list[URLResolver | URLPattern]:
        custom = [
            path(route, self.admin_site.admin_view(view), {"model_admin": self}, name=name)
            for route, name, view in self.get_custom_urls()
        ]
        return [*custom, *self.get_action_urls(), *super().get_urls()]

    def changelist_view(
        self, request: HttpRequest, extra_context: dict[str, Any] | None = None
    ) -> HttpResponse:
        popup = IS_POPUP_VAR in request.GET
        context = {
            "actions_list": [] if popup else self.get_actions_list(request),
            "actions_list_hide_default": self.actions_list_hide_default,
            "actions_row": [] if popup else self.get_actions_row(request),
        }
        return super().changelist_view(request, {**context, **(extra_context or {})})

    def render_change_form(
        self,
        request: HttpRequest,
        context: dict[str, Any],
        add: bool = False,
        change: bool = False,
        form_url: str = "",
        obj: Model | None = None,
    ) -> HttpResponse:
        if change and obj is not None:
            # The buttons next to Save save the object.
            may_save = self.has_change_permission(request, obj)
            context = {
                "actions_detail": self.get_actions_detail(request, obj),
                "actions_detail_hide_default": self.actions_detail_hide_default,
                "actions_submit_line": [*self.get_actions_submit_line(request, obj).values()]
                if may_save
                else [],
                **context,
            }
        return super().render_change_form(request, context, add, change, form_url, obj)
