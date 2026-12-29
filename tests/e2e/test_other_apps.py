"""Markup and stylesheets that other apps bring into the pages."""

import pytest
from example.library.models import Genre
from playwright.sync_api import expect

ADD = "(place, html) => place.insertAdjacentHTML('afterbegin', html)"
TABS = """
<div id="foreign">
  <ul role="tablist">
    <li role="tab" aria-controls="de" aria-selected="false"><a href="#de">DE</a></li>
    <li role="tab" aria-controls="fr" aria-selected="false"><a href="#fr">FR</a></li>
  </ul>
  <div role="tabpanel" id="de">Deutsch</div>
  <div role="tabpanel" id="fr">Français</div>
</div>"""
RANGE = """
<div class="admindatefilter">
  <p class="datetime"><span class="field"><label>Date:</label>
    <input type="text" class="vDateField" value="2026-03-01">
    <span class="datetimeshortcuts"><a href="#today">Today</a> | <a href="#calendar">Calendar</a></span>
    </span></p>
</div>"""


@pytest.fixture
def form(goto, library):
    return goto(f"library/book/{library.pk}/change/")


def add(page, html: str) -> None:
    page.locator("#content form").first.evaluate(ADD, html)


def test_tabs_of_another_app(form):
    add(form, TABS)
    address = form.url
    form.get_by_role("tab", name="DE").click()
    expect(form.get_by_text("Français")).to_be_visible()
    form.get_by_role("tab", name="DE").press("ArrowRight")
    assert form.locator("#foreign [hidden], #foreign [aria-selected=true]").count() == 0
    assert form.url in (address, f"{address}#de")


def test_the_address_of_a_tab_of_another_app(goto, library, watched):
    watched.add_init_script(
        "addEventListener('readystatechange', () => {"
        "  if (document.readyState !== 'interactive') return;"
        "  document.querySelector('#content form').insertAdjacentHTML('afterbegin', "
        "    '<div role=tabpanel id=fr>Français</div>');"
        "}, true);"
    )
    goto(f"library/book/{library.pk}/change/#fr")
    expect(watched.get_by_text("Français")).to_be_visible()
    # The rest of the script has run.
    expect(watched.locator("html[data-ready]")).to_have_count(1)


def test_stylesheets_of_django(goto, library, configure, form):
    """Other apps load them again."""
    height = form.locator(".submit-row a.deletelink").first.bounding_box()["height"]
    configure(STYLES=["/static/admin/css/forms.css", "/static/admin/css/widgets.css"])
    library.genres.add(Genre.objects.create(name="Novel"))
    page = goto(f"library/book/{library.pk}/change/")
    title = page.locator(".selector-chosen-title").first
    expect(title).to_be_visible()
    colors = title.evaluate("""title => {
        const probe = (color) => {
            const context = document.createElement('canvas').getContext('2d');
            for (const layer of [getComputedStyle(document.body).backgroundColor, color]) {
                context.fillStyle = layer;
                context.fillRect(0, 0, 1, 1);
            }
            return [...context.getImageData(0, 0, 1, 1).data].slice(0, 3);
        };
        const { color, backgroundColor } = getComputedStyle(title);
        return [probe(color), probe(backgroundColor)];
    }""")
    assert sum(abs(a - b) for a, b in zip(*colors, strict=True)) > 300
    own = page.locator(".submit-row a.btn.deletelink").first
    add(page, '<div class="submit-row"><a class="deletelink" href="#x">Delete it</a></div>')
    for link in (own, page.get_by_role("link", name="Delete it")):
        assert link.evaluate("link => link.scrollHeight <= link.clientHeight")
        assert link.bounding_box()["height"] == height


@pytest.mark.parametrize(("style", "case"), [("vega", "none"), ("sera", "uppercase")])
def test_the_letters_of_a_button_with_the_stylesheet_of_django(goto, configure, style, case):
    configure(STYLE=style, STYLES=["/static/admin/css/forms.css"])
    page = goto("library/book/add/")
    for button in page.locator(".submit-row input").all():
        expect(button).to_have_css("text-transform", case)


@pytest.mark.parametrize(("style", "height"), [("mira", 28), ("nova", 32), ("vega", 36), ("sera", 40)])
@pytest.mark.parametrize("width", [390, 1280])
def test_buttons_have_the_height_of_their_style(goto, library, configure, style, height, width):
    configure(STYLE=style)
    page = goto(f"library/book/{library.pk}/change/")
    page.set_viewport_size({"width": width, "height": 800})
    page.reload()
    buttons = page.locator(".submit-row .btn, .object-tools .btn").all()
    assert {button.bounding_box()["height"] for button in buttons} == {height}


def test_a_filter_for_dates(goto, library, configure, form):
    configure(STYLES=["/static/admin/css/widgets.css"])
    page = goto(f"library/book/{library.pk}/change/")
    add(page, RANGE)
    page.evaluate("""() => {
        const sheet = new CSSStyleSheet();
        sheet.replaceSync('.admindatefilter .datetimeshortcuts { position: absolute; padding-top: 4px }');
        document.adoptedStyleSheets = [sheet];
    }""")
    parts = [page.locator(f".admindatefilter {part}") for part in ("label", "input", ".datetimeshortcuts")]
    label, field, shortcuts = (part.bounding_box() for part in parts)
    assert label["y"] + label["height"] <= field["y"] + 14
    is_beside = shortcuts["x"] >= field["x"] + field["width"]
    assert is_beside or shortcuts["y"] >= field["y"] + field["height"]


def test_bold_text_in_an_editor(form):
    add(form, '<div contenteditable="true"><p>A <strong>bold</strong> word</p></div>')
    weight = form.locator("[contenteditable] strong").evaluate("e => getComputedStyle(e).fontWeight")
    assert int(weight) >= 700


def test_a_link_that_deletes_a_translation(form):
    add(form, '<div class="parler-language-tabs"><a class="deletelink" href="#x">&nbsp;</a></div>')
    image = form.locator(".parler-language-tabs a").evaluate("a => getComputedStyle(a).backgroundImage")
    assert "delete" in image


def test_a_row_of_a_stacked_inline_from_another_template(form):
    add(
        form,
        """<div class="inline-related"><h3>First</h3><fieldset class="module"><div class="form-row">
        <div class="form-field"><label for="other">Name</label><div class="control"><input id="other">
        </div></div></div></fieldset></div>""",
    )
    heading = form.get_by_role("heading", name="First").bounding_box()
    assert form.locator("label[for=other]").bounding_box()["y"] >= heading["y"] + heading["height"]


def test_a_filter_with_the_template_of_django(goto, library):
    page = goto("library/book/")
    panel = page.locator("details[data-filter-title]").first
    looks = """details => {
        const { listStyleType, paddingInlineStart } = getComputedStyle(details.querySelector('ul'));
        const { display, textDecorationLine } = getComputedStyle(details.querySelector('a'));
        return [listStyleType, paddingInlineStart, display, textDecorationLine];
    }"""
    expected = panel.evaluate(looks)
    panel.evaluate("details => details.classList.remove('filter')")
    assert panel.evaluate(looks) == expected
