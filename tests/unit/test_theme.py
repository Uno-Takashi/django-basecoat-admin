import pytest

from basecoat_admin.domain._palettes import PALETTES
from basecoat_admin.domain.errors import ThemeError
from basecoat_admin.domain.theme import build_theme, contrast, css_color, css_version, render_css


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
        "red\n"[:-1] + ";",
    ],
)
def test_anything_else_is_refused(value):
    with pytest.raises(ThemeError):
        css_color(value)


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


def test_own_scales_work_like_unfold():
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
    assert css_version(css) == css_version(css)
    assert css_version(css) != css_version("")


@pytest.mark.parametrize(
    "settings",
    [
        {"accent": "bleu"},
        {"base": "nope"},
        {"radius": "1rem;}"},
        {"tokens": {"light": {"bad name": "red"}}},
        {"tokens": {"light": {"x{}": "red"}}},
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
