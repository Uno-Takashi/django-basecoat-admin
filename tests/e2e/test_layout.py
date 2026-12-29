"""What only a browser can measure: sizes, places and colours in special situations."""

import pytest
from django.contrib import admin as django_admin
from django.contrib.auth.models import Group, Permission
from django.core.files.base import ContentFile
from django.utils.html import format_html
from example.library.models import Author, Book, Genre
from example.shop.models import Customer, Order, Payment
from playwright.sync_api import expect

LONG = "Benutzerberechtigungsgruppenverwaltung"


def style(locator, name: str, part: str | None = None) -> str:
    return locator.evaluate("(e, [name, part]) => getComputedStyle(e, part)[name]", [name, part])


def width_of_page(page) -> int:
    return page.evaluate("document.documentElement.scrollWidth")


@pytest.mark.parametrize("icon", [".date-icon", ".clock-icon"])
def test_calendar_and_clock_fit_on_a_phone(goto, library, icon):
    page = goto("auth/user/")
    page.set_viewport_size({"width": 390, "height": 700})
    page.locator("#result_list tbody th a").first.click()
    page.locator(icon).first.click()
    box = page.locator(".calendarbox:visible, .clockbox:visible").bounding_box()
    assert box["x"] >= 0
    assert box["x"] + box["width"] <= 390
    assert box["y"] >= 0
    assert box["y"] + box["height"] <= 700


@pytest.mark.parametrize("language", ["en", "ar"])
@pytest.mark.parametrize("width", [820, 1180, 1600])
def test_the_calendar_fits_beside_the_last_column(goto, library, width, language):
    page = goto(f"library/book/{library.pk}/change/")
    page.set_viewport_size({"width": width, "height": 800})
    page.context.add_cookies([{"name": "django_language", "value": language, "url": page.url}])
    page.reload()
    icon = page.locator("#copies-group .date-icon").first
    icon.click()
    calendar = page.locator(".calendarbox:visible")
    page.wait_for_function(
        "box => box.getBoundingClientRect().left >= 0 && box.getBoundingClientRect().right <= innerWidth",
        arg=calendar.element_handle(),
    )
    # It is not moved further than necessary.
    if width == 1600 and language == "en":
        assert calendar.bounding_box()["x"] == pytest.approx(icon.bounding_box()["x"] + 17, abs=12)


@pytest.mark.parametrize("width", [320, 390, 1280])
@pytest.mark.parametrize("title", ["Development", "Copy of the data of last night"])
def test_every_button_of_the_header_can_be_reached(goto, configure, width, title):
    configure(ENVIRONMENT=title, SHOW_LANGUAGES=True)
    page = goto()
    page.set_viewport_size({"width": width, "height": 700})
    page.reload()
    buttons = page.locator("#header button:visible")
    expect(buttons).to_have_count(5)
    for button in buttons.all():
        assert button.evaluate(
            """button => {
              const { left, right, top, bottom } = button.getBoundingClientRect();
              return [left + 4, right - 4].every((x) =>
                document.elementFromPoint(x, (top + bottom) / 2)?.closest('button') === button);
            }"""
        ), button.get_attribute("aria-label")
    assert width_of_page(page) == width
    if width == 1280:
        environment = page.locator("#environment")
        assert environment.evaluate("e => e.scrollWidth <= e.clientWidth")


def test_the_arrows_between_two_lists_on_a_phone(goto, library, configure):
    page = goto("library/book/")
    page.set_viewport_size({"width": 390, "height": 700})
    page.goto(page.url + f"{library.pk}/change/")
    arrow = page.locator(".selector-add").first
    down = style(arrow, "transform")
    page.evaluate("document.documentElement.dir = 'rtl'")
    assert style(arrow, "transform") == down


def test_a_number_in_a_table_is_one_word(goto, library, superuser):
    superuser.is_superuser = False
    superuser.save()
    superuser.user_permissions.set(Permission.objects.filter(codename__startswith="view_"))
    customer = Customer.objects.create(name="Hana", email="hana@example.com", joined="2026-01-01")
    order = Order.objects.create(number="1", customer=customer, placed="2026-03-01T00:00Z")
    Payment.objects.create(order=order, method="card", amount="123456.50", paid="2026-03-01T00:00Z")
    page = goto()
    page.set_viewport_size({"width": 390, "height": 700})
    amount = goto(f"shop/order/{order.pk}/change/").locator("#payments-group .field-amount .readonly").first
    assert "123456" in amount.inner_text()
    lines = """e => {
      const text = document.createRange();
      text.selectNodeContents(e);
      return new Set([...text.getClientRects()].map(({ top }) => top)).size;
    }"""
    assert amount.evaluate(lines) == 1


