"""Reading the settings dictionary."""

from collections.abc import Mapping
from typing import Any

from django.conf import settings

from ..domain.theme import DEFAULT_STYLE

SETTINGS_NAME = "BASECOAT_ADMIN"

DEFAULTS: dict[str, Any] = {
    "SITE_TITLE": None,
    "SITE_HEADER": None,
    "SITE_SUBHEADER": None,
    "SITE_VERSION": None,
    "SITE_DROPDOWN": None,
    "SITE_URL": "/",
    "SITE_VIEWS": [],
    "SITE_ICON": None,
    "SITE_SYMBOL": None,
    "SITE_LOGO": None,
    "SITE_FAVICONS": [],
    "STYLE": DEFAULT_STYLE,
    "THEME": None,
    "THEME_ACCENT": None,
    "THEME_BASE": None,
    "COLORS": {},
    "TOKENS": {},
    "BORDER_RADIUS": None,
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": True,
    "SHOW_LANGUAGES": False,
    "SHOW_BACK_BUTTON": False,
    "LANGUAGE_FLAGS": {},
    "LANGUAGES": {"action": None, "navigation": []},
    "GLOBAL_CALLBACK": None,
    "DASHBOARD_CALLBACK": None,
    "ENVIRONMENT": None,
    "ENVIRONMENT_TITLE_PREFIX": None,
    "STYLES": [],
    "SCRIPTS": [],
    "ACCOUNT": {"navigation": []},
    "COMMAND": {"search_models": False, "show_history": False, "search_callback": None},
    "SIDEBAR": {
        "show_search": False,
        "show_all_applications": False,
        "navigation": [],
    },
    "TABS": [],
    "LOGIN": {"image": None, "redirect_after": None, "form": None},
}

# Keys that other themes know. They are accepted without an effect, so that a project can keep its dictionary.
IGNORED = {"FORMS", "SHOW_UI_WARNINGS"}


def get_config(name: str = SETTINGS_NAME) -> dict[str, Any]:
    """The project's settings on top of the defaults. Dictionaries are merged one level deep."""
    config = dict(DEFAULTS)
    for key, value in getattr(settings, name, {}).items():
        default = DEFAULTS.get(key)
        config[key] = (
            {**default, **value} if isinstance(default, dict) and isinstance(value, Mapping) else value
        )
    return config
