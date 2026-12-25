import re

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.urls import reverse


@pytest.fixture
def url():
    return reverse("admin:basecoat_theme")


def test_the_login_page_can_load_the_colours(client, configure, url):
    configure(THEME_ACCENT="blue", BORDER_RADIUS="0.25rem")
    response = client.get(url)
    assert response["Content-Type"].startswith("text/css")
    css = response.content.decode()
    assert "--primary:oklch(" in css
    assert "--radius:0.25rem;" in css


def test_only_the_version_in_the_page_is_cached(client, configure, url):
    configure(THEME_ACCENT="blue")
    assert "no-cache" in client.get(url)["Cache-Control"]
    assert "no-cache" in client.get(url, {"v": "old"})["Cache-Control"]
    link = re.search(r'href="([^"]*/theme\.css[^"]*)"', client.get("/admin/login/").text)[1]
    assert link.startswith(f"{url}?v=")
    assert "immutable" in client.get(link)["Cache-Control"]


def by_host(request):
    return "red" if request.get_host() == "red.example" else "blue"


def test_a_colour_can_depend_on_the_request(client, configure, url):
    configure(THEME_ACCENT="integration.test_theme_css.by_host")
    assert client.get(url, headers={"host": "red.example"}).content != client.get(url).content


def test_mistakes_name_the_setting(client, configure, url):
    configure(TOKENS={"light": {"primary": "red;}body{display:none"}})
    with pytest.raises(ImproperlyConfigured, match="BASECOAT_ADMIN"):
        client.get(url)