def test_an_address_that_opens_a_tab_shows_the_tabs(goto, library):
    customer = Customer.objects.create(name="Hana", email="hana@example.com", joined="2026-01-01")
    order = Order.objects.create(number="1", customer=customer, placed="2026-03-01T00:00Z")
    page = goto(f"shop/order/{order.pk}/change/#fieldset-tab-2")
    expect(page.locator("#id_note")).to_be_visible()
    page.wait_for_timeout(200)
    header = page.locator("#header").bounding_box()
    assert page.get_by_role("tablist").first.bounding_box()["y"] >= header["y"] + header["height"]


def test_chosen_options_are_marked(goto, library, monkeypatch):
    monkeypatch.setattr(django_admin.site._registry[Group], "filter_horizontal", ())
    group = Group.objects.create(name="Clerks")
    group.permissions.set(Permission.objects.all()[:2])
    options = goto(f"auth/group/{group.pk}/change/").locator("select[name=permissions] option")
    assert style(options.nth(0), "backgroundColor") == style(options.nth(1), "backgroundColor")
    assert style(options.nth(0), "backgroundColor") != style(options.nth(2), "backgroundColor")


def test_a_message_with_a_section_has_a_heading(goto):
    alert = goto("shop/customer/").locator("#content .alert").first
    assert alert.locator("strong").bounding_box()["width"] > 100
    assert alert.bounding_box()["height"] < 150


def test_labels_beside_all_kinds_of_fields(goto, library, monkeypatch):
    model_admin = django_admin.site._registry[Book]
    monkeypatch.setattr(model_admin, "compressed_fields", True, raising=False)
    page = goto(f"library/book/{library.pk}/change/")
    legends = page.locator(".form-row:not(.form-multiline) > fieldset.field:visible > legend")
    assert legends.count() > 0
    for legend in legends.all():
        control = legend.locator("xpath=following-sibling::*[1]")
        assert control.bounding_box()["x"] > legend.bounding_box()["x"] + 200
        assert style(legend, "fontSize") == "14px"


def test_long_words_do_not_widen_the_page(goto, library):
    word = "Donaudampfschifffahrtsgesellschaft" * 5
    author = Author.objects.create(name=word)
    Genre.objects.create(name=word)
    book = Book.objects.create(title=word, slug="long", author=author, price=1, published="2020-01-01")
    book.genres.set(Genre.objects.all())
    page = goto(f"library/author/{author.pk}/delete/")
    assert width_of_page(page) == 1280
    page.set_viewport_size({"width": 390, "height": 700})
    page.reload()
    assert width_of_page(page) == 390
    page.goto(page.url.replace("delete", "change"))
    assert width_of_page(page) == 390


def test_fields_with_a_frame_around_them_show_errors(goto):
    page = goto("shop/product/add/")
    page.evaluate("document.querySelector('#product_form').noValidate = true")
    page.locator("input[name=_save]").last.click()
    expect(page.locator(".errornote")).to_be_visible()
    red = style(page.locator("input[name=name]"), "borderTopColor")
    assert style(page.locator(".input-group:has([name=price])"), "borderTopColor") == red
    page = goto("library/book/add/")
    page.evaluate("document.querySelector('#book_form').noValidate = true")
    page.locator("input[name=_save]").last.click()
    expect(page.locator(".errornote")).to_be_visible()
    assert style(page.locator("select[name=author] + .select2 .select2-selection"), "borderTopColor") == red


BASE_SITE = """{% extends "admin/base.html" %}
{% block branding %}
<div id="site-name"><a href="{% url 'admin:index' %}">Polls Administration</a></div>
{% if user.is_anonymous %}{% include "admin/color_theme_toggle.html" %}{% endif %}
{% endblock %}
{% block nav-global %}<a href="/help/">Help for all</a>{% endblock %}"""


