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


def _icon_names(config: dict[str, Any]) -> set[str]:
    """Icons written directly into the settings. What callbacks return is not checked."""
    found = {config.get("SITE_SYMBOL")}

    def walk(items: Any) -> None:
        if not isinstance(items, list | tuple):
            return
        for item in items:
            if isinstance(item, dict):
                found.add(item.get("icon"))
                walk(item.get("items"))

    sidebar = config.get("SIDEBAR")
    walk(sidebar.get("navigation") if isinstance(sidebar, dict) else None)
    walk(config.get("SITE_DROPDOWN"))
    return {name for name in found if isinstance(name, str)}


def check_settings(app_configs: Any, **kwargs: Any) -> list[checks.CheckMessage]:
    config = getattr(settings, SETTINGS_NAME, {})
    messages: list[checks.CheckMessage] = [
        checks.Warning(f"{SETTINGS_NAME} has an unknown key {key!r}.", id="basecoat_admin.W001")
        for key in sorted(set(config) - set(DEFAULTS) - IGNORED)
    ]
    if (style := config.get("STYLE") or DEFAULT_STYLE) not in STYLES:
        messages.append(
            checks.Error(
                f"{SETTINGS_NAME}['STYLE'] is {style!r}; it must be one of {', '.join(STYLES)}.",
                id="basecoat_admin.E003",
            )
        )
    theme = load(config.get("THEME"))
    if not callable(theme) and theme not in (None, "light", "dark"):
        messages.append(
            checks.Error(
                f"{SETTINGS_NAME}['THEME'] must be 'light', 'dark' or a function.", id="basecoat_admin.E004"
            )
        )
    messages.extend(
        checks.Warning(
            f"The icon {name!r} in {SETTINGS_NAME} is unknown; a circle is shown instead.",
            hint="Use a name from https://lucide.dev/icons.",
            id="basecoat_admin.W002",
        )
        for name in sorted(_icon_names(config))
        if not exists(name)
    )
    return messages
