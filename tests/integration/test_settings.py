"""Branding, navigation and the other parts of BASECOAT_ADMIN."""

import re
from importlib import import_module

import pytest
from django.contrib.auth.models import Permission
from django.core.exceptions import ImproperlyConfigured
from django.utils.translation import gettext_lazy
from example.library.models import Author, Book

from basecoat_admin.forms import AuthenticationForm


def text(response):
    return response.content.decode()


@pytest.fixture
def clerk(client, django_user_model, db):
    user = django_user_model.objects.create_user("clerk", is_staff=True)
    user.user_permissions.add(Permission.objects.get(codename="view_book"))
    client.force_login(user)
    return client


def test_branding(admin, configure):
    configure(
        SITE_TITLE="Shop title",
        SITE_HEADER="Shop header",
        SITE_SUBHEADER="Back office",
        SITE_VERSION="1.2.3",
        SITE_SYMBOL="storefront",
        ENVIRONMENT_TITLE_PREFIX="DEV",
        ENVIRONMENT=("Development", "warning"),
        SITE_FAVICONS=[
            {"rel": "icon", "sizes": "32x32", "type": "image/svg+xml", "href": lambda request: "/f.svg"}
        ],
        STYLES=[lambda request: "/own.css"],
        SCRIPTS=["/own.js"],
    )
    html = text(admin.get("/admin/"))
    title = re.search(r"<title>(.*?)</title>", html)[1]
    assert title.startswith("[DEV] ")
    assert title.endswith("| Shop title")
    for expected in ("Shop header", "Back office", "1.2.3", "Development", 'href="/f.svg" sizes="32x32"'):
        assert expected in html
    assert 'data-variant="warning" id="environment"' in html
    assert 'href="/own.css"' in html
    assert 'src="/own.js"' in html


def test_logo_per_mode(admin, configure):
    configure(SITE_LOGO={"light": "/light.svg", "dark": lambda request: "/dark.svg"})
    html = text(admin.get("/admin/"))
    assert re.search(r'src="/light.svg"[^>]*dark:hidden', html)
    assert re.search(r'src="/dark.svg"[^>]*hidden dark:block', html)


def test_one_picture_for_both_modes(admin, configure):
    configure(SITE_LOGO="/logo.svg", SITE_ICON=lambda request: "/icon.svg")
    html = text(admin.get("/admin/"))
    assert re.findall(r'<img src="/logo.svg"[^>]* class="([^"]*)"', html) == ["brand-logo"]
    configure(SITE_LOGO=None)
    html = text(admin.get("/admin/"))
    assert '<span class="brand-icon" data-image><img src="/icon.svg" alt=""></span>' in html


def test_no_picture_for_any_mode(admin, configure):
    configure(SITE_LOGO={"light": lambda request: None, "dark": lambda request: ""})
    page = text(admin.get("/admin/"))
    assert 'class="brand-logo"' not in page
    assert "Django administration</strong>" in page


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_a_picture_for_one_mode_stands_for_both(admin, configure, mode):
    configure(SITE_LOGO={mode: "/logo.svg"})
    page = text(admin.get("/admin/"))
    assert page.count('src="/logo.svg"') == 1
    assert 'class="brand-logo"' in page


def test_environment_without_a_colour(admin, configure):
    configure(ENVIRONMENT="Production")
    assert 'data-variant="secondary" id="environment" title="Production">Production</span>' in text(
        admin.get("/admin/")
    )


def test_environment_with_a_translated_text(admin, configure):
    configure(ENVIRONMENT=gettext_lazy("Home"))
    assert ">Home</span>" in admin.get("/admin/", headers={"accept-language": "en"}).text


def test_view_on_site_can_be_hidden(admin, configure):
    author = Author.objects.create(name="Ann")
    book = Book.objects.create(title="Emma", slug="emma", author=author, price=1, published="1815-12-23")
    url = f"/admin/library/book/{book.pk}/change/"
    assert "viewsitelink" in text(admin.get(url))
    configure(SHOW_VIEW_ON_SITE=False)
    assert "viewsitelink" not in text(admin.get(url))


