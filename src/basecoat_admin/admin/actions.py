"""Actions above a list, on rows, on the change form and next to Save."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import replace
from functools import update_wrapper
from typing import Any

from django.contrib.admin.utils import quote, unquote
from django.core.exceptions import PermissionDenied
from django.db.models import Model
from django.http import (
    Http404,
    HttpRequest,
    HttpResponse,
    HttpResponseBase,
    HttpResponseNotAllowed,
    HttpResponseRedirect,
)
from django.template.response import TemplateResponse
from django.urls import URLPattern, path, reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.text import capfirst

from ..domain.actions import ActionMenu, ActionSpec, ActionVariant, Declared, action_names, arrange
from ..forms import BaseDialogForm

DIALOG_HEADER = "X-Basecoat-Dialog"
_SAVE_BUTTONS = {"_save", "_continue", "_addanother", "_saveasnew"}


class ActionsMixin:
    actions_list: Iterable[Declared] = ()
    actions_list_hide_default = False
    actions_row: Iterable[Declared] = ()
    actions_detail: Iterable[Declared] = ()
    actions_detail_hide_default = False
    actions_submit_line: Iterable[Declared] = ()

    # Description and permission

    def _action_method(self, name: str) -> Callable:
        method = getattr(self, name, None)
        if not callable(method):
            raise TypeError(f"{type(self).__name__} has no action method {name!r}.")
        return method

    def _action_url_name(self, name: str) -> str:
        return f"{self.opts.app_label}_{self.opts.model_name}_{name}"

    def _action_spec(self, name: str) -> ActionSpec:
        method = self._action_method(name)
        options: Mapping[str, Any] = getattr(method, "extra_options", {})
        return ActionSpec(
            name=self._action_url_name(name),
            title=getattr(method, "short_description", None) or capfirst(name.replace("_", " ")),
            icon=getattr(method, "icon", None),
            variant=getattr(method, "variant", ActionVariant.DEFAULT),
            has_dialog=getattr(method, "dialog", None) is not None,
            post=getattr(method, "post", False),
            attrs=getattr(method, "attrs", {}),
            in_menu=options.get("display_in_dropdown", True),
        )

    def _action_allowed(self, request: HttpRequest, name: str, obj: Model | None = None) -> bool:
        """Every permission has to hold. `has_<name>_permission` gets the object where there is one.

        Only `has_add_permission` never does, because Django calls it without.
        """
        for permission in getattr(self._action_method(name), "allowed_permissions", ()):
            if "." in permission:
                if not request.user.has_perm(permission):
                    return False
                continue
            check = getattr(self, f"has_{permission}_permission")
            if not (check(request) if obj is None or permission == "add" else check(request, obj)):
                return False
        return True

    def _permitted(
        self, request: HttpRequest, declared: Iterable[Declared], obj: Model | None = None
    ) -> dict[str, ActionSpec]:
        return {
            name: self._action_spec(name)
            for name in action_names(declared)
            if self._action_allowed(request, name, obj)
        }

    def _reverse_action(self, spec: ActionSpec, *args: Any) -> str:
        return reverse(f"admin:{spec.name}", args=args, current_app=self.admin_site.name)

    def _arranged(
        self, request: HttpRequest, declared: Iterable[Declared], obj: Model | None = None
    ) -> list[ActionSpec | ActionMenu]:
        args = () if obj is None else (quote(obj.pk),)
        permitted = {
            name: replace(spec, path=self._reverse_action(spec, *args))
            for name, spec in self._permitted(request, declared, obj).items()
        }
        return list(arrange(declared, permitted))

    # Hooks

    def get_actions_list(self, request: HttpRequest) -> list[ActionSpec | ActionMenu]:
        return self._arranged(request, self.actions_list)

    def get_actions_detail(self, request: HttpRequest, obj: Model) -> list[ActionSpec | ActionMenu]:
        return self._arranged(request, self.actions_detail, obj)

    def get_actions_row(self, request: HttpRequest) -> list[ActionSpec]:
        """Permissions are checked without an object here, so that a list costs no query per row."""
        return list(self._permitted(request, self.actions_row).values())

    def get_actions_submit_line(self, request: HttpRequest, obj: Model) -> dict[str, ActionSpec]:
        return self._permitted(request, self.actions_submit_line, obj)

    def row_action_links(self, actions: Iterable[ActionSpec], obj: Model) -> list[ActionSpec]:
        """The actions with their addresses for one object."""
        return [replace(spec, path=self._reverse_action(spec, quote(obj.pk))) for spec in actions]

    # Addresses and running

    def get_action_urls(self) -> list[URLPattern]:
        on_object = dict.fromkeys([*action_names(self.actions_row), *action_names(self.actions_detail)])
        return [
            *(self._action_path(name, on_object=False) for name in action_names(self.actions_list)),
            *(self._action_path(name, on_object=True) for name in on_object),
        ]

    def _action_path(self, name: str, *, on_object: bool) -> URLPattern:
        method = self._action_method(name)
        route = getattr(method, "url_path", name).strip("/") + "/"

        def view(request: HttpRequest, object_id: str | None = None) -> HttpResponseBase:
            return self._run_action(request, name, object_id)

        update_wrapper(view, method)
        return path(
            f"<path:object_id>/{route}" if on_object else route,
            self.admin_site.admin_view(view),
            name=self._action_url_name(name),
        )

    def _run_action(self, request: HttpRequest, name: str, object_id: str | None) -> HttpResponseBase:
        request.current_app = self.admin_site.name
        obj = self._action_object(request, object_id)
        if not self._action_allowed(request, name, obj):
            raise PermissionDenied
        method = self._action_method(name)
        kwargs = {} if object_id is None else {"object_id": unquote(object_id)}
        if (dialog := getattr(method, "dialog", None)) is not None:
            return self._run_dialog(request, name, dialog, obj, kwargs)
        if getattr(method, "post", False) and request.method != "POST":
            return HttpResponseNotAllowed(["POST"])
        return self._answer(request, name, obj, method(request, **kwargs))

    def _action_object(self, request: HttpRequest, object_id: str | None) -> Model | None:
        """The object of the address. Whoever may not open the pages of the model may not run its actions."""
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied
        if object_id is None:
            return None
        obj = self.get_object(request, unquote(object_id))
        if obj is None:
            raise Http404(f"No {self.opts.verbose_name} with this id.")
        if not self.has_view_or_change_permission(request, obj):
            raise PermissionDenied
        return obj

    def _answer(
        self, request: HttpRequest, name: str, obj: Model | None, response: HttpResponseBase | None
    ) -> HttpResponseBase:
        """An action that returns nothing leads back to the page that it was started from."""
        return HttpResponseRedirect(self._way_back(request, name, obj)) if response is None else response

    def _way_back(self, request: HttpRequest, name: str, obj: Model | None) -> str:
        back = request.headers.get("Referer", "")
        safe = url_has_allowed_host_and_scheme(back, {request.get_host()}, require_https=request.is_secure())
        if safe and back != request.build_absolute_uri():
            return back
        info = f"admin:{self.opts.app_label}_{self.opts.model_name}"
        if obj is not None and name in action_names(self.actions_detail):
            return reverse(f"{info}_change", args=(quote(obj.pk),), current_app=self.admin_site.name)
        return reverse(f"{info}_changelist", current_app=self.admin_site.name)

    def _run_dialog(
        self,
        request: HttpRequest,
        name: str,
        dialog: Mapping[str, Any],
        obj: Model | None,
        kwargs: dict[str, Any],
    ) -> HttpResponseBase:
        """Show the form, or run the action once it is valid.

        The page script asks for the form, then has it checked, and only then submits it like any other form.
        The same address therefore also works as an ordinary page without the script.
        """
        form_class = dialog.get("form_class") or BaseDialogForm
        submitted = {"data": request.POST, "files": request.FILES} if request.method == "POST" else {}
        form = form_class(**submitted, request=request, **kwargs)
        if not form.is_valid():
            return self._show_dialog(request, name, dialog, obj, form)
        if request.headers.get(DIALOG_HEADER) == "validate":
            return HttpResponse(status=204)
        return self._answer(request, name, obj, self._action_method(name)(request, form, **kwargs))

    def _show_dialog(
        self, request: HttpRequest, name: str, dialog: Mapping[str, Any], obj: Model | None, form: Any
    ) -> TemplateResponse:
        """The form alone for the page script, otherwise a whole page."""
        # Scripts of widgets start when a page is loaded, so a form that needs some is shown as a page.
        in_page = DIALOG_HEADER not in request.headers or bool(str(form.media["js"]))
        context = {
            **(self.admin_site.each_context(request) if in_page else {}),
            "title": dialog.get("title") or self._action_spec(name).title,
            "dialog": dialog,
            "form": form,
            "opts": self.opts,
            "original": obj,
            "action_path": request.get_full_path(),
        }
        template = "dialog_page.html" if in_page else "helpers/dialog.html"
        response = TemplateResponse(request, f"basecoat_admin/{template}", context)
        if not in_page:
            response.headers[DIALOG_HEADER] = "invalid" if form.is_bound else "form"
        return response

    def changeform_view(
        self,
        request: HttpRequest,
        object_id: str | None = None,
        form_url: str = "",
        extra_context: dict[str, Any] | None = None,
    ) -> HttpResponseBase:
        """The buttons next to Save count as "Save".

        From Django 6.1, a form that was sent with none of its own buttons runs the action chosen above it.
        """
        own = {self._action_url_name(name) for name in action_names(self.actions_submit_line)}
        if request.method == "POST" and own & request.POST.keys() and not _SAVE_BUTTONS & request.POST.keys():
            request.POST = request.POST.copy()
            request.POST["_save"] = "1"
        return super().changeform_view(request, object_id, form_url, extra_context)

    def save_related(self, request: HttpRequest, form: Any, formsets: Any, change: bool) -> None:
        """Actions next to Save run last, when the object and everything that belongs to it is saved."""
        super().save_related(request, form, formsets, change)
        if not change:
            return
        # What `get_queryset` has prefetched is from before the inlines were saved.
        form.instance._prefetched_objects_cache = {}
        for name, spec in self.get_actions_submit_line(request, form.instance).items():
            if spec.name in request.POST:
                self._action_method(name)(request, form.instance)
