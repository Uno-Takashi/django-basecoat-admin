"""The theme stylesheet that follows from the settings."""

from collections.abc import Mapping
from typing import Any

from django.core.exceptions import ImproperlyConfigured

from ..domain.errors import ThemeError
from ..domain.theme import Theme, build_theme
from .settings import get_config
from .values import RequestValues


def request_theme(settings_name: str, values: RequestValues) -> Theme:
    config = get_config(settings_name)

    def scales(setting: Any) -> dict[str, Mapping[Any, Any]]:
        resolved = values.resolve(setting) or {}
        return {name: values.resolve(scale) or {} for name, scale in resolved.items()}

    try:
        return build_theme(
            accent=values.resolve(config["THEME_ACCENT"]),
            base=values.resolve(config["THEME_BASE"]),
            colors=scales(config["COLORS"]),
            tokens=scales(config["TOKENS"]),
            radius=values.resolve(config["BORDER_RADIUS"]),
        )
    except ThemeError as error:
        raise ImproperlyConfigured(f"{settings_name}: {error}") from error
