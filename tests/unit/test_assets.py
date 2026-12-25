"""What frontend/build.mjs puts into the package."""

import json
import re
from importlib.resources import files

import pytest

PACKAGE = files("basecoat_admin")


@pytest.mark.parametrize("style", ["vega", "nova", "maia", "lyra", "mira", "luma", "sera", "rhea"])
def test_every_style_has_a_stylesheet(style):
    css = (PACKAGE / "static/basecoat_admin/css" / f"{style}.css").read_text(encoding="utf-8")
    assert ".sidebar" in css
    assert "--success" in css
    # Django writes `class="collapse"` for fieldsets that fold. Tailwind has a utility with this name.
    assert not re.search(r"visibility:\s*collapse", css)


def test_icons_are_markup_without_the_svg_element():
    icons = json.loads((PACKAGE / "data/lucide.json").read_text(encoding="utf-8"))
    assert icons["check"] == '<path d="M20 6 9 17l-5-5" />'
    assert not [name for name, body in icons.items() if "<svg" in body or "<script" in body]


@pytest.mark.parametrize("name", ["basecoat", "basecoat-chart", "chart.umd"])
def test_scripts_do_not_refer_to_a_missing_source_map(name):
    assert "sourceMappingURL" not in (PACKAGE / "static/basecoat_admin/js" / f"{name}.min.js").read_text(
        encoding="utf-8"
    )
