"""From theme settings to Basecoat tokens and the stylesheet that sets them."""

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from ._palettes import PALETTES
from .colors import NUMBER, css_color, text_color
from .errors import ThemeError

STYLES = ("vega", "nova", "maia", "lyra", "mira", "luma", "sera", "rhea")
DEFAULT_STYLE = "vega"

PARTS = ("primary", "base")

_TOKEN = re.compile(r"[a-z][a-z0-9-]*\Z")
_LENGTH = re.compile(rf"(?:0|{NUMBER}(?:px|rem|em))\Z")

# Token -> the step of a scale that it takes. `None` is white.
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


@dataclass(frozen=True, slots=True)
class Theme:
    light: Mapping[str, str] = field(default_factory=dict)
    dark: Mapping[str, str] = field(default_factory=dict)
    radius: str | None = None

    def __bool__(self) -> bool:
        return bool(self.light or self.dark or self.radius)


def palette(name: str) -> Mapping[str, str]:
    try:
        return PALETTES[name.strip().lower()]
    except KeyError:
        raise ThemeError(f"{name!r} is not a known colour. Known: {', '.join(sorted(PALETTES))}.") from None


def build_theme(
    *,
    accent: str | None = None,
    base: str | None = None,
    colors: Mapping[str, Mapping[object, object]] | None = None,
    tokens: Mapping[str, Mapping[str, object]] | None = None,
    radius: str | None = None,
) -> Theme:
    """Combine the settings. A named colour wins over a scale from `colors`, a single token over both."""
    scales = colors or {}
    base_scale = palette(base) if base else _clean_scale(scales.get("base"))
    primary_scale = palette(accent) if accent else _clean_scale(scales.get("primary"))
    single = tokens or {}
    return Theme(
        light={
            **_base_tokens(base_scale, _BASE_LIGHT),
            **_quiet_text(base_scale),
            **_primary_tokens(primary_scale, _PRIMARY_LIGHT_STEP),
            **_clean_tokens(single.get("light")),
        },
        dark={
            **_base_tokens(base_scale, _BASE_DARK),
            **_primary_tokens(primary_scale, _PRIMARY_DARK_STEP),
            **_clean_tokens(single.get("dark")),
        },
        radius=None if radius is None else _clean_length(radius),
    )


def _clean_scale(scale: Mapping[object, object] | None) -> dict[str, str]:
    if not isinstance(scale or {}, Mapping):
        raise ThemeError(f"COLORS needs a dictionary of steps and colours for each part, not {scale!r}.")
    return {str(step): css_color(color) for step, color in (scale or {}).items()}


def _clean_tokens(tokens: Mapping[str, object] | None) -> dict[str, str]:
    if not isinstance(tokens or {}, Mapping):
        raise ThemeError(f"TOKENS needs a dictionary for each mode, not {tokens!r}.")
    clean = {}
    for name, value in (tokens or {}).items():
        token = name.removeprefix("--")
        if not _TOKEN.match(token):
            raise ThemeError(f"{name!r} is not a token name.")
        clean[token] = css_color(value)
    return clean


def _clean_length(value: object) -> str:
    length = str(value).strip()
    if not _LENGTH.match(length):
        raise ThemeError(f"BORDER_RADIUS must be a length such as '0.5rem', not {length!r}.")
    return length


def _base_tokens(scale: Mapping[str, str], steps: Mapping[str, str | None]) -> dict[str, str]:
    if not scale:
        return {}
    return {
        token: "#ffffff" if step is None else scale[step]
        for token, step in steps.items()
        if step is None or step in scale
    }


def _quiet_text(scale: Mapping[str, str]) -> dict[str, str]:
    """Step 500 alone is a little too light for text on step 100 of the same scale."""
    if not {"500", "600"} <= scale.keys():
        return {}
    return {"muted-foreground": f"color-mix(in oklab, {scale['500']} 60%, {scale['600']})"}


def _primary_tokens(scale: Mapping[str, str], step: str) -> dict[str, str]:
    color = scale.get(step)
    if color is None:
        return {}
    text = text_color(color, scale)
    return {
        **dict.fromkeys(_PRIMARY_TOKENS + _RING_TOKENS, color),
        **{f"{name}-foreground": text for name in _PRIMARY_TOKENS},
    }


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
