import pytest
from django.apps import apps
from django.contrib import admin
from django.contrib.admin import AdminSite
from django.core import checks

from basecoat_admin.checks import check_installation, check_settings
from basecoat_admin.sites import BasecoatAdminSite


def ids(messages):
    return [message.id for message in messages]


def test_the_default_site_is_replaced():
    assert isinstance(admin.site, BasecoatAdminSite)
    assert apps.get_app_config("admin").default_site == "basecoat_admin.sites.BasecoatAdminSite"


def test_a_site_chosen_by_the_project_stays():
    config = apps.get_app_config("basecoat_admin")
    admin_config = apps.get_app_config("admin")
    before = admin_config.default_site
    try:
        admin_config.default_site = "shop.admin.OwnSite"
        config.ready()
        assert admin_config.default_site == "shop.admin.OwnSite"
    finally:
        admin_config.default_site = before


@pytest.mark.django_db
def test_the_example_project_has_no_problems():
    assert checks.run_checks() == []


def test_the_order_of_the_apps_is_checked(settings):
    settings.INSTALLED_APPS = ["django.contrib.admin", "basecoat_admin", *settings.INSTALLED_APPS[2:]]
    assert ids(check_installation(None)) == ["basecoat_admin.E002"]


def test_a_missing_admin_is_reported(settings):
    settings.INSTALLED_APPS = ["basecoat_admin", "django.contrib.contenttypes"]
    assert ids(check_installation(None)) == ["basecoat_admin.E001"]


def test_settings_are_checked(configure):
    configure(
        SITE_TITEL="typo",
        STYLE="neon",
        THEME="blue",
        FORMS={},
        SIDEBAR={"navigation": [{"items": [{"title": "x", "icon": "no-such-icon"}, {"icon": "person"}]}]},
    )
    assert ids(check_settings(None)) == [
        "basecoat_admin.W001",
        "basecoat_admin.E003",
        "basecoat_admin.E004",
        "basecoat_admin.W002",
    ]


def test_no_settings_are_fine():
    assert check_settings(None) == []


def test_a_plain_site_can_live_beside_the_theme():
    assert AdminSite("other").name == "other"


@pytest.mark.parametrize(
    ("theme", "expected"),
    [
        (None, []),
        ("dark", []),
        (lambda request: "dark", []),
        ("example.callbacks.theme", []),
        ("example.callbacks.missing", ["basecoat_admin.E004"]),
        (["dark"], ["basecoat_admin.E004"]),
    ],
)
def test_theme_may_be_a_function(configure, theme, expected):
    configure(THEME=theme)
    assert ids(check_settings(None)) == expected