@pytest.fixture
def base_site(settings, tmp_path):
    """The template from the tutorial of Django."""
    (tmp_path / "admin").mkdir()
    (tmp_path / "admin/base_site.html").write_text(BASE_SITE)
    settings.TEMPLATES = [
        {**options, "DIRS": [tmp_path, *options["DIRS"]], "APP_DIRS": True} for options in settings.TEMPLATES
    ]


def test_a_header_from_the_guide_of_django(base_site, goto, live_server):
    page = goto()
    header = style(page.locator("#header"), "color")
    for name in ("Polls Administration", "Help for all"):
        assert style(page.get_by_role("link", name=name), "color") == header
    page.context.clear_cookies()
    page.goto(f"{live_server.url}/admin/login/")
    expect(page.locator(".theme-menu").filter(visible=True)).to_have_count(1)
    page.get_by_role("button", name="Colour scheme").click()
    expect(page.get_by_role("menuitemradio", name="Dark")).to_be_visible()


@pytest.mark.parametrize("width", [360, 430])
def test_a_link_of_a_project_beside_the_name_on_a_phone(base_site, goto, width):
    page = goto()
    page.set_viewport_size({"width": width, "height": 700})
    page.reload()
    name, link = (page.locator(part).bounding_box() for part in ("#branding", ".header-tools > a"))
    assert name["x"] + name["width"] <= link["x"]
    assert link["height"] < 40
    assert width_of_page(page) == width


@pytest.mark.parametrize("width", [390, 700])
def test_the_environment_beside_a_long_name(goto, configure, width):
    configure(ENVIRONMENT="Development", SHOW_LANGUAGES=True, SITE_HEADER="Books and more books " * 4)
    page = goto()
    page.set_viewport_size({"width": width, "height": 700})
    page.reload()
    assert page.locator("#environment").bounding_box()["width"] >= 56
    assert width_of_page(page) == width


def test_a_calendar_does_not_move_the_page(goto, library):
    customer = Customer.objects.create(name="Hana", email="hana@example.com", joined="2026-01-01")
    order = Order.objects.create(number="1", customer=customer, placed="2026-03-01T00:00Z")
    Payment.objects.create(
        order=order, method="card", amount="10", paid="2026-03-07T00:00Z"
    )  # A Saturday, so in the last column
    page = goto("shop/order/")
    page.set_viewport_size({"width": 820, "height": 800})
    page.goto(page.url + f"{order.pk}/change/")
    page.locator("#payments-group .date-icon").first.click()
    calendar = page.locator(".calendarbox:visible")
    page.wait_for_function(
        "box => scrollX === 0 && box.getBoundingClientRect().right <= innerWidth",
        arg=calendar.element_handle(),
    )
    # It stays there.
    page.wait_for_timeout(200)
    assert page.evaluate("scrollX") == 0


def test_a_long_address_does_not_widen_a_column(goto, library, monkeypatch):
    class Copies(django_admin.TabularInline):
        model = library.copies.model
        fields = ["place"]
        readonly_fields = ["place"]

        def place(self, copy):
            return "https://example.com/" + "a" * 200

    library.copies.create(shelf="A1")
    monkeypatch.setattr(django_admin.site._registry[Book], "inlines", [Copies])
    page = goto(f"library/book/{library.pk}/change/")
    table = page.locator("#copies-group .table-container")
    assert table.evaluate("table => table.scrollWidth - table.clientWidth") == 0


def test_a_line_of_code_stays_in_its_column(goto, library, monkeypatch):
    class Copies(django_admin.TabularInline):
        model = library.copies.model
        fields = readonly_fields = ["log", "shelf"]

        def log(self, copy):
            return format_html("<pre>{}</pre>", "a line of a log " * 8)

    library.copies.create(shelf="A1")
    monkeypatch.setattr(django_admin.site._registry[Book], "inlines", [Copies])
    page = goto(f"library/book/{library.pk}/change/")
    code = page.locator("#copies-group pre").first
    assert code.evaluate("code => code.scrollWidth <= code.clientWidth")


def test_a_line_of_code_stays_in_its_field(goto, library, monkeypatch):
    def log(book):
        return format_html("<pre>{}</pre>", "a line of a log " * 8)

    model_admin = django_admin.site._registry[Book]
    monkeypatch.setattr(model_admin, "readonly_fields", [log])
    monkeypatch.setattr(model_admin, "fieldsets", [(None, {"fields": ["title", log]})])
    monkeypatch.setattr(model_admin, "prepopulated_fields", {})
    page = goto(f"library/book/{library.pk}/change/")
    page.set_viewport_size({"width": 390, "height": 700})
    page.reload()
    assert width_of_page(page) == 390


