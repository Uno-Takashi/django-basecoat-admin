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


def test_only_the_current_version_is_cached(client, configure, url):
    configure(THEME_ACCENT="blue")
    assert "no-cache" in client.get(url)["Cache-Control"]
    assert "no-cache" in client.get(url, {"v": "old"})["Cache-Control"]
    from basecoat_admin.domain.theme import build_theme, css_version, render_css

    version = css_version(render_css(build_theme(accent="blue")))
    assert "immutable" in client.get(url, {"v": version})["Cache-Control"]


def by_host(request):
    return "red" if request.get_host() == "red.example" else "blue"


def test_a_colour_can_depend_on_the_request(client, configure, url):
    configure(THEME_ACCENT="integration.test_theme_css.by_host")
    assert client.get(url, headers={"host": "red.example"}).content != client.get(url).content


def test_mistakes_name_the_setting(client, configure, url):
    configure(TOKENS={"light": {"primary": "red;}body{display:none"}})
    with pytest.raises(ImproperlyConfigured, match="BASECOAT_ADMIN"):
        client.get(url)
