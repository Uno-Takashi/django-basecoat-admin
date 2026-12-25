"""Lucide icons as inline SVG."""

import json
from functools import cache
from pathlib import Path

from django.utils.html import format_html
from django.utils.safestring import SafeString, mark_safe

from ..domain.icons import lucide_name

_DATA = Path(__file__).resolve().parent.parent / "data" / "lucide.json"
FALLBACK = "circle"


@cache
def _icons() -> dict[str, str]:
    return json.loads(_DATA.read_text(encoding="utf-8"))


def exists(name: str) -> bool:
    return lucide_name(name) in _icons()


@cache
def _svg(name: str, css_class: str) -> SafeString:
    body = _icons().get(name) or _icons()[FALLBACK]
    return format_html(
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" '
        'aria-hidden="true"{}>{}</svg>',
        format_html(' class="{}"', css_class) if css_class else "",
        mark_safe(body),  # noqa: S308 (packaged data)
    )


def render_icon(name: object, css_class: str = "") -> SafeString:
    """The icon, or a neutral circle if the name is unknown. Without a name there is no icon."""
    return _svg(lucide_name(str(name)), css_class) if name else mark_safe("")
