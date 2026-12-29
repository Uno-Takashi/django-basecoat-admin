"""System checks for the options of `ModelAdmin`."""

from collections.abc import Iterator
from typing import Any

from django.contrib.admin.checks import ModelAdminChecks
from django.core import checks

from ..adapters.icons import exists
from ..checks import unknown_icon
from ..domain.actions import action_names
from ..domain.conditions import condition_fields, parse_condition
from ..domain.errors import ConditionError

_ACTION_OPTIONS = ("actions_list", "actions_row", "actions_detail", "actions_submit_line")
# Names that would replace an address of Django's admin.
_TAKEN = {"add", "autocomplete", "change", "changelist", "delete", "history"}
# Django's pages where these actions have theirs. Buttons next to Save have no address.
_PAGES = {
    "actions_list": {"add"},
    "actions_row": {"change", "delete", "history"},
    "actions_detail": {"change", "delete", "history"},
}


class BasecoatModelAdminChecks(ModelAdminChecks):
    def check(self, admin_obj: Any, **kwargs: Any) -> list[checks.CheckMessage]:
        return [
            *super().check(admin_obj, **kwargs),
            *self._check_action_options(admin_obj),
            *self._check_conditional_fields(admin_obj),
        ]

    def _check_conditional_fields(self, admin_obj: Any) -> Iterator[checks.CheckMessage]:
        meta = admin_obj.opts
        known = {field.name for field in (*meta.fields, *meta.many_to_many, *meta.private_fields)}
        known |= {*getattr(admin_obj.form, "base_fields", ()), *admin_obj.readonly_fields}
        for name, expression in admin_obj.conditional_fields.items():
            try:
                used = {name, *condition_fields(parse_condition(expression))}
            except ConditionError as error:
                yield checks.Error(
                    f"'conditional_fields[{name!r}]': {error}",
                    hint="Compare fields with values, and combine that with &&, || and !.",
                    obj=type(admin_obj),
                    id="basecoat_admin.E013",
                )
                continue
            # A warning, because `get_form` may add fields that nobody knows here.
            for unknown in sorted(used - known):
                yield checks.Warning(
                    f"'conditional_fields[{name!r}]' refers to {unknown!r}, which is no field of the form.",
                    obj=type(admin_obj),
                    id="basecoat_admin.W003",
                )

    def _check_action_options(self, admin_obj: Any) -> Iterator[checks.CheckMessage]:
        for option in _ACTION_OPTIONS:
            for name in action_names(getattr(admin_obj, option)):
                yield from self._check_action(admin_obj, option, name)
            yield from self._check_icons(admin_obj, option)
        yield from self._check_addresses(admin_obj, "actions_list")
        yield from self._check_addresses(admin_obj, "actions_row", "actions_detail")

    def _check_addresses(self, admin_obj: Any, *options: str) -> Iterator[checks.CheckMessage]:
        """Only the first of two actions with the same address could run."""
        names = [name for option in options for name in action_names(getattr(admin_obj, option))]
        used: dict[str, str] = {}
        for name in names:
            address = getattr(getattr(admin_obj, name, None), "url_path", name).strip("/")
            if (first := used.setdefault(address, name)) != name:
                yield checks.Error(
                    f"The actions {first!r} and {name!r} have the same address {address!r}.",
                    obj=type(admin_obj),
                    id="basecoat_admin.E015",
                )

    def _check_icons(self, admin_obj: Any, option: str) -> Iterator[checks.CheckMessage]:
        declared = getattr(admin_obj, option) or ()
        icons = {entry.get("icon") for entry in declared if not isinstance(entry, str)}
        icons |= {getattr(getattr(admin_obj, name, None), "icon", None) for name in action_names(declared)}
        for icon in sorted(filter(None, icons)):
            if not exists(icon):
                yield unknown_icon(icon, repr(option), type(admin_obj))

    def _check_action(self, admin_obj: Any, option: str, name: str) -> Iterator[checks.CheckMessage]:
        method = getattr(admin_obj, name, None)
        if not callable(method):
            yield checks.Error(
                f"{option!r} refers to {name!r}, which is not a method of {type(admin_obj).__name__}.",
                obj=type(admin_obj),
                id="basecoat_admin.E010",
            )
            return
        address = getattr(method, "url_path", "").strip("/")
        if name in _TAKEN or address in _PAGES.get(option, ()):
            yield checks.Error(
                f"The action {name!r} in {option!r} has the name or the address of a page of Django's admin.",
                obj=type(admin_obj),
                id="basecoat_admin.E011",
            )
        for permission in getattr(method, "allowed_permissions", ()):
            if "." not in permission and not hasattr(admin_obj, f"has_{permission}_permission"):
                yield checks.Error(
                    f"The action {name!r} needs the method 'has_{permission}_permission'.",
                    obj=type(admin_obj),
                    id="basecoat_admin.E012",
                )
