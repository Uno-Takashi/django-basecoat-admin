"""Colours: how CSS writes them, and how well one can be read on another."""

import colorsys
import math
import re
from collections.abc import Mapping
from typing import TypeAlias

from .errors import ThemeError

READABLE = 4.5
"""The contrast that WCAG asks for."""

_FUNCTION_COLOR = re.compile(
    r"(?:oklch|oklab|lch|lab|hsl|hsla|hwb|rgb|rgba|color)\([a-z0-9.,%/+\s-]+\)\Z", re.IGNORECASE
)
_HEX_COLOR = re.compile(r"#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})\Z", re.IGNORECASE)
_REFERENCE = re.compile(r"var\(--[a-z0-9-]+\)\Z", re.IGNORECASE)
_NAME = re.compile(r"[a-z]+\Z", re.IGNORECASE)
_CHANNELS = re.compile(r"\d{1,3}[\s,]+\d{1,3}[\s,]+\d{1,3}\Z")

NUMBER = r"(?:\d+(?:\.\d+)?|\.\d+)"

_OKLCH = re.compile(rf"oklch\(\s*({NUMBER})(%?)\s+({NUMBER})(%?)\s+({NUMBER})(?:deg)?\s*\)\Z")
_HSL = re.compile(rf"hsl\(\s*({NUMBER})(?:deg)?[\s,]+({NUMBER})%[\s,]+({NUMBER})%\s*\)\Z")
_RGB = re.compile(r"rgb\(\s*(\d+)[ ,]+(\d+)[ ,]+(\d+)\s*\)\Z")
_OPAQUE_HEX = re.compile(r"#([0-9a-f]{3}|[0-9a-f]{6})\Z", re.IGNORECASE)

Channels: TypeAlias = tuple[float, float, float]
"""Red, green and blue from 0 to 1."""


def css_color(value: object) -> str:
    """A colour that is safe to write into a stylesheet. `R G B` channels are accepted as well."""
    text = str(value).strip()
    if _CHANNELS.match(text):
        return f"rgb({' '.join(re.split(r'[ ,]+', text))})"
    if any(p.match(text) for p in (_FUNCTION_COLOR, _HEX_COLOR, _REFERENCE, _NAME)):
        return text
    raise ThemeError(f"{text!r} is not a CSS colour.")


def contrast(first: str, second: str) -> float | None:
    """The WCAG contrast ratio of two colours, or `None` if a notation is not understood."""
    a, b = _luminance(first), _luminance(second)
    if a is None or b is None:
        return None
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def text_color(background: str, scale: Mapping[str, str]) -> str:
    """The lightest or darkest step of the scale if that is readable on `background`.

    Otherwise white or black: one of the two always reaches the contrast that WCAG asks for.
    """

    def best(candidates: tuple[str, str]) -> tuple[float, str]:
        return max((contrast(background, candidate) or 0, candidate) for candidate in candidates)

    if _luminance(background) is None:
        return scale.get("50", "#ffffff")
    ratio, choice = best((scale.get("50", "#ffffff"), scale.get("950", "#000000")))
    return choice if ratio >= READABLE else best(("#ffffff", "#000000"))[1]


def _luminance(color: str) -> float | None:
    """Relative luminance (WCAG) of the notations that scales use; `None` for others."""
    channels = _linear_from_oklch(color)
    if channels is None and (srgb := _srgb(color)):
        channels = tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in srgb)
    if channels is None:
        return None
    red, green, blue = channels
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _srgb(color: str) -> Channels | None:
    if match := _OPAQUE_HEX.match(color):
        size = len(match[1]) // 3
        digits = (match[1][i * size : (i + 1) * size] * (3 - size) for i in range(3))
        return tuple(int(pair, 16) / 255 for pair in digits)
    if match := _RGB.match(color):
        return tuple(int(v) / 255 for v in match.groups())
    if match := _HSL.match(color):
        hue, saturation, lightness = (float(v) for v in match.groups())
        return colorsys.hls_to_rgb(hue / 360, min(lightness, 100) / 100, min(saturation, 100) / 100)
    return None


def _linear_from_oklch(color: str) -> Channels | None:
    """Linear channels, cut off at the edges of sRGB. The matrices are those of the definition of Oklab."""
    if not (match := _OKLCH.match(color.replace("none", "0"))):
        return None
    lightness = float(match[1]) / (100 if match[2] else 1)
    chroma = float(match[3]) * (0.004 if match[4] else 1)
    hue = math.radians(float(match[5]))
    a, b = chroma * math.cos(hue), chroma * math.sin(hue)
    long = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    medium = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    short = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    linear = (
        4.0767416621 * long - 3.3077115913 * medium + 0.2309699292 * short,
        -1.2684380046 * long + 2.6097574011 * medium - 0.3413193965 * short,
        -0.0041960863 * long - 0.7034186147 * medium + 1.7076147010 * short,
    )
    return tuple(min(max(channel, 0.0), 1.0) for channel in linear)
