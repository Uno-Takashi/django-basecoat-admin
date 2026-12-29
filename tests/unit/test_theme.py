import time

import pytest

from basecoat_admin.domain._palettes import PALETTES
from basecoat_admin.domain.colors import contrast, css_color
from basecoat_admin.domain.errors import ThemeError
from basecoat_admin.domain.theme import build_theme, css_version, render_css


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("#1e40af", "#1e40af"),
        ("oklch(62.3% 0.214 259.815)", "oklch(62.3% 0.214 259.815)"),
        ("rgb(1 2 3 / 50%)", "rgb(1 2 3 / 50%)"),
        ("168 85 247", "rgb(168 85 247)"),
        ("168, 85, 247", "rgb(168 85 247)"),
        ("var(--chart-1)", "var(--chart-1)"),
        (" rebeccapurple ", "rebeccapurple"),
    ],
)
def test_colours_are_accepted(value, expected):
    assert css_color(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "red;}body{display:none",
        "url(https://example.com)",
        "#12",
        "</style>",
        "",
        "expression(1)",
        "red;",
    ],
)
def test_anything_else_is_refused(value):
    with pytest.raises(ThemeError):
        css_color(value)


@pytest.mark.parametrize("notation", ["hsl", "oklch"])
def test_a_long_colour_is_read_at_once(notation):
    started = time.perf_counter()
    build_theme(colors={"primary": {"600": f"{notation}({'1' * 20_000})"}})
    assert time.perf_counter() - started < 0.3


def test_a_long_length_is_refused_at_once():
    started = time.perf_counter()
    with pytest.raises(ThemeError):
        build_theme(radius="1" * 20_000)
    assert time.perf_counter() - started < 0.3


@pytest.mark.parametrize(
    ("value", "is_read"),
    [("hsl(.5 100% 50.5%)", True), ("oklch(.6 0.2 29)", True), ("oklch(1.2.3 0 0)", False)],
)
def test_numbers_in_colours(value, is_read):
    assert (contrast(value, "#ffffff") is not None) == is_read
    assert build_theme(colors={"primary": {"600": value}}).light["primary"] == value


def test_no_settings_give_no_stylesheet():
    theme = build_theme()
    assert not theme
    assert render_css(theme) == ""


def test_accent_sets_primary_in_both_modes():
    theme = build_theme(accent="blue")
    assert theme.light["primary"] == PALETTES["blue"]["600"]
    assert theme.dark["primary"] == PALETTES["blue"]["500"]
    assert theme.light["ring"] == theme.light["sidebar-ring"] == theme.light["primary"]


@pytest.mark.parametrize("accent", sorted(PALETTES))
@pytest.mark.parametrize("mode", ["light", "dark"])
def test_text_on_the_accent_is_readable(accent, mode):
    tokens = getattr(build_theme(accent=accent), mode)
    assert contrast(tokens["primary"], tokens["primary-foreground"]) >= 4.5


def test_base_sets_everything_but_primary():
    slate = PALETTES["slate"]
    theme = build_theme(base="slate", accent="blue")
    assert theme.light["primary"] == PALETTES["blue"]["600"]
    assert (theme.light["background"], theme.light["foreground"]) == ("#ffffff", slate["950"])
    assert (theme.dark["background"], theme.dark["foreground"]) == (slate["950"], slate["50"])
    assert theme.light["muted-foreground"] == f"color-mix(in oklab, {slate['500']} 60%, {slate['600']})"
    own = build_theme(colors={"base": {"950": "#111111", "200": "#cccccc"}})
    assert (own.light["foreground"], own.light["border"], own.dark["background"]) == (
        "#111111",
        "#cccccc",
        "#111111",
    )
    # Steps that are missing stay as the style has them.
    assert "muted-foreground" not in own.light
    assert "primary" not in own.light


def test_own_scales():
    theme = build_theme(
        colors={"primary": {600: "10 20 30", "500": "#abcdef", 50: "#ffffff", 950: "#000000"}}
    )
    assert theme.light["primary"] == "rgb(10 20 30)"
    assert theme.light["primary-foreground"] == "#ffffff"
    assert theme.dark["primary"] == "#abcdef"
    assert theme.dark["primary-foreground"] == "#000000"


def test_single_tokens_win():
    theme = build_theme(accent="blue", tokens={"light": {"--primary": "#111111", "chart-1": "red"}})
    assert theme.light["primary"] == "#111111"
    assert theme.light["chart-1"] == "red"
    assert theme.dark["primary"] == PALETTES["blue"]["500"]


def test_stylesheet():
    css = render_css(
        build_theme(tokens={"light": {"primary": "#111111"}, "dark": {"primary": "#eeeeee"}}, radius="0")
    )
    assert css == ":root{--primary:#111111;--radius:0;}.dark{--primary:#eeeeee;}"
    # The same in every process, because one may answer for the page and another one for the stylesheet.
    assert css_version(css) == "9cc2a3f4f1be"
    assert css_version(css) != css_version("")


@pytest.mark.parametrize(
    "settings",
    [
        {"accent": "bleu"},
        {"base": "nope"},
        {"radius": "1rem;}"},
        {"tokens": {"light": {"bad name": "red"}}},
        {"tokens": {"light": {"x{}": "red"}}},
        {"tokens": {"light": {"x\n": "red"}}},
    ],
)
def test_mistakes_are_reported(settings):
    with pytest.raises(ThemeError):
        build_theme(**settings)


def test_contrast_matches_wcag():
    assert contrast("#000000", "#ffffff") == pytest.approx(21)
    assert contrast("rgb(118 118 118)", "#ffffff") == pytest.approx(4.54, abs=0.01)
    assert contrast("oklch(100% 0 0)", "oklch(0 0 0)") == pytest.approx(21, abs=0.05)
    assert contrast("red", "#ffffff") is None


@pytest.mark.parametrize(
    ("same", "expected"),
    [
        # Red, green and blue of sRGB, with the contrast that WCAG gives them on white
        (["#ff0000", "#f00", "rgb(255, 0, 0)", "hsl(0 100% 50%)", "oklch(62.8% 0.2577 29.23)"], 4.0),
        (["#00ff00", "#0F0", "rgb(0 255 0)", "hsl(120deg, 100%, 50%)", "oklch(86.64% 0.2948 142.5)"], 1.37),
        (["#0000ff", "#00f", "hsl(240 100% 50%)", "oklch(45.2% 0.3132 264.05)"], 8.59),
    ],
)
def test_contrast_of_colours_in_every_notation(same, expected):
    for color in same:
        assert contrast(color, "#ffffff") == pytest.approx(expected, abs=0.01), color


@pytest.mark.parametrize("color", ["#ff0", "hsl(60 100% 50%)", "#ffff00"])
def test_text_on_a_light_colour_is_dark(color):
    theme = build_theme(colors={"primary": {"500": color, "600": color}})
    assert theme.light["primary-foreground"] == theme.dark["primary-foreground"] == "#000000"
