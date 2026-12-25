"""Differences between Django versions. Everything here detects features; nothing compares version numbers."""

import re
from typing import Any

from django.contrib.admin.utils import display_for_value
from django.forms import Media
from django.utils.html import conditional_escape, escape, format_html, format_html_join
from django.utils.safestring import SafeString, mark_safe
from django.utils.translation import gettext, ngettext

try:  # Django 6.0+
    from django.utils.csp import CONTEXT_KEY as CSP_NONCE_KEY
except ImportError:
    CSP_NONCE_KEY = "csp_nonce"

EMPTY_VALUE = "-"
"""What the admin shows for "nothing". Django has no public name for it in all versions."""

_ASSET_TAG = re.compile(r"<(script|link|style)(?=[\s>])")


def csp_nonce(context: Any) -> Any:
    """The nonce of the request.

    Django 6.0+ puts it in the context through its context processor; `django-csp` sets `request.csp_nonce`.
    """
    nonce = context.get(CSP_NONCE_KEY)
    if nonce is None:
        nonce = getattr(context.get("request"), "csp_nonce", None)
    return nonce


def nonce_attr(context: Any) -> str:
    nonce = csp_nonce(context)
    return "" if nonce is None else format_html('nonce="{}"', nonce)


def render_media(context: Any, media: Media | str) -> SafeString:
    """The tags of a form's media with the nonce. `Media.render()` only takes attributes from Django 6.1."""
    html = str(media)
    nonce = csp_nonce(context)
    if nonce is None or not html:
        return mark_safe(html)  # noqa: S308 (Media escapes its own output)
    return mark_safe(_ASSET_TAG.sub(rf'<\1 nonce="{escape(nonce)}"', html))  # noqa: S308


def django_text(*messages: str) -> str:
    """Translation of a text of Django that is worded differently in its versions, newest wording first."""
    return next((text for message in messages if (text := gettext(message)) != message), messages[0])


def object_display(value: Any) -> str:
    """`to_object_display_value` of Django 6.1: an object whose text is empty gets a placeholder."""
    return display_for_value(str(value), EMPTY_VALUE)


def nested_list(items: Any, limit: int | None = None) -> SafeString:
    """`truncated_unordered_list` of Django 6.1: a nested list that shows at most `limit` entries."""
    seen = 0

    def render(entries: Any) -> SafeString:
        nonlocal seen
        rows = []
        entries = list(entries)
        position = 0
        while position < len(entries):
            entry = entries[position]
            children = entries[position + 1] if position + 1 < len(entries) else None
            has_children = isinstance(children, list | tuple)
            position += 2 if has_children else 1
            seen += 1
            shown = limit is None or seen <= limit
            nested = render(children) if has_children else ""
            if shown:
                rows.append((conditional_escape(entry), format_html("<ul>{}</ul>", nested) if nested else ""))
        return format_html_join("\n", "<li>{}{}</li>", rows)

    if limit is not None and limit <= 0:
        return mark_safe("")
    html = render(items)
    if limit is not None and (rest := seen - limit) > 0:
        message = ngettext("…and %(count)d more object.", "…and %(count)d more objects.", rest)
        html += format_html("<li>{}</li>", message % {"count": rest})
    return html
