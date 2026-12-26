"""How the parts of a change form are arranged."""

import json
from collections.abc import Iterable
from typing import Any

from ..domain.conditions import parse_condition
from .inlines import inline_extras


def form_options(model_admin: Any) -> dict[str, Any]:
    """The options of the model admin that the styles and the script need, as attributes of the form."""
    options: dict[str, Any] = {
        "data-compressed": getattr(model_admin, "compressed_fields", False),
        "data-warn-unsaved": getattr(model_admin, "warn_unsaved_form", False),
    }
    if conditions := getattr(model_admin, "conditional_fields", None):
        parsed = {name: parse_condition(expression) for name, expression in conditions.items()}
        options["data-conditions"] = json.dumps(parsed)
    return options


def fieldset_groups(adminform: Iterable[Any]) -> list[dict[str, Any]]:
    """The fieldsets in their order. Those with the class `tab` stand together, where the first one is."""
    groups: list[dict[str, Any]] = []
    tabs: list[dict[str, Any]] = []
    for index, fieldset in enumerate(adminform):
        if "tab" not in fieldset.classes.split():
            groups.append({"fieldset": fieldset, "index": index})
            continue
        if not tabs:
            groups.append({"tabs": tabs})
        has_errors = any(line.errors() for line in fieldset)
        tabs.append({"fieldset": fieldset, "index": index, "has_errors": has_errors})
    _open_one(tabs)
    return groups


def form_tabs(form_has_errors: bool, formsets: Iterable[Any]) -> tuple[list[dict[str, Any]], list[Any]]:
    """The tabs of a form that has inlines with `tab = True`, and the inlines that stay in the form.

    The first tab is the form itself. Without such inlines there are no tabs.
    """
    inlines = [(formset, inline_extras(formset)) for formset in formsets]
    in_form = [formset for formset, extras in inlines if not extras.is_tab]
    if len(in_form) == len(inlines):
        return [], in_form
    has_errors = form_has_errors or any(extras.has_errors for _, extras in inlines if not extras.is_tab)
    tabs = [{"id": "form-tab", "formset": None, "extras": None, "has_errors": has_errors}]
    tabs += [
        {"id": extras.anchor, "formset": formset, "extras": extras, "has_errors": extras.has_errors}
        for formset, extras in inlines
        if extras.is_tab
    ]
    _open_one(tabs)
    return tabs, in_form


def _open_one(tabs: list[dict[str, Any]]) -> None:
    """Set `is_open`: true for the first tab with a mistake, or else for the first one."""
    opened = next((tab for tab in tabs if tab["has_errors"]), tabs[0]) if tabs else None
    for tab in tabs:
        tab["is_open"] = tab is opened
