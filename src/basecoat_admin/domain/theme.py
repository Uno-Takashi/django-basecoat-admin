"""From theme settings to Basecoat tokens and the stylesheet that sets them."""

import colorsys
import hashlib
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from ._palettes import PALETTES
from .errors import ThemeError

STYLES = ("vega", "nova", "maia", "lyra", "mira", "luma", "sera", "rhea")
DEFAULT_STYLE = "vega"

_TOKEN = re.compile(r"[a-z][a-z0-9-]*\Z")
_FUNCTION_COLOR = re.compile(
    r"(?:oklch|oklab|lch|lab|hsl|hsla|hwb|rgb|rgba|color)\([a-z0-9.,%/+\s-]+\)\Z", re.IGNORECASE
)
_HEX_COLOR = re.compile(r"#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})\Z", re.IGNORECASE)
_CHANNELS = re.compile(r"\d{1,3}[\s,]+\d{1,3}[\s,]+\d{1,3}\Z")
_REFERENCE = re.compile(r"var\(--[a-z0-9-]+\)\Z", re.IGNORECASE)
_NAME = re.compile(r"[a-z]+\Z", re.IGNORECASE)
_OKLCH = re.compile(r"oklch\(\s*([\d.]+)(%?)\s+([\d.]+)(%?)\s+([\d.]+)(?:deg)?\s*\)\Z")
_HSL = re.compile(r"hsl\(\s*(\d*\.?\d+)(?:deg)?[\s,]+(\d*\.?\d+)%[\s,]+(\d*\.?\d+)%\s*\)\Z")
_LENGTH = re.compile(r"(?:0|\d*\.?\d+(?:px|rem|em))\Z")

# Which step of a scale becomes which token. The steps follow shadcn/ui's own themes.
_BASE_LIGHT = {
    "background": None,
    "foreground": "950",
    "card": None,
    "card-foreground": "950",
    "popover": None,
    "popover-foreground": "950",
    "secondary": "100",
    "secondary-foreground": "900",
    "muted": "100",
    "muted-foreground": "500",
    "accent": "100",
    "accent-foreground": "900",
    "border": "200",
    "input": "200",
    "sidebar": "50",
    "sidebar-foreground": "950",
    "sidebar-accent": "100",
    "sidebar-accent-foreground": "900",
    "sidebar-border": "200",
}
_BASE_DARK = {
    "background": "950",
    "foreground": "50",
    "card": "900",
    "card-foreground": "50",
    "popover": "900",
    "popover-foreground": "50",
    "secondary": "800",
    "secondary-foreground": "50",
    "muted": "800",
    "muted-foreground": "400",
    "accent": "800",
    "accent-foreground": "50",
    "border": "800",
    "input": "700",
    "sidebar": "900",
    "sidebar-foreground": "50",
    "sidebar-accent": "800",
    "sidebar-accent-foreground": "50",
    "sidebar-border": "800",
}
_PRIMARY_LIGHT_STEP = "600"
_PRIMARY_DARK_STEP = "500"
_PRIMARY_TOKENS = ("primary", "sidebar-primary")
_RING_TOKENS = ("ring", "sidebar-ring")
READABLE = 4.5


@dataclass(frozen=True, slots=True)
class Theme:
    light: Mapping[str, str] = field(default_factory=dict)
    dark: Mapping[str, str] = field(default_factory=dict)
    radius: str | None = None

    def __bool__(self) -> bool:
        return bool(self.light or self.dark or self.radius)


def css_color(value: object) -> str:
    """A colour that is safe to write into a stylesheet. `R G B` channels are accepted as well."""
    text = str(value).strip()
    if _CHANNELS.match(text):
        return f"rgb({' '.join(re.split(r'[ ,]+', text))})"
    if any(p.match(text) for p in (_FUNCTION_COLOR, _HEX_COLOR, _REFERENCE, _NAME)):
        return text
    raise ThemeError(f"{text!r} is not a CSS colour.")


def palette(name: str) -> Mapping[str, str]:
    try:
        return PALETTES[name.strip().lower()]
    except KeyError:
        raise ThemeError(f"{name!r} is not a known colour. Known: {', '.join(sorted(PALETTES))}.") from None