def test_forced_theme(admin, configure):
    configure(THEME="dark")
    html = text(admin.get("/admin/"))
    assert 'data-forced-theme="dark"' in html
    assert "data-theme-choice" not in html


def test_site_url(admin, configure):
    assert 'href="/"' in text(admin.get("/admin/"))
    configure(SITE_URL=None)
    assert "View site" not in text(admin.get("/admin/"))


NAVIGATION = [
    {
        "title": "Library",
        "items": [
            {"title": "Home", "link": "/admin/", "icon": "house"},
            {"title": "Books", "link": "/admin/library/book/", "badge": lambda request: 7},
            {"title": "Users", "link": "/admin/auth/user/", "permission": "auth.view_user"},
        ],
    },
    {
        "title": "Boss",
        "collapsible": True,
        "items": [
            {"title": "Secret", "link": "/secret/", "permission": lambda request: request.user.is_superuser}
        ],
    },
]


def test_navigation(admin, configure):
    configure(SIDEBAR={"navigation": NAVIGATION, "show_search": True, "show_all_applications": True})
    html = text(admin.get("/admin/library/book/"))
    assert 'id="nav-filter"' in html
    assert "All applications" in html
    assert re.findall(r'<a href="([^"]+)" aria-current="page">', html) == ["/admin/library/book/"]
    assert re.search(r'data-variant="secondary">7</span>', html)
    assert "/secret/" in html
    assert '<details class="nav-group">' in html


def test_navigation_hides_what_is_not_permitted(clerk, configure):
    configure(SIDEBAR={"navigation": NAVIGATION})
    html = text(clerk.get("/admin/"))
    assert "/admin/library/book/" in html
    assert "/admin/auth/user/" not in html
    assert "/secret/" not in html
    assert "Boss" not in html


# Importable, and with an effect that cannot be missed
PATH = "os.getcwd"
ENTRY = {"title": PATH, "link": PATH}


@pytest.mark.parametrize(
    "config",
    [
        {"SIDEBAR": {"navigation": lambda request: [{"title": PATH, "badge": PATH, "items": [ENTRY]}]}},
        {"SIDEBAR": {"navigation": [{"items": lambda request: [ENTRY | {"badge": PATH, "items": [ENTRY]}]}]}},
        {"SIDEBAR": {"navigation": [{"items": [{"title": "x", "items": lambda request: [ENTRY]}]}]}},
        {"SITE_DROPDOWN": lambda request: [ENTRY]},
        {"ACCOUNT": {"navigation": lambda request: [ENTRY]}},
        {"TABS": lambda request: [{"models": ["library.book"], "items": [ENTRY]}]},
        {"TABS": [{"models": ["library.book"], "items": lambda request: [ENTRY]}]},
        {"SITE_LOGO": lambda request: {"light": PATH, "dark": PATH}},
        {"SITE_FAVICONS": lambda request: [{"rel": "icon", "href": PATH}]},
        {"STYLES": lambda request: [PATH]},
        {"SCRIPTS": lambda request: [PATH]},
        {"SITE_HEADER": lambda request: PATH},
    ],
)
def test_what_a_function_returns_is_never_imported(admin, configure, config):
    """It may come from the database, so from somebody who may write there."""
    configure(**config)
    response = admin.get("/admin/library/book/")
    assert response.status_code == 200
    assert PATH in text(response)


def test_colours_from_a_function_are_never_imported(admin, configure):
    configure(COLORS=lambda request: {"primary": PATH})
    with pytest.raises(ImproperlyConfigured, match=PATH):
        admin.get("/admin/")


def test_functions_inside_of_what_a_function_returns(admin, configure):
    configure(SITE_DROPDOWN=lambda request: [{"title": lambda request: request.user.username, "link": "/"}])
    assert re.search(r'role="menuitem" href="/">\s*boss', text(admin.get("/admin/")))


