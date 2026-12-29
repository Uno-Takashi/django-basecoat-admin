"""axe finds what can be checked automatically of WCAG 2.1, levels A and AA."""

import pytest
from axe_playwright_python.sync_playwright import Axe
from example.shop import data
from playwright.sync_api import expect

OPTIONS = {"runOnly": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"], "resultTypes": ["violations"]}
PAGES = [
    "",
    "library/author/",
    "library/book/",
    "library/book/?q=nothing",
    "library/book/{book}/change/",
    "library/book/{book}/delete/",
    "library/book/{book}/history/",
    "shop/order/",
    "shop/order/add/",
    "shop/order/report/",
    "shop/product/add/",
    "auth/user/add/",
    "auth/group/add/",
    "password_change/",
]


# Colours change slowly, and Safari starts with that some frames after a page is loaded.
CALM = """async () => {
    for (let quiet = 0; quiet < 5; quiet++) {
        await new Promise(requestAnimationFrame);
        if (document.getAnimations().some((animation) => animation.playState === 'running')) quiet = 0;
    }
}"""


def problems(page) -> list:
    page.wait_for_load_state("load")
    # Select2 starts when jQuery is ready, and then the theme gives its fields a name.
    page.evaluate("new Promise(done => window.django?.jQuery ? django.jQuery(() => done()) : done())")
    page.evaluate(CALM)
    return [
        (violation["id"], node["target"], node["any"] and node["any"][0]["message"])
        for violation in Axe().run(page, options=OPTIONS).response["violations"]
        for node in violation["nodes"]
    ]


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_pages(goto, library, configure, scheme):
    configure(
        DASHBOARD_CALLBACK="example.dashboard.dashboard",
        ENVIRONMENT="example.callbacks.environment",
        THEME=scheme,
    )
    data.fill()
    found = {address: problems(goto(address.format(book=library.pk))) for address in PAGES}
    assert {address: items for address, items in found.items() if items} == {}


def test_a_phone(goto, library, configure):
    configure(SITE_SYMBOL="book-open", SITE_HEADER="Bookshop")
    page = goto()
    page.set_viewport_size({"width": 390, "height": 800})
    page.reload()
    assert problems(page) == []
    expect(page.get_by_role("button", name="Search")).to_be_visible()


def test_an_open_autocomplete(goto, library):
    page = goto(f"library/book/{library.pk}/change/")
    page.locator("select[name=author] + .select2").click()
    expect(page.locator(".select2-container--open input[type=search]")).to_have_accessible_name("Author")


def test_login_page(watched, live_server, db):
    watched.goto(f"{live_server.url}/admin/login/")
    assert problems(watched) == []