def test_an_address_of_a_tab_with_inlines(goto, library):
    customer = Customer.objects.create(name="Hana", email="hana@example.com", joined="2026-01-01")
    for number in range(12):
        Order.objects.create(number=f"{number}", customer=customer, placed="2026-03-01T00:00Z")
    page = goto(f"shop/customer/{customer.pk}/change/")
    page.set_viewport_size({"width": 1280, "height": 500})
    tab = page.locator(".form-tabs > [role=tablist] [role=tab]").last
    panel = tab.get_attribute("aria-controls")
    page.goto(f"{page.url}#{panel}")
    page.reload()
    page.evaluate("panel => document.getElementById(panel).scrollIntoView()", panel)
    header = page.locator("#header").bounding_box()
    assert page.locator(".form-tabs > [role=tablist]").bounding_box()["y"] >= header["height"]


@pytest.mark.parametrize("width", [320, 390])
def test_long_buttons_on_a_phone(goto, library, width):
    page = goto(f"library/book/{library.pk}/change/")
    page.set_viewport_size({"width": width, "height": 700})
    page.reload()
    name = "Enregistrer et continuer les modifications de la fiche"
    button = page.locator("[name=_continue]").last
    button.evaluate("(button, name) => (button.value = name)", name)
    assert button.evaluate("button => button.scrollWidth <= button.clientWidth + 1")  # Safari rounds them.
    page.locator(".object-tools").first.evaluate(
        "(tools, name) => tools.insertAdjacentHTML('beforeend', `<li><button>${name}</button></li>`)",
        name,
    )
    assert width_of_page(page) == width
    page.locator(".object-tools button").last.evaluate("(button, name) => (button.textContent = name)", LONG)
    assert width_of_page(page) == width


def dialog_with(page, name: str, width: int):
    """Opens a dialog with a button of this name, and returns the button."""
    page.set_viewport_size({"width": width, "height": 700})
    page.reload()
    page.evaluate(
        """name => {
            const dialog = document.createElement('dialog');
            dialog.id = 'action-dialog';
            dialog.className = 'dialog action-dialog';
            dialog.innerHTML = `<div><header><h2>Text</h2></header><section>Text</section><footer>
                <button type="button" class="btn" data-variant="outline">Abbrechen</button>
                <button type="submit" class="btn">${name}</button></footer></div>`;
            document.body.append(dialog);
            dialog.showModal();
        }""",
        name,
    )
    return page.get_by_role("dialog").get_by_role("button").last


@pytest.mark.parametrize("name", ["Send this message to everybody who has bought it", LONG])
def test_a_long_button_of_a_dialog_on_a_phone(goto, library, name):
    page = goto()
    send = dialog_with(page, name, width=390)
    cancel = page.get_by_role("button", name="Abbrechen")
    for button in (cancel, send):
        assert button.evaluate("button => button.scrollWidth <= button.clientWidth")
    cancel, send = cancel.bounding_box(), send.bounding_box()
    inside = page.locator(".action-dialog > div").bounding_box()
    assert min(cancel["x"], send["x"]) > inside["x"]
    assert cancel["x"] + cancel["width"] <= send["x"] or send["y"] + send["height"] <= cancel["y"]
    assert max(box["x"] + box["width"] for box in (cancel, send)) < inside["x"] + inside["width"]


def test_links_as_buttons_have_one_height(goto, library):
    page = goto(f"library/book/{library.pk}/change/")
    row = page.locator(".submit-row").last
    row.evaluate("""row => row.insertAdjacentHTML(
        'beforeend', '<a href="#x" class="btn closelink" data-variant="outline">Close</a>'
    )""")
    heights = [row.locator(link).bounding_box()["height"] for link in (".closelink", ".deletelink")]
    assert heights[0] == heights[1]


@pytest.mark.parametrize("name", ["Benachrichtigung senden", "Enregistrer les modifications"])
def test_words_in_a_button_of_a_dialog_stay_whole(goto, library, name):
    page = goto()
    send = dialog_with(page, name, width=320)
    lines_of_words = """button => [...button.firstChild.data.matchAll(/\\S+/g)].map(({ 0: word, index }) => {
        const range = document.createRange();
        range.setStart(button.firstChild, index);
        range.setEnd(button.firstChild, index + word.length);
        return new Set([...range.getClientRects()].map(({ top }) => top)).size;
    })"""
    assert set(send.evaluate(lines_of_words)) == {1}


