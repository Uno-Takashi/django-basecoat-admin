from collections.abc import Iterator, Mapping
from typing import Any

from django.apps import apps
from django.conf import settings
from django.core import checks

from .adapters.icons import exists
from .adapters.settings import DEFAULTS, IGNORED, SETTINGS_NAME
from .adapters.values import load
from .domain.theme import DEFAULT_STYLE, STYLES


def check_installation(app_configs: Any, **kwargs: Any) -> list[checks.CheckMessage]:
    names = [config.name for config in apps.get_app_configs()]
    if "django.contrib.admin" not in names:
        return [
            checks.Error(
                "'django.contrib.admin' must be in INSTALLED_APPS to use basecoat_admin.",
                id="basecoat_admin.E001",
            )
        ]
    if names.index("basecoat_admin") > names.index("django.contrib.admin"):
        return [
            checks.Error(
                "'basecoat_admin' must be listed before 'django.contrib.admin' in INSTALLED_APPS.",
                hint="Django uses the first template it finds, so the theme has no effect otherwise.",
                id="basecoat_admin.E002",
            )
        ]
    return []


def check_settings(app_configs: Any, **kwargs: Any) -> list[checks.CheckMessage]:
    config = getattr(settings, SETTINGS_NAME, {})
    return [*_check_keys(config), *_check_style(config), *_check_theme(config), *_check_icons(config)]


def _check_keys(config: Mapping[str, Any]) -> Iterator[checks.CheckMessage]:
    for key in sorted(set(config) - set(DEFAULTS) - IGNORED):
        yield checks.Warning(f"{SETTINGS_NAME} has an unknown key {key!r}.", id="basecoat_admin.W001")


def _check_style(config: Mapping[str, Any]) -> Iterator[checks.CheckMessage]:
    style = config.get("STYLE") or DEFAULT_STYLE
    if style not in STYLES:
        yield checks.Error(
            f"{SETTINGS_NAME}['STYLE'] is {style!r}; it must be one of {', '.join(STYLES)}.",
            id="basecoat_admin.E003",
        )


def _check_theme(config: Mapping[str, Any]) -> Iterator[checks.CheckMessage]:
    theme = load(config.get("THEME"))
    if not callable(theme) and theme not in (None, "light", "dark"):
        yield checks.Error(
            f"{SETTINGS_NAME}['THEME'] must be 'light', 'dark' or a function.", id="basecoat_admin.E004"
        )


def _check_icons(config: Mapping[str, Any]) -> Iterator[checks.CheckMessage]:
    for name in sorted(_icon_names(config)):
        if not exists(name):
            yield checks.Warning(
                f"The icon {name!r} in {SETTINGS_NAME} is unknown; a circle is shown instead.",
                hint="Use a name from https://lucide.dev/icons.",
                id="basecoat_admin.W002",
            )


def _icon_names(config: Mapping[str, Any]) -> set[str]:
    """Icons written directly into the settings. What callbacks return is not checked."""
    parts = [part for part in (config.get("SIDEBAR"), config.get("ACCOUNT")) if isinstance(part, dict)]
    menus = [config.get("SITE_DROPDOWN"), *(part.get("navigation") for part in parts)]
    found = {config.get("SITE_SYMBOL"), *(icon for menu in menus for icon in _menu_icons(menu))}
    return {name for name in found if isinstance(name, str)}


def _menu_icons(items: Any) -> Iterator[Any]:
    for item in items if isinstance(items, list | tuple) else ():
        if isinstance(item, dict):
            yield item.get("icon")
            yield from _menu_icons(item.get("items"))
