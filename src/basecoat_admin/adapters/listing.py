"""What the rows of a list need besides Django's `ChangeList`."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from django.contrib.admin.views.main import ChangeList
from django.http import HttpRequest

from ..domain.actions import ActionSpec


@dataclass(frozen=True, slots=True)
class ListExtras:
    """Attached to the `ChangeList`, because the template of the rows gets little more than that."""

    request: HttpRequest | None = None
    row_actions: Sequence[ActionSpec] = ()
    sections: Sequence[type] = ()
    ordering_field: str | None = None
    direction: str = ""
    """`asc` or `desc` when the list is sorted by the ordering field and may be edited, otherwise empty."""
    hidden_column: re.Pattern[str] | None = None
    has_filter_form: bool = False
    other_parameters: Sequence[tuple[str, str]] = ()
    """What the form of the filters keeps from the address."""

    @property
    def draggable(self) -> bool:
        return bool(self.direction)

    @property
    def has_tools(self) -> bool:
        return bool(self.direction or self.sections)

    def hides(self, html: Any) -> bool:
        """Whether this header or cell, as Django wrote it, belongs to the hidden ordering field."""
        return bool(self.hidden_column and self.hidden_column.match(str(html)))


def query_pairs(cl: ChangeList, without: Iterable[str] = ()) -> list[tuple[str, str]]:
    """The parameters of the address, with every value of each. Django's `cl.params` has only the last one."""
    without = set(without)
    return [
        (name, value) for name, values in cl.filter_params.items() if name not in without for value in values
    ]


def list_extras(cl: ChangeList, request: HttpRequest | None, row_actions: Iterable[ActionSpec]) -> ListExtras:
    model_admin = cl.model_admin
    form_filters = [spec for spec in cl.filter_specs if getattr(spec, "has_form", False)]
    return ListExtras(
        request=request,
        row_actions=tuple(row_actions),
        sections=() if cl.is_popup or request is None else tuple(_sections(model_admin, request)),
        ordering_field=getattr(model_admin, "ordering_field", None),
        direction=_direction(cl, request),
        hidden_column=_hidden_column(model_admin),
        has_filter_form=bool(form_filters),
        other_parameters=query_pairs(
            cl, (name for spec in form_filters for name in spec.expected_parameters())
        ),
    )


def _sections(model_admin: Any, request: HttpRequest) -> Iterable[type]:
    for section in getattr(model_admin, "list_sections", None) or ():
        allowed = getattr(section, "has_permission", None)
        if allowed is None or allowed(request, model_admin):
            yield section


def _direction(cl: ChangeList, request: HttpRequest | None) -> str:
    field = getattr(cl.model_admin, "ordering_field", None)
    if not field or not cl.formset or request is None:
        return ""
    first = next(iter(cl.get_ordering(request, cl.queryset)), "")
    if not isinstance(first, str) or first.lstrip("-") != field:
        return ""
    return "desc" if first.startswith("-") else "asc"


def _hidden_column(model_admin: Any) -> re.Pattern[str] | None:
    field = getattr(model_admin, "ordering_field", None)
    if not field or not getattr(model_admin, "hide_ordering_field", False):
        return None
    return re.compile(rf'(?:<t[dh])? class="[^"]*\b(?:column|field)-{re.escape(field)}(?=[ "])')
