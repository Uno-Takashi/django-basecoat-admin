"""The colours and the style of a page, as the settings have them."""

from collections.abc import Mapping
from typing import Any

from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest
from django.urls import NoReverseMatch, reverse

from ..domain.errors import ThemeError
from ..domain.theme import DEFAULT_STYLE, build_theme, css_version, render_css
from .settings import SETTINGS_NAME, get_config
from .values import RequestValues


def theme_css(settings_name: str, values: RequestValues) -> str:
    """The stylesheet with the colours from the settings; empty if there are none."""
    config = get_config(settings_name)

    def scales(setting: Any) -> dict[str, Mapping[Any, Any]]:
        resolved = values.resolve(setting) or {}
        return {name: values.resolve(scale) or {} for name, scale in resolved.items()}

    try:
        theme = build_theme(
            accent=values.resolve(config["THEME_ACCENT"]),
            base=values.resolve(config["THEME_BASE"]),
            colors=scales(config["COLORS"]),
            tokens=scales(config["TOKENS"]),
            radius=values.resolve(config["BORDER_RADIUS"]),
        )
    except ThemeError as error:
        raise ImproperlyConfigured(f"{settings_name}: {error}") from error
    return render_css(theme)


def page_look(settings_name: str, values: RequestValues) -> dict[str, Any]:
    """The part of the context that decides how a page looks."""
    config = get_config(settings_name)
    css = theme_css(settings_name, values)
    return {
        "basecoat_style": config["STYLE"] or DEFAULT_STYLE,
        "basecoat_theme_version": css_version(css) if css else None,
        "theme": values.resolve(config["THEME"]),
    }


def look_without_site(request: HttpRequest | None) -> dict[str, Any]:
    """The same for pages whose context no admin site has prepared, such as error pages."""
    if request is not None:
        return page_look(SETTINGS_NAME, RequestValues(request))
    return {"basecoat_style": get_config()["STYLE"], "basecoat_theme_version": None, "theme": None}


def theme_url(request: HttpRequest | None, version: str | None) -> str | None:
    """The address of the stylesheet from `theme_css`. Only the theme's own site has one."""
    if not version:
        return None
    try:
        address = reverse("admin:basecoat_theme", current_app=getattr(request, "current_app", None))
    except NoReverseMatch:
        return None
    return f"{address}?v={version}"
