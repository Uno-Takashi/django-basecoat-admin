"""Pages on paper, and with the few colours of a contrast theme of the system."""

import re

import pytest
from django.contrib.admin import site
from example.library.models import Book
from example.shop import data
from playwright.sync_api import expect

# The contrast of each text with white paper, for those that do not bring their own background.
CONTRASTS = """() => {
    const context = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
    const luminance = (color) => {
        context.fillStyle = color;
        context.fillRect(0, 0, 1, 1);
        const [r, g, b] = [...context.getImageData(0, 0, 1, 1).data].map((value) => {
            const part = value / 255;
            return part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
        });
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    return [...document.querySelectorAll('main :is(h1, h2, th, td, label, p)')]
        .filter((element) => element.checkVisibility() && element.innerText.trim())
        .map((element) => 1.05 / (luminance(getComputedStyle(element).color) + 0.05));
}"""
# The colours that the system has for something selected
SELECTED = """() => {
    const filled = document.body.appendChild(document.createElement('i'));
    filled.style.cssText = 'color: HighlightText; background: Highlight; forced-color-adjust: none';
    const { color, backgroundColor } = getComputedStyle(filled);
    return [color, backgroundColor];
}"""
# Firefox keeps the changes inside a closed <details> until somebody opens it.
CHANGING = "document.getAnimations().filter((change) => change.effect.target.checkVisibility()).length"
DARK = re.compile(r"\bdark\b")


def choose_dark(page) -> None:
    page.locator("#theme-trigger, [aria-label='Colour scheme']").first.click()
    page.get_by_role("menuitemradio", name="Dark").click()


def settle(page) -> None:
    """Wait until the colours have changed."""
    for _ in range(100):
        if not page.evaluate(CHANGING):
            return
        page.wait_for_timeout(50)
    pytest.fail("The colours keep changing.")


def tell(page, event: str) -> None:
    """What a browser does before and after it prints."""
    page.evaluate("(event) => dispatchEvent(new Event(event))", event)


@pytest.mark.parametrize("path", ["library/book/", "library/book/{pk}/change/"])
@pytest.mark.parametrize("system", ["light", "dark"])
def test_a_dark_page_is_light_on_paper(goto, library, path, system):
    page = goto(path.format(pk=library.pk))
    page.emulate_media(color_scheme=system)
    if system == "light":
        choose_dark(page)
    expect(page.locator("html")).to_have_class(DARK)
    settle(page)
    tell(page, "beforeprint")
    page.emulate_media(media="print")
    contrasts = page.evaluate(CONTRASTS)
    assert contrasts
    assert min(contrasts) >= 4.5
    page.emulate_media(media="screen")
    tell(page, "afterprint")
    expect(page.locator("html")).to_have_class(DARK)


def test_filled_parts_are_on_paper(goto):
    """Browsers print a background only if the page asks for that."""
    page = goto("library/book/")
    page.emulate_media(media="print")
    for part in (page.get_by_role("link", name="Add book"), page.locator("tbody input[type=checkbox]").first):
        expect(part).to_have_css("print-color-adjust", "exact")


def test_a_chart_has_its_light_colours_on_paper(goto, configure):
    configure(DASHBOARD_CALLBACK="example.dashboard.dashboard")
    data.fill()
    page = goto()
    page.emulate_media(color_scheme="light")
    chart = page.get_by_role("img", name="Revenue by week")
    expect(chart).to_have_attribute("data-chart-initialized", "true")
    light = chart.evaluate("(canvas) => canvas.toDataURL()")
    choose_dark(page)
    changed = "([canvas, before]) => canvas.toDataURL() !== before"
    page.wait_for_function(changed, arg=[chart.element_handle(), light])
    # In one step, because the browser does not wait either.
    printed = "(canvas) => { dispatchEvent(new Event('beforeprint')); return canvas.toDataURL(); }"
    assert chart.evaluate(printed) == light


@pytest.fixture
def forced(goto):
    """`forced("library/book/")` opens a page with forced colours."""

    def forced(path: str):
        page = goto(path)
        page.emulate_media(forced_colors="active")
        if not page.evaluate("matchMedia('(forced-colors: active)').matches"):
            pytest.skip("This browser has no forced colours")
        return page

    return forced


def test_the_current_entry_of_the_menu_in_forced_colours(forced):
    page = forced("library/book/")
    _, highlight = page.evaluate(SELECTED)
    current, other = (
        page.locator(f"#sidebar li > a{which}").first for which in ("[aria-current]", ":not([aria-current])")
    )
    expect(current).to_have_css("border-inline-start-color", highlight)
    expect(current).to_have_css("border-inline-start-width", "4px")
    expect(other).to_have_css("border-inline-start-width", "0px")


def test_the_current_page_and_tab_in_forced_colours(forced, configure, monkeypatch):
    items = [{"title": "Books", "link": "/admin/library/book/"}, {"title": "Home", "link": "/admin/"}]
    configure(TABS=[{"models": ["library.book"], "items": items}])
    monkeypatch.setattr(site.get_model_admin(Book), "list_per_page", 1)
    page = forced("library/book/")
    color, background = page.evaluate(SELECTED)
    for current in (".page-tabs [aria-current=page]", ".paginator [aria-current=page]"):
        entry = page.locator(current).first
        expect(entry).to_have_css("color", color)
        expect(entry).to_have_css("background-color", background)