def test_choices_that_differ_at_the_end(goto, library):
    for number in (1, 2, 3):
        Author.objects.create(name=f"Commission for the publication of old letters, volume {number}")
    page = goto(f"library/book/{library.pk}/change/")
    page.set_viewport_size({"width": 390, "height": 800})
    page.reload()
    page.locator("select[name=author] + .select2").click()
    options = page.locator(".select2-results__option", has_text="Commission")
    expect(options).to_have_count(3)
    for option in options.all():
        assert option.evaluate("option => option.scrollWidth <= option.clientWidth")


def test_the_items_of_the_account_menu_have_one_line(goto):
    page = goto()
    page.get_by_role("button", name="Account").click()
    items = page.locator("#user-menu [role=menuitem]")
    expect(items.first).to_be_visible()
    assert items.evaluate_all("items => new Set(items.map((item) => item.offsetHeight)).size") == 1


def test_a_long_name_of_a_model_on_the_first_page(goto, monkeypatch):
    monkeypatch.setattr(Genre._meta, "verbose_name_plural", LONG)
    page = goto()
    page.set_viewport_size({"width": 1280, "height": 700})
    page.reload()
    name = page.locator("#content li > span:first-child", has_text="berechtigung")
    expect(name).to_be_visible()
    assert name.evaluate("name => name.scrollWidth <= name.clientWidth")


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_a_link_as_a_button_in_a_list(goto, library, configure, monkeypatch, scheme):
    def deposit(book):
        return format_html('<a class="button" href="/deposit/{}/">Deposit</a>', book.pk)

    configure(THEME=scheme)
    monkeypatch.setattr(django_admin.site._registry[Book], "list_display", ["title", deposit])
    monkeypatch.setattr(django_admin.site._registry[Book], "list_editable", [])
    page = goto("library/book/")
    link = page.get_by_role("link", name="Deposit").first
    assert style(link, "color") == style(page.locator("a.addlink").first, "color")
    link.evaluate("link => (link.className = 'deletelink')")
    colors = "link => { const { color } = getComputedStyle(link); link.className = ''; return color; }"
    assert link.evaluate(colors) != style(link, "color")


def test_a_file_in_a_card_on_a_small_phone(goto, library, monkeypatch, settings, tmp_path):
    class Books(django_admin.StackedInline):
        model = Book
        fk_name = "author"
        fields = ["cover"]

    settings.MEDIA_ROOT = tmp_path
    library.cover.save("cover.txt", ContentFile(b"x"))
    monkeypatch.setattr(django_admin.site._registry[Author], "inlines", [Books])
    page = goto("library/author/")
    page.set_viewport_size({"width": 320, "height": 700})
    page.goto(page.url + f"{library.author_id}/change/")
    assert width_of_page(page) == 320


def test_a_button_with_a_long_name_on_a_small_phone(goto, library, monkeypatch):
    monkeypatch.setattr(Genre._meta, "verbose_name", "exceptionally long name of a kind of book")
    page = goto()
    page.set_viewport_size({"width": 320, "height": 700})
    page = goto("library/genre/")
    assert "exceptionally" in page.locator("a.addlink").first.inner_text().lower()
    assert width_of_page(page) == 320


@pytest.mark.parametrize("width", [390, 1280])
def test_a_related_object_can_be_read_in_a_table(goto, library, monkeypatch, width):
    class Books(django_admin.TabularInline):
        model = Book
        fk_name = "author"
        fields = ["translator", "price", "published", "format"]

    monkeypatch.setattr(django_admin.site._registry[Author], "inlines", [Books])
    page = goto("library/author/")
    page.set_viewport_size({"width": width, "height": 800})
    page.goto(page.url + f"{library.author_id}/change/")
    assert page.locator(".tabular select[name$=translator]").first.bounding_box()["width"] >= 100


def test_a_long_heading_in_the_sidebar(goto):
    heading = goto().locator("#nav-sidebar h3", has_text="Authentication and Authorization")
    assert heading.bounding_box()["height"] <= 60
