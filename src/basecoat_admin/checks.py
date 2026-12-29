from collections.abc import Iterator, Mapping
from typing import Any

from django.apps import apps
from django.conf import settings
from django.core import checks
from django.urls import get_resolver

from .adapters.icons import exists
from .adapters.settings import DEFAULTS, IGNORED, SETTINGS_NAME
from .adapters.theme import read_theme
from .adapters.values import load
from .domain.errors import ThemeError
from .domain.theme import DEFAULT_STYLE, PARTS, STYLES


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
    return [message for name in _settings_names() for message in _check_dictionary(name)]


def _settings_names() -> list[str]:
    """The setting of the theme, and those of the project's own sites."""
    if not apps.is_installed("django.contrib.admin"):
        return [SETTINGS_NAME]
    from django.contrib.admin.sites import all_sites

    if getattr(settings, "ROOT_URLCONF", None):
        _ = get_resolver().url_patterns  # A site may be made there.
    own = {getattr(site, "settings_name", SETTINGS_NAME) for site in all_sites} - {SETTINGS_NAME}
    return [SETTINGS_NAME, *sorted(own)]


def _check_dictionary(name: str) -> Iterator[checks.CheckMessage]:
    config = getattr(settings, name, {})
    yield from _check_keys(name, config)
    yield from _check_style(name, config)
    yield from _check_mode(name, config)
    yield from _check_look(name)
    yield from _check_icons(name, config)


def _check_keys(name: str, config: Mapping[str, Any]) -> Iterator[checks.CheckMessage]:
    unknown = [(name, key) for key in sorted(set(config) - set(DEFAULTS) - IGNORED)]
    parts = {**DEFAULTS, "COLORS": dict.fromkeys(PARTS), "TOKENS": {"light": None, "dark": None}}
    for part, known in parts.items():
        if known and isinstance(known, dict) and isinstance(given := config.get(part), Mapping):
            unknown += [(f"{name}[{part!r}]", key) for key in sorted(set(given) - set(known))]
    for place, key in unknown:
        yield checks.Warning(f"{place} has an unknown key {key!r}.", id="basecoat_admin.W001")


def _check_style(name: str, config: Mapping[str, Any]) -> Iterator[checks.CheckMessage]:
    style = config.get("STYLE") or DEFAULT_STYLE
    if style not in STYLES:
        yield checks.Error(
            f"{name}['STYLE'] is {style!r}; it must be one of {', '.join(STYLES)}.", id="basecoat_admin.E003"
        )


def _check_mode(name: str, config: Mapping[str, Any]) -> Iterator[checks.CheckMessage]:
    theme = load(config.get("THEME"))
    if not callable(theme) and theme not in (None, "light", "dark"):
        yield checks.Error(
            f"{name}['THEME'] must be 'light', 'dark' or a function.", id="basecoat_admin.E004"
        )


def _check_look(name: str) -> Iterator[checks.CheckMessage]:
    try:
        read_theme(name, _Constants())
    except ThemeError as error:
        yield checks.Error(f"{name}: {error}", id="basecoat_admin.E005")


class _Constants:
    """The `Values` port without a request. What a function returns is not known then."""

    def resolve(self, value: Any, *args: Any) -> Any:
        loaded = load(value)
        return None if callable(loaded) else loaded

    def open(self, value: Any) -> tuple[Any, "_Constants"]:
        return self.resolve(value), self

    def allows(self, permission: Any) -> bool:
        return True


def _check_icons(name: str, config: Mapping[str, Any]) -> Iterator[checks.CheckMessage]:
    for icon in sorted(_icon_names(config)):
        if not exists(icon):
            yield unknown_icon(icon, name)


def unknown_icon(icon: str, place: str, obj: Any = None) -> checks.Warning:
    return checks.Warning(
        f"The icon {icon!r} in {place} is unknown; a circle is shown instead.",
        hint="Use a name from https://lucide.dev/icons.",
        obj=obj,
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
