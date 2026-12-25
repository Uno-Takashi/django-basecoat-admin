from collections.abc import Iterable
from typing import Any

from django.contrib import admin
from django.contrib.admin.options import IS_POPUP_VAR
from django.db.models import Model
from django.http import HttpRequest, HttpResponse
from django.urls import URLPattern, URLResolver, path

from .actions import ActionsMixin
from .checks import BasecoatModelAdminChecks


class ModelAdmin(ActionsMixin, admin.ModelAdmin):
    """`admin.ModelAdmin` with the options of django-unfold. None of them is needed for the look."""

    checks_class = BasecoatModelAdminChecks

    custom_urls: Iterable[tuple[str, str, Any]] = ()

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
            context = {
                "actions_detail": self.get_actions_detail(request, obj),
                "actions_detail_hide_default": self.actions_detail_hide_default,
                "actions_submit_line": list(self.get_actions_submit_line(request, obj).values()),
                **context,
            }
        return super().render_change_form(request, context, add, change, form_url, obj)
