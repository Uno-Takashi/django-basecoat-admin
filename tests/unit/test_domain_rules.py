import json
from importlib.resources import files

import pytest

from basecoat_admin.domain.actions import ActionMenu, ActionSpec, ActionVariant, action_names, arrange
from basecoat_admin.domain.icons import ALIASES, lucide_name
from basecoat_admin.domain.labels import label_tone, tone
from basecoat_admin.domain.search import match_models
from basecoat_admin.domain.widgets import merge_classes

DECLARED = [
    "publish",
    {"title": "More", "items": ["archive", "publish", "purge"], "icon": "x", "variant": "danger"},
]


def test_action_names_are_unique_and_flat():
    assert action_names(DECLARED) == ["publish", "archive", "purge"]
    assert action_names(None) == []


def test_only_permitted_actions_are_arranged():
    permitted = {name: ActionSpec(name, name.title()) for name in ("publish", "purge")}
    first, menu = arrange(DECLARED, permitted)
    assert first is permitted["publish"]
    assert isinstance(menu, ActionMenu)
    assert [item.name for item in menu.items] == ["publish", "purge"]
    assert menu.variant is ActionVariant.DANGER
    assert menu.variant.button == "destructive"
    assert arrange([{"title": "More", "items": ["archive"]}], permitted) == []


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("success", "success"),
        ("danger", "destructive"),
        ("INFO", "info"),
        (None, "secondary"),
        ("?", "secondary"),
    ],
)
def test_tone(name, expected):
    assert tone(name) == expected


def test_label_tone_per_value():
    assert label_tone("paid", {"paid": "success"}) == "success"
    assert label_tone("open", {"paid": "success"}) == "secondary"
    assert label_tone("open", "warning") == "warning"
    assert label_tone("open", True) == "secondary"


def test_every_alias_leads_to_an_icon():
    icons = json.loads((files("basecoat_admin") / "data/lucide.json").read_text())
    assert not {name: target for name, target in ALIASES.items() if target not in icons}


def test_icon_names():
    assert lucide_name("shopping-cart") == "shopping-cart"
    assert lucide_name("shopping_cart") == "shopping-cart"
    assert lucide_name("person") == "user"


def test_matching_models():
    apps = [
        {
            "name": "Shop",
            "models": [{"name": "Orders", "admin_url": "/o/"}, {"name": "Shops", "admin_url": "/s/"}],
        },
        {"name": "Users", "models": [{"name": "Shoppers", "admin_url": None}]},
    ]
    assert [result.link for result in match_models(apps, "SHOP")] == ["/s/", "/o/"]


def test_classes_are_merged_in_order():
    assert merge_classes("vTextField input", "input wide") == "vTextField input wide"
    assert merge_classes(None, "input") == "input"
