"""Colours of labels and badges."""

from collections.abc import Mapping

# django-unfold's names -> the tone used by the badge styles.
TONES = {
    "success": "success",
    "info": "info",
    "warning": "warning",
    "danger": "destructive",
    "destructive": "destructive",
    "error": "destructive",
    "primary": "primary",
    "secondary": "secondary",
    "default": "secondary",
    "outline": "outline",
}
DEFAULT_TONE = "secondary"

# For buttons, where django-unfold's default is a plain button with a border.
BUTTONS = {**TONES, "default": "outline", "ghost": "ghost", "link": "link"}


def tone(name: str | None) -> str:
    return TONES.get(str(name).lower(), DEFAULT_TONE) if name else DEFAULT_TONE


def button_variant(name: str | None) -> str:
    return BUTTONS.get(str(name).lower(), "primary")


def label_tone(value: object, label: object) -> str:
    """The tone for `value`, given the `label` argument of the display decorator.

    A mapping gives a tone per value, a string gives one tone for all, and `True` means the default.
    """
    if isinstance(label, Mapping):
        return tone(label.get(value))
    if isinstance(label, str):
        return tone(label)
    return DEFAULT_TONE
