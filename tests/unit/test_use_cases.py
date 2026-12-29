"""The use cases with plain Python stand-ins for the ports."""

from basecoat_admin.application.search import LIMIT_OF_RECORDS, LIMIT_PER_SOURCE, SearchAdmin
from basecoat_admin.application.shell import Shell
from basecoat_admin.domain.navigation import Location
from basecoat_admin.domain.search import SearchResult


class Values:
    def __init__(self, allowed=()):
        self.allowed = set(allowed)

    def resolve(self, value, *args):
        return value(*args) if callable(value) else value

    def open(self, value):
        return self.resolve(value), self

    def allows(self, permission):
        return permission is None or permission in self.allowed


class Catalogue:
    def __init__(self):
        self.asked = []

    def app_list(self):
        return [
            {"name": "Shop", "models": [{"name": f"Order {n}", "admin_url": f"/{n}/"} for n in range(50)]}
        ]

    def search_records(self, term, only, limit):
        self.asked.append((term, only, limit))
        return [SearchResult("record")]


def shell(path="/admin/", allowed=()):
    return Shell(Values(allowed), Location.parse(path), "/admin/")


def test_navigation_respects_permissions_and_callables():
    declared = [
        {"title": "Hidden", "items": [{"title": "Secret", "link": "/s/", "permission": "boss"}]},
        {
            "title": lambda: "Shop",
            "separator": True,
            "items": lambda: [
                {
                    "title": "Orders",
                    "link": lambda: "/admin/o/",
                    "badge": lambda: 3,
                    "badge_variant": "danger",
                },
                {"title": "Secret", "link": "/s/", "permission": "boss"},
            ],
        },
    ]
    [group] = shell("/admin/o/1/").navigation(declared)
    assert (group.title, group.separator) == ("Shop", True)
    [item] = group.items
    assert (item.title, item.link, item.badge, item.badge_variant, item.active) == (
        "Orders",
        "/admin/o/",
        3,
        "destructive",
        True,
    )
    assert len(shell(allowed=["boss"]).navigation(declared)) == 2


def test_a_menu_without_permitted_entries_is_left_out():
    secret = [{"title": "Secret", "link": "/s/", "permission": "boss"}]
    declared = [
        {
            "items": [
                {"title": "Stock", "items": secret},
                {"title": "Nested", "items": [{"title": "Deeper", "items": secret}]},
                {"title": "Reports", "link": "/r/", "items": secret},
                {"title": "Heading"},
            ]
        }
    ]
    [group] = shell().navigation(declared)
    assert [item.title for item in group.items] == ["Reports", "Heading"]
    [group] = shell(allowed=["boss"]).navigation(declared)
    assert [item.title for item in group.items] == ["Stock", "Nested", "Reports", "Heading"]


def test_tabs_for_lists_and_for_forms():
    declared = [
        {
            "models": ["shop.Order", {"name": "shop.Refund", "detail": True}],
            "items": [
                {"title": "Orders", "link": "/admin/o/"},
                {"title": "No", "link": "/n/", "permission": "boss"},
            ],
        },
        {"page": "report", "items": [{"title": "No", "link": "/n/", "permission": "boss"}]},
    ]
    [group] = shell("/admin/o/").tabs(declared)
    assert group.models == ("shop.order",)
    assert group.detail_models == ("shop.refund",)
    assert [(tab.title, tab.active) for tab in group.items] == [("Orders", True)]


def test_links():
    declared = [
        {"title": "Docs", "link": "/d/", "icon": "book"},
        {"title": "No", "link": "/", "permission": "x"},
    ]
    [link] = shell().links(declared)
    assert (link.title, link.link, link.icon) == ("Docs", "/d/", "book")
    assert shell().links(None) == ()


def test_search_finds_models_only_by_default():
    catalogue = Catalogue()
    results = SearchAdmin(catalogue, Values())(" order ")
    assert len(results) == LIMIT_PER_SOURCE
    assert catalogue.asked == []


def test_search_adds_own_results_and_records():
    catalogue = Catalogue()
    search = SearchAdmin(catalogue, Values())
    results = search("x", search_models=["shop.Order"], callback=lambda term: [SearchResult(f"own {term}")])
    assert [result.title for result in results] == ["own x", "record"]
    assert catalogue.asked == [("x", ["shop.order"], LIMIT_PER_SOURCE)]
    search("x", search_models=True)
    assert catalogue.asked[-1] == ("x", None, LIMIT_PER_SOURCE)


def test_search_stops_when_there_are_enough_records():
    asked = []

    class Endless(Catalogue):
        def search_records(self, term, only, limit):
            for number in range(1000):
                asked.append(number)
                yield SearchResult(f"{number}")

    results = SearchAdmin(Endless(), Values())("x", search_models=True)
    assert len(results) == LIMIT_OF_RECORDS
    assert len(asked) == LIMIT_OF_RECORDS


def test_an_empty_search_asks_nobody():
    catalogue = Catalogue()
    assert SearchAdmin(catalogue, Values())("  ", search_models=True) == []
    assert catalogue.asked == []
