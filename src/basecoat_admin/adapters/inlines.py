"""What the templates of inlines need besides Django's `InlineAdminFormSet`."""

from dataclasses import dataclass
from typing import Any

from django.core.paginator import Page
from django.utils.text import capfirst

from ..domain.labels import tone


@dataclass(frozen=True, slots=True)
class InlineExtras:
    title: str
    anchor: str
    """The id that an address needs to lead to this inline."""
    is_tab: bool = False
    is_foldable: bool = False
    show_title: bool = True
    count: int | str | None = None
    count_tone: str = ""
    ordering_field: str = ""
    """Empty when the rows cannot be moved."""
    direction: str = "asc"
    page: Page | None = None
    page_links: tuple[tuple[Any, str], ...] = ()
    """Page numbers and their addresses. A gap has no address."""
    previous_url: str = ""
    next_url: str = ""
    has_errors: bool = False


def inline_extras(inline: Any) -> InlineExtras:
    """The options are optional, because Django's own inlines do not have them."""
    options, formset = inline.opts, inline.formset
    is_tab = bool(getattr(options, "tab", False))
    anchor = f"form-tab-{formset.prefix}" if is_tab else f"{formset.prefix}-group"
    page = getattr(formset, "page", None)
    return InlineExtras(
        title=capfirst(options.verbose_name if type(formset).max_num == 1 else options.verbose_name_plural),
        anchor=anchor,
        is_tab=is_tab,
        is_foldable=bool(getattr(options, "collapsible", False)),
        show_title=bool(getattr(options, "show_title", True)),
        count=_count(options, formset, page),
        count_tone=tone(getattr(formset, "basecoat_count_variant", None)),
        **_ordering(inline),
        **(_pages(formset, page, anchor) if page else {}),
        has_errors=formset.is_bound and formset.total_error_count() > 0,
    )


def _count(options: Any, formset: Any, page: Page | None) -> int | str | None:
    if (
        not getattr(options, "show_count", False)
        or formset.instance is None
        or formset.instance._state.adding
    ):
        return None
    if (count := getattr(formset, "basecoat_count", None)) is not None:
        return count
    return page.paginator.count if page else len(formset.get_queryset())


def _ordering(inline: Any) -> dict[str, str]:
    field = getattr(inline.opts, "ordering_field", None)
    first = next(iter(inline.opts.ordering or ()), field)
    if (
        not field
        or first not in (field, f"-{field}")
        or not inline.has_change_permission
        or field not in inline.formset.form.base_fields
    ):
        return {}
    return {"ordering_field": field, "direction": "asc" if first == field else "desc"}


def _pages(formset: Any, page: Page, anchor: str) -> dict[str, Any]:
    def url(number: int) -> str:
        query = formset.request.GET.copy()
        query[formset.page_parameter] = number
        return f"?{query.urlencode()}#{anchor}"

    paginator = page.paginator
    if paginator.num_pages < 2:
        return {}
    return {
        "page": page,
        "page_links": tuple(
            (number, "" if number == paginator.ELLIPSIS else url(number))
            for number in paginator.get_elided_page_range(page.number)
        ),
        "previous_url": url(page.previous_page_number()) if page.has_previous() else "",
        "next_url": url(page.next_page_number()) if page.has_next() else "",
    }
