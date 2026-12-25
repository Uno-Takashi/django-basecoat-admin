"""`{% load basecoat_admin %}`"""

from typing import Any

from django import template
from django.forms import Media
from django.utils.safestring import SafeString

from .. import compat
from ..adapters.icons import render_icon

register = template.Library()


@register.simple_tag
def icon(name: Any, css_class: str = "") -> SafeString:
    """A Lucide icon by name; names of Material Symbols work too."""
    return render_icon(name, css_class)


@register.simple_tag(takes_context=True)
def nonce(context: template.Context) -> str:
    """`nonce="..."` when the project uses a Content Security Policy with nonces, otherwise nothing."""
    return compat.nonce_attr(context)


@register.simple_tag(takes_context=True)
def media_with_nonce(context: template.Context, media: Media | str) -> SafeString:
    """A form's media with the nonce on every tag."""
    return compat.render_media(context, media)