def _luminance(color: str) -> float | None:
    """Relative luminance (WCAG) of the notations our scales use; `None` if it cannot be told."""
    if match := _OKLCH.match(color.replace("none", "0")):
        lightness = float(match[1]) / (100 if match[2] else 1)
        chroma = float(match[3]) * (0.004 if match[4] else 1)
        hue = math.radians(float(match[5]))
        a, b = chroma * math.cos(hue), chroma * math.sin(hue)
        long = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
        medium = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
        short = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
        red = 4.0767416621 * long - 3.3077115913 * medium + 0.2309699292 * short
        green = -1.2684380046 * long + 2.6097574011 * medium - 0.3413193965 * short
        blue = -0.0041960863 * long - 0.7034186147 * medium + 1.7076147010 * short
        channels = [min(max(c, 0.0), 1.0) for c in (red, green, blue)]
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]
    if match := re.match(r"#([0-9a-f]{3}|[0-9a-f]{6})\Z", color, re.IGNORECASE):
        size = len(match[1]) // 3
        values = [int(match[1][i * size : (i + 1) * size] * (3 - size), 16) / 255 for i in range(3)]
    elif match := re.match(r"rgb\(\s*(\d+)[ ,]+(\d+)[ ,]+(\d+)\s*\)\Z", color):
        values = [int(v) / 255 for v in match.groups()]
    elif match := _HSL.match(color):
        hue, saturation, lightness = (float(v) for v in match.groups())
        values = list(colorsys.hls_to_rgb(hue / 360, min(lightness, 100) / 100, min(saturation, 100) / 100))
    else:
        return None
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first: str, second: str) -> float | None:
    """The WCAG contrast ratio of two colours, or `None` if a notation is not understood."""
    a, b = _luminance(first), _luminance(second)
    if a is None or b is None:
        return None
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def _on(color: str, scale: Mapping[str, str]) -> str:
    """The text colour for `color`: the lightest or darkest step of its scale if that is readable.

    Otherwise white or black: one of the two always reaches the 4.5:1 that WCAG asks for.
    """

    def best(candidates: tuple[str, str]) -> tuple[float, str]:
        return max((contrast(color, candidate) or 0, candidate) for candidate in candidates)

    if _luminance(color) is None:
        return scale.get("50", "#ffffff")
    ratio, choice = best((scale.get("50", "#ffffff"), scale.get("950", "#000000")))
    return choice if ratio >= READABLE else best(("#ffffff", "#000000"))[1]


def _primary(scale: Mapping[str, str], step: str) -> dict[str, str]:
    color = scale.get(step)
    if color is None:
        return {}
    tokens = dict.fromkeys(_PRIMARY_TOKENS + _RING_TOKENS, color)
    tokens |= {f"{name}-foreground": _on(color, scale) for name in _PRIMARY_TOKENS}
    return tokens


def _clean_scale(scale: Mapping[object, object]) -> dict[str, str]:
    return {str(step): css_color(color) for step, color in scale.items()}


def _base(scale: Mapping[str, str], steps: Mapping[str, str | None]) -> dict[str, str]:
    return {
        token: "#ffffff" if step is None else scale[step]
        for token, step in steps.items()
        if step is None or step in scale
    }


def build_theme(
    *,
    accent: str | None = None,
    base: str | None = None,
    colors: Mapping[str, Mapping[object, object]] | None = None,
    tokens: Mapping[str, Mapping[str, object]] | None = None,
    radius: str | None = None,
) -> Theme:
    """Combine the settings. Later sources win: scales, then named colours, then single tokens."""
    colors = colors or {}
    base_scale = palette(base) if base else _clean_scale(colors.get("base") or {})
    primary_scale = palette(accent) if accent else _clean_scale(colors.get("primary") or {})

    light: dict[str, str] = {}
    dark: dict[str, str] = {}
    if base_scale:
        light |= _base(base_scale, _BASE_LIGHT)
        if {"500", "600"} <= base_scale.keys():
            # Step 500 alone is a little too light for text on step 100 of the same scale.
            light["muted-foreground"] = f"color-mix(in oklab, {base_scale['500']} 60%, {base_scale['600']})"
        dark |= _base(base_scale, _BASE_DARK)
    if primary_scale:
        light |= _primary(primary_scale, _PRIMARY_LIGHT_STEP)
        dark |= _primary(primary_scale, _PRIMARY_DARK_STEP)

    for mode, target in (("light", light), ("dark", dark)):
        for name, value in ((tokens or {}).get(mode) or {}).items():
            token = name.removeprefix("--")
            if not _TOKEN.match(token):
                raise ThemeError(f"{name!r} is not a token name.")
            target[token] = css_color(value)

    if radius is not None:
        radius = str(radius).strip()
        if not _LENGTH.match(radius):
            raise ThemeError(f"BORDER_RADIUS must be a length such as '0.5rem', not {radius!r}.")
    return Theme(light, dark, radius)


def render_css(theme: Theme) -> str:
    """The stylesheet for a theme. It has the same specificity as Basecoat's own tokens and loads later."""

    def block(selector: str, declarations: Mapping[str, str]) -> str:
        body = "".join(f"--{name}:{value};" for name, value in declarations.items())
        return f"{selector}{{{body}}}" if body else ""

    light = dict(theme.light)
    if theme.radius:
        light["radius"] = theme.radius
    return block(":root", light) + block(".dark", theme.dark)


def css_version(css: str) -> str:
    """A short name for the content, so that browsers can cache it for ever."""
    return hashlib.sha256(css.encode()).hexdigest()[:12]