def test_a_permission_with_the_name_of_a_module(clerk, configure):
    import_module("example.callbacks")
    links = [
        {"title": "Refunds", "link": "/refunds/", "permission": "example.callbacks"},
        {"title": "Books", "link": "/books/", "permission": "library.view_book"},
    ]
    configure(SITE_DROPDOWN=links)
    page = text(clerk.get("/admin/"))
    assert "/books/" in page
    assert "/refunds/" not in page


def test_menus(admin, configure):
    configure(
        SITE_DROPDOWN=[{"title": "Shop", "link": "/shop/", "icon": "store", "attrs": {"target": "_blank"}}],
        ACCOUNT={"navigation": [{"title": "Profile", "link": lambda request: f"/users/{request.user.pk}/"}]},
    )
    html = text(admin.get("/admin/"))
    assert re.search(r'role="menuitem" href="/shop/" target="_blank"', html)
    assert "Profile" in html


def test_languages(admin, configure):
    assert 'id="language-menu"' not in text(admin.get("/admin/"))
    configure(SHOW_LANGUAGES=True, LANGUAGE_FLAGS={"ja": "🇯🇵"})
    html = text(admin.get("/admin/", headers={"accept-language": "ja"}))
    assert 'action="/i18n/setlang/"' in html
    assert re.search(
        r'value="ja" aria-checked="true" lang="ja"><span aria-hidden="true">🇯🇵</span>日本語', html
    )
    assert 'value="ar" aria-checked="false" lang="ar"' in html


def test_own_language_list(admin, configure):
    configure(
        SHOW_LANGUAGES=True,
        LANGUAGES={
            "action": "/lang/",
            "navigation": [
                {"code": "de", "name": "German"},
                {"code": "fr", "name_local": "Français (CH)"},
                {"code": "tlh", "name": "Klingon"},  # Django does not know it.
                {"code": "x-own"},
            ],
        },
    )
    html = text(admin.get("/admin/"))
    assert 'action="/lang/"' in html
    for name in ("Deutsch", "Français (CH)", "Klingon", "x-own"):
        assert name in html
    assert "日本語" not in html


class OwnLoginForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Badge number"


def test_login_settings(client, db, configure, monkeypatch):
    from django.contrib import admin

    configure(LOGIN={"image": "/cover.jpg", "redirect_after": "/admin/library/"})
    monkeypatch.setitem(admin.site._wrapped.__dict__, "login_form", OwnLoginForm)
    html = text(client.get("/admin/login/"))
    assert 'class="login-image" src="/cover.jpg"' in html
    assert "Badge number" in html
    assert 'name="next" value="/admin/library/"' in html
    assert 'name="next" value="/admin/auth/"' in text(client.get("/admin/login/?next=/admin/auth/"))


def test_the_login_form_comes_from_the_settings(configure):
    from basecoat_admin.sites import BasecoatAdminSite

    configure(LOGIN={"form": "integration.test_settings.OwnLoginForm"})
    assert BasecoatAdminSite().login_form.__name__ == "OwnLoginForm"


def test_callbacks(admin, configure):
    configure(
        GLOBAL_CALLBACK=lambda request: {"site_version": "from everywhere"},
        DASHBOARD_CALLBACK=lambda request, context: {**context, "title": "My dashboard"},
    )
    html = text(admin.get("/admin/"))
    assert "<h1>My dashboard</h1>" in html
    assert "from everywhere" in html


def test_an_own_site_with_own_settings(settings, rf, superuser):
    from basecoat_admin.sites import BasecoatAdminSite

    class PartnerSite(BasecoatAdminSite):
        settings_name = "PARTNER_ADMIN"

    settings.PARTNER_ADMIN = {"SITE_HEADER": "Partners", "STYLE": "lyra"}
    request = rf.get("/admin/")
    request.user = superuser
    context = PartnerSite().each_context(request)
    assert context["site_header"] == "Partners"
    assert context["basecoat_style"] == "lyra"


def test_theme_from_a_function(admin, configure):
    configure(THEME="example.callbacks.theme")
    assert 'data-forced-theme="dark"' in text(admin.get("/admin/"))
