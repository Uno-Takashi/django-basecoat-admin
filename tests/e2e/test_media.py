"""Pages on paper, and with the few colours of a contrast theme of the system."""

import re

import pytest
from django.contrib.admin import site
from example.library.models import Book, Genre
from example.shop import data
from example.shop.models import Order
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
# What a colour is on the page
RESOLVED = """color => {
    const context = document.createElement('canvas').getContext('2d');
    context.fillStyle = color;
    return context.fillStyle;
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


def test_the_series_of_a_chart_in_forced_colours(forced, configure):
    configure(DASHBOARD_CALLBACK="example.dashboard.dashboard")
    data.fill()
    page = forced("")
    if not page.evaluate("CSS.supports('forced-color-adjust', 'none')"):
        pytest.skip("This browser keeps the colours of a page")
    page.reload()
    line = page.get_by_role("img", name="Orders by week")
    expect(line).to_have_attribute("data-chart-initialized", "true")
    colors = "canvas => canvas.chart.data.datasets.map((dataset) => dataset.borderColor)"
    assert len(set(line.evaluate(colors))) == 2
    tooltip = "canvas => canvas.chart.options.plugins.tooltip"
    background, text = (line.evaluate(f"{tooltip}.{name}") for name in ("backgroundColor", "bodyColor"))
    assert page.evaluate(RESOLVED, background) != page.evaluate(RESOLVED, text)


def test_the_marked_result_of_the_search_in_forced_colours(forced):
    page = forced("")
    page.keyboard.press("Control+k")
    page.keyboard.type("bo")
    option = page.locator("#command a.active")
    expect(option).to_be_visible()
    assert option.evaluate("e => getComputedStyle(e).outlineStyle") == "solid"


def test_fields_show_the_focus_in_forced_colours(forced, library):
    page = forced(f"library/book/{library.pk}/change/")
    author = "select[name=author] + .select2"
    fields = {
        "input[name=title]": "input[name=title]",
        "select[name=translator]": "select[name=translator]",
        "textarea[name=summary]": "textarea[name=summary]",
        "#id_genres_from": ".selector-available",
        f"{author} .select2-selection": f"{author} .select2-selection",
    }
    page.evaluate("document.querySelectorAll('details').forEach((details) => (details.open = true))")
    expect(page.locator(author)).to_be_visible()
    for field, frame in fields.items():
        page.locator(field).first.focus()
        expect(page.locator(frame).first).to_have_css("outline-style", "solid")
        expect(page.locator(frame).first).to_have_css("outline-width", "2px")
        page.evaluate("document.activeElement.blur()")
        expect(page.locator(frame).first).not_to_have_css("outline-width", "2px")


def test_the_marked_option_of_select2_in_forced_colours(forced, library):
    page = forced(f"library/book/{library.pk}/change/")
    color, background = page.evaluate(SELECTED)
    page.locator("select[name=author] + .select2").click()
    page.locator(".select2-search__field").press("ArrowDown")
    option = page.locator(".select2-results__option--highlighted")
    expect(option).to_have_css("color", color)
    expect(option).to_have_css("background-color", background)


def test_what_only_a_screen_needs_is_not_printed(goto, library):
    page = goto(f"library/book/{library.pk}/change/")
    expect(page.locator("select[name=author] + .select2")).to_be_visible()
    page.emulate_media(media="print")
    expect(page.locator(".select2-container").first).to_be_hidden()
    expect(page.locator("select[name=author]")).to_be_visible()
    page.emulate_media(media="screen")
    data.fill()
    page = goto("shop/order/")
    expect(page.locator("tbody .row-actions").first).to_be_visible()
    page.emulate_media(media="print")
    expect(page.locator("tbody .row-actions").first).to_be_hidden()


def test_the_buttons_of_a_form_do_not_cover_a_printed_page(goto, library):
    page = goto(f"library/book/{library.pk}/change/")
    page.emulate_media(media="print")
    assert page.locator(".form-footer").evaluate("e => getComputedStyle(e).position") == "static"


def test_a_printed_field_shows_all_its_values(goto, library, monkeypatch):
    genres = [Genre.objects.create(name=f"Genre {number}") for number in range(12)]
    library.genres.set(genres)
    for name, value in {"filter_horizontal": [], "autocomplete_fields": ["genres"]}.items():
        monkeypatch.setattr(site._registry[Book], name, value)
    page = goto(f"library/book/{library.pk}/change/")
    page.emulate_media(media="print")
    field = page.locator("select[name=genres]")
    expect(field).to_be_visible()
    assert field.evaluate("list => list.scrollHeight - list.clientHeight") <= 1


def test_only_the_chosen_values_of_two_lists_are_printed(goto, library):
    page = goto(f"library/book/{library.pk}/change/")
    expect(page.locator(".selector-available")).to_be_visible()
    page.emulate_media(media="print")
    expect(page.locator(".selector-available")).to_be_hidden()
    expect(page.locator(".selector-chosen")).to_be_visible()
    widths = [page.locator(part).bounding_box()["width"] for part in (".selector", ".selector-chosen")]
    assert widths[0] == widths[1]


def test_a_printed_table_leaves_its_card(goto, monkeypatch):
    data.fill()
    names = ["number", "customer", "status", "total", "placed", "express", "due"]
    monkeypatch.setattr(site._registry[Order], "list_display", names * 2)
    page = goto("shop/order/")
    page.set_viewport_size({"width": 720, "height": 1000})
    page.emulate_media(media="print")
    clipped = """table => {
        const end = (box) => box.getBoundingClientRect().right;
        const boxes = [];
        for (let box = table.parentElement; box; box = box.parentElement) {
            const cuts = getComputedStyle(box).overflowX !== 'visible';
            if (cuts && end(box) < end(table)) boxes.push(box.id || box.className || box.tagName);
        }
        return boxes;
    }"""
    assert page.locator("#result_list").evaluate(clipped) == []
