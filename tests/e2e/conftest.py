"""Browser tests against a running server.

With Django 6.0 and later it sends the strictest Content Security Policy that the admin works with.
`E2E_BROWSER=firefox` or `E2E_BROWSER=webkit` (the engine of Safari) runs them in another browser.
"""

import datetime
import os
import threading
import time

import pytest
from django.core.signals import request_finished, request_started
from django.utils.timezone import make_aware
from example.library.models import Author, Book, Copy, Genre, Loan, Review
from playwright.sync_api import Browser, Page, expect, sync_playwright

# A script of Django 5.2 listens to `unload`, which Chrome no longer supports.
IGNORED = "unload is not allowed"
# Milliseconds. Several browsers at once can be slow.
PATIENCE = 15_000
expect.set_options(timeout=PATIENCE)


def pytest_collection_modifyitems(items):
    for item in items:
        if "/e2e/" in item.path.as_posix():
            item.add_marker(pytest.mark.e2e)


@pytest.fixture
def library(browser, transactional_db):
    """Two authors with a book each, a copy, a review and a loan."""
    austen, wells = (Author.objects.create(name=name) for name in ("Jane Austen", "H. G. Wells"))
    for name in ("Classic", "Horror", "Romance"):
        Genre.objects.create(name=name)
    emma = Book.objects.create(title="Emma", slug="emma", author=austen, price=10, published="1815-12-23")
    Book.objects.create(
        title="The Time Machine", slug="time", author=wells, price=8, published="1895-05-07", format="ebook"
    )
    copy = Copy.objects.create(book=emma, shelf="AUS-1")
    Review.objects.create(book=emma, reviewer="Noor", rating=4, text="Fine")
    Loan.objects.create(copy=copy, reader="Sam", due=make_aware(datetime.datetime(2026, 5, 4, 18)))
    return emma


@pytest.fixture(scope="session")
def browser():
    # Playwright keeps an event loop in the thread of the tests, which Django takes for asynchronous code.
    os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"
    with sync_playwright() as playwright:
        browser = getattr(playwright, os.environ.get("E2E_BROWSER", "chromium")).launch()
        yield browser
        browser.close()
    del os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"]


@pytest.fixture(scope="session")
def wait_for_server():
    """Waits until the server has answered every request. Before that the database cannot be emptied."""
    busy: set[int] = set()

    def start(**kwargs):
        busy.add(threading.get_ident())

    def finish(**kwargs):
        busy.discard(threading.get_ident())

    def wait():
        end = time.monotonic() + PATIENCE / 1000
        while busy and time.monotonic() < end:
            time.sleep(0.01)

    request_started.connect(start)
    request_finished.connect(finish)
    yield wait
    request_started.disconnect(start)
    request_finished.disconnect(finish)


@pytest.fixture
def watched(browser: Browser, wait_for_server):
    """A new page. Errors on it and violations of the policy fail the test."""
    context = browser.new_context(viewport={"width": 1280, "height": 800}, locale="en")
    page = context.new_page()
    problems: list[str] = []
    page.problems = problems
    page.on("pageerror", lambda error: problems.append(f"{error}"))
    page.on("console", lambda message: message.type == "error" and problems.append(message.text))
    page.set_default_timeout(PATIENCE)
    yield page
    context.close()
    wait_for_server()
    assert [problem for problem in problems if IGNORED not in problem] == []


@pytest.fixture
def goto(watched, live_server, client, superuser, library):
    """`goto("library/book/")` opens a page of the admin as a superuser."""
    client.force_login(superuser)
    cookie = client.cookies["sessionid"]
    watched.context.add_cookies([{"name": "sessionid", "value": cookie.value, "url": live_server.url}])

    def goto(path: str = "") -> Page:
        watched.goto(f"{live_server.url}/admin/{path}")
        return watched

    return goto
